#!/usr/bin/env python3
"""Decode, pair and segment a saved touch capture without a vendor runtime.

Requires an explicit external research profile. Emits initial components, not
classified/tracked contacts. Unpaired and forced contact passes are not modeled.
"""
import argparse
import base64
from collections import Counter
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
from touch_capture import paired_records,TOUCH_REPORT_REGIONS
from touch_packet import decode_touch_packet
from touch_segmentation import SegmentationProfile
from touch_frontend import PairedSegmenter


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture',type=Path)
    parser.add_argument('--descriptor',required=True,type=Path)
    parser.add_argument('--profile',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--summary-only',action='store_true')
    args=parser.parse_args()
    fixture=json.loads(args.profile.read_text())
    if fixture.get('format')!='duo2-segmentation-research-profile-v1':
        parser.error('Unsupported research profile format')
    width,height=fixture['width'],fixture['height']
    pipeline=PairedSegmenter(profile=SegmentationProfile(**fixture['profile']),
        width=width,height=height,panel_geometry=fixture['panel'])
    descriptor=args.descriptor.read_bytes()
    metadata=dict(kind='metadata',format='duo2-initial-components-v1',
        scope='paired initial components only; no feature classification, tracking, unpaired/forced passes or host contacts',
        capture_sha256=digest(args.capture),descriptor_sha256=digest(args.descriptor),
        profile_sha256=digest(args.profile),profile_source=fixture.get('source'),
        private_profile=fixture.get('private_fixture',False),width=width,height=height,
        summary_only=args.summary_only)
    counts=Counter()
    with args.output.open('x') as out:
        out.write(json.dumps(metadata)+'\n')
        for timestamp,raw in paired_records(args.capture,descriptor):
            if not raw or raw[0] not in TOUCH_REPORT_REGIONS:
                counts['non_touch_reports']+=1
                continue
            packet=decode_touch_packet(raw)
            counts['packets']+=1
            counts['heat_packets' if packet.heat is not None else 'auxiliary_only_packets']+=1
            frame=pipeline.push(packet)
            if frame is None:
                continue
            result=frame.result;scan=result.scan
            counts['paired_frames']+=1
            counts['active_components']+=scan.active_count
            counts['segmentation_errors']+=bool(result.status)
            counts['irregular_frames']+=result.irregular
            if not args.summary_only:
                label_bytes=b''.join(scan.labels[y*288:y*288+width] for y in range(height))
                row=dict(kind='components',timestamp_ns=timestamp,packet_index=frame.packet_index,
                    cycle=frame.cycle,region=frame.region,noise=frame.noise,status=result.status,
                    boundary_error=result.boundary_error,active_count=scan.active_count,
                    components=[asdict(component) for component in scan.components],
                    labels_base64=base64.b64encode(label_bytes).decode('ascii'),
                    roots_base64=base64.b64encode(scan.roots).decode('ascii'))
                out.write(json.dumps(row,allow_nan=False)+'\n')
        footer=dict(kind='end',complete_capture=True,counts=counts)
        out.write(json.dumps(footer)+'\n')
    print(json.dumps(footer))


if __name__=='__main__':main()
