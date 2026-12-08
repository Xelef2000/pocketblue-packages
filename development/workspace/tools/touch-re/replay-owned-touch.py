#!/usr/bin/env python3
"""Offline raw touch replay for the explicit paired, flat, inactive-pen profile."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
import sys

from touch_capture import paired_records, TOUCH_REPORT_REGIONS
from touch_packet import decode_touch_packet
from touch_detector_profile import decode_bytes, load_detector
from touch_tracker_profile_codec import decode
from touch_tracker_pipeline import TrackerPipeline
from touch_tracker_packet_metadata import TrackerPacketMetadata
from touch_tracker_host import tracker_contacts
from touch_owned_pen_rejection import PenFrame
from touch_firmware_reports import FirmwareReports
from touch_detection_palm_state import palm_state


class Inputs(TrackerPacketMetadata):
    def finish(self, general, detector_event=False):
        self.before = bytes(general)
        super().finish(general, detector_event)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    for name in ('descriptor', 'detector-profile', 'tracker-profile', 'output'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--limit', type=int)
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error('--limit must be positive')
    fixture = json.loads(args.detector_profile.read_text(), object_hook=decode_bytes)
    tracker_fixture = json.loads(args.tracker_profile.read_text(), object_hook=decode)
    if tracker_fixture['format'] != 'duo2-tracker-profile-v1':
        raise ValueError('Unsupported tracker profile')
    if fixture['library_sha256'] != tracker_fixture['reference_library_sha256']:
        raise ValueError('Detector and tracker profiles have different provenance')
    if fixture['panel'].get('left_or_top') != 1:
        raise ValueError('This profile requires panel 1 as the stitched output')
    context = fixture['context']
    if context['pen_present'] or context['pen_source'] or context['source'] or context['frame_mode'] != 2:
        raise ValueError('Only fixed paired inactive-pen context is supported')
    detector = load_detector(fixture)
    tracker = TrackerPipeline(tracker_fixture['profile'])
    inputs = Inputs(panel_geometry=fixture['panel'])
    buffers = [bytearray(4+48*52), detector.reports.data]
    firmware = [FirmwareReports(), FirmwareReports()]
    pen = PenFrame(*(context[name] for name in ('pen_present', 'pen_position',
        'pen_orientation', 'pen_side', 'pen_angle', 'pen_valid', 'pen_category')))
    width, height = fixture['profile']['post']['reports']['dimensions']
    frames = []
    counts = Counter()
    # Reserve output before doing expensive work; incomplete runs never look complete.
    with args.output.open('x') as out:
        for timestamp, raw in paired_records(args.capture, args.descriptor.read_bytes()):
            if not raw or raw[0] not in TOUCH_REPORT_REGIONS:
                continue
            counts['packets'] += 1
            packet = decode_touch_packet(raw)
            incoming = inputs.push(packet)
            if incoming is not None:
                item, general = incoming
                selected = item.region
                buffer = buffers[selected]
                detector.reports.data = buffer
                palm_gate = palm_state(item.sequence, detector.palm.previous,
                    detector.palm.remaining, detector.palm.profile.duration,
                    context['pen_source'], context['source'], detector.palm.profile.configured)[1]
                result = detector.push(heat=item.heat, sequence=item.sequence,
                    noise=item.noise, pen_source=context['pen_source'], source=context['source'],
                    pen_frame=pen, pen_position=None, rows=item.rows,
                    orientation_count=context['orientation_count'], frame_mode=context['frame_mode'])
                reports = result['reports']
                event = reports[0] == 1 and reports[2] == 1
                result = tracker.push([reports[4+i*52:4+(i+1)*52] for i in range(reports[0])],
                    general, gate=reports[1], detector_event=event, heat=True, palm_gate=palm_gate)
                inputs.finish(inputs.general[selected], event)
                counts['paired_frames'] += 1
            elif packet.heat is None:
                blobs = [u.values[0] for u in packet.auxiliary if u.kind == 'firmware_blobs']
                irregular_only = not blobs and any(u.kind == 'irregular' for u in packet.auxiliary)
                if irregular_only:
                    inputs.finish(inputs.general[packet.region])
                    blobs = [()]
                elif not blobs:
                    counts['empty_auxiliary'] += 1
                    continue
                if len(blobs) != 1:
                    raise ValueError('Expected one firmware section')
                selected = packet.region
                buffer = buffers[selected]
                fw = firmware[selected]
                fw.records = [bytes(buffer[4+i*52:4+(i+1)*52]) for i in range(20)]
                reports = fw.decode(blobs[0], width=width, height=height)
                buffer[0] = fw.count
                for i, record in enumerate(fw.records):
                    buffer[4+i*52:4+(i+1)*52] = record
                result = tracker.push(reports, inputs.before, gate=buffer[1])
                counts['irregular_frames' if irregular_only else 'firmware_frames'] += 1
                if result['feedback'] is not None:
                    # Native transition consumes slot zero even after a zero-count pass.
                    retained = result['incoming'][0] if result['incoming'] else bytes(buffer[4:56])
                    detector.transition(retained,
                        sequence=struct.unpack_from('<H', inputs.before, 4)[0],
                        source=context['source'], shared_flag=result['feedback'],
                        history_flags=fw.history_flags)
                    counts['handoffs'] += 1
            else:
                continue
            if bytes(result['general']) != bytes(inputs.general[selected]):
                raise AssertionError('Tracker timing and packet metadata diverged')
            for i, record in enumerate(result['incoming']):
                buffer[4+i*52:4+(i+1)*52] = record
            contacts = tracker_contacts(result['reports'])
            counts['contacts'] += len(contacts)
            frames.append(dict(frame=len(frames), timestamp_ns=timestamp,
                scan_time=packet.scan_time, region=packet.region,
                tracker_count=result['reports'][0], batches=[contacts]))
            if args.limit is not None and len(frames) >= args.limit:
                break
        assert 'unicorn' not in sys.modules and 'stock_runtime' not in sys.modules
        output = dict(format='duo2-owned-touch-replay-v1', native_library_loaded=False,
            emulator_loaded=False, feedback_source='owned tracker',
            scope='fixed paired flat topology and inactive pen; offline research',
            library_sha256=tracker_fixture['reference_library_sha256'],
            library_hash_role='exported profile provenance only',
            capture_sha256=digest(args.capture), descriptor_sha256=digest(args.descriptor),
            detector_profile_sha256=digest(args.detector_profile),
            tracker_profile_sha256=digest(args.tracker_profile),
            complete_capture=args.limit is None, counts=counts, frames=frames)
        json.dump(output, out)
    print(json.dumps(dict(frames=len(frames), counts=counts)))


if __name__ == '__main__':
    main()
