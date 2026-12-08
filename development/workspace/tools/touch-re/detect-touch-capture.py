#!/usr/bin/env python3
"""Saved packets to detector reports with explicit external handoff feedback.

No native library or emulator is loaded. This is detector output for a future
tracker, not host contacts. The supplied profile fixes posture and inactive pen.
"""
import argparse
import base64
from collections import Counter
import hashlib
import json
from pathlib import Path
from touch_capture import paired_records, TOUCH_REPORT_REGIONS
from touch_packet import decode_touch_packet
from touch_detector_input import DetectorPacketInputs
from touch_detector_profile import decode_bytes, load_detector
from touch_owned_pen_rejection import PenFrame
from touch_firmware_reports import FirmwareReports


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    parser.add_argument('--descriptor', required=True, type=Path)
    parser.add_argument('--profile', required=True, type=Path)
    parser.add_argument('--handoffs', required=True, type=Path,
                        help='explicit downstream feedback file, including an empty list when none occurred')
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--summary-only', action='store_true')
    args = parser.parse_args()
    fixture = json.loads(args.profile.read_text(), object_hook=decode_bytes)
    feedback = json.loads(args.handoffs.read_text())
    if feedback.get('format') != 'duo2-detector-handoffs-v2':
        raise ValueError('Unsupported handoff feedback format')
    if feedback['capture_sha256'] != digest(args.capture):
        raise ValueError('Feedback belongs to a different capture')
    events = feedback['events']
    if any(e['packet_index'] < 1 for e in events) or any(
            a['packet_index'] >= b['packet_index'] for a, b in zip(events, events[1:])):
        raise ValueError('Handoffs must have unique increasing packet indices')
    context = fixture['context']
    if context['pen_present'] or context['pen_source']:
        raise ValueError('This frontend supports only the explicit inactive-pen context')
    pipeline = load_detector(fixture)
    inputs = DetectorPacketInputs(panel_geometry=fixture['panel'])
    descriptor = args.descriptor.read_bytes()
    counts = Counter()
    event_index = 0
    with args.output.open('x') as out:
        out.write(json.dumps(dict(kind='metadata', format='duo2-detector-records-v1',
            scope='paired detector reports with external single-touch feedback; no downstream tracker or host output',
            capture_sha256=digest(args.capture), descriptor_sha256=digest(args.descriptor),
            profile_sha256=digest(args.profile), handoffs_sha256=digest(args.handoffs),
            feedback_source=feedback.get('source'), context=context,
            record_size=52, record_encoding='base64', downstream_coordinate_bytes_zeroed=True))+'\n')
        for timestamp, raw in paired_records(args.capture, descriptor):
            if not raw or raw[0] not in TOUCH_REPORT_REGIONS:
                counts['non_touch_reports'] += 1
                continue
            counts['packets'] += 1
            packet = decode_touch_packet(raw)
            if event_index < len(events) and events[event_index]['packet_index'] == counts['packets']:
                event = events[event_index]
                headers = [u.values for u in packet.auxiliary if u.kind == 'header']
                blobs = [u.values[0] for u in packet.auxiliary if u.kind == 'firmware_blobs']
                if packet.heat is not None or len(headers) != 1 or len(blobs) != 1:
                    raise ValueError('Feedback requires an auxiliary-only firmware packet with one header')
                firmware = FirmwareReports()
                firmware.decode(blobs[0], width=fixture['profile']['post']['reports']['dimensions'][0],
                                height=fixture['profile']['post']['reports']['dimensions'][1])
                if firmware.count != 1:
                    raise ValueError('Feedback requires exactly one accepted firmware blob')
                pipeline.transition(firmware.handoff_report(), sequence=headers[0][1],
                    source=context['source'], shared_flag=event['shared_flag'],
                    history_flags=firmware.history_flags)
                event_index += 1
                counts['handoffs'] += 1
            incoming = inputs.push(packet)
            if incoming is None:
                continue
            pen = PenFrame(*(context[name] for name in ('pen_present', 'pen_position',
                'pen_orientation', 'pen_side', 'pen_angle', 'pen_valid', 'pen_category')))
            result = pipeline.push(heat=incoming.heat, sequence=incoming.sequence,
                noise=incoming.noise, pen_source=context['pen_source'], source=context['source'],
                pen_frame=pen, pen_position=None, rows=incoming.rows,
                orientation_count=context['orientation_count'], frame_mode=context['frame_mode'])
            counts['paired_frames'] += 1
            counts['detector_reports'] += pipeline.reports.count
            if not args.summary_only:
                records = []
                for i in range(pipeline.reports.count):
                    record = bytearray(result['reports'][4+i*52:4+(i+1)*52])
                    record[8:16] = bytes(8)
                    records.append(base64.b64encode(record).decode('ascii'))
                out.write(json.dumps(dict(kind='detector', timestamp_ns=timestamp,
                    packet_index=incoming.packet_index, sequence=incoming.sequence,
                    region=incoming.region, records=records))+'\n')
        if event_index != len(events):
            raise ValueError('Unconsumed handoff feedback; output is incomplete')
        footer = dict(kind='end', complete_capture=True, counts=counts)
        out.write(json.dumps(footer)+'\n')
    print(json.dumps(footer))


if __name__ == '__main__':
    main()
