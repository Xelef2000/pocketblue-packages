#!/usr/bin/env python3
"""Saved packets to feature/score records with fixed, explicit palm/pen context.

No vendor runtime or emulator is used. This is not contact tracking. Fixed
context is an input assumption, not a palm/pen detector or posture controller.
"""
import argparse
import base64
from collections import Counter
import hashlib
import json
from pathlib import Path
from touch_capture import paired_records,TOUCH_REPORT_REGIONS
from touch_packet import decode_touch_packet
from touch_feature_frontend import from_research_profile
from touch_detection_store import encode_detection_blob


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture',type=Path)
    parser.add_argument('--descriptor',required=True,type=Path)
    parser.add_argument('--profile',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--palm-active',required=True,type=int,choices=(0,1),help='fixed external palm state for this research run')
    parser.add_argument('--pen-position',type=float,nargs=2,metavar=('X','Y'))
    parser.add_argument('--summary-only',action='store_true')
    args=parser.parse_args();fixture=json.loads(args.profile.read_text())
    pipeline=from_research_profile(fixture);descriptor=args.descriptor.read_bytes();counts=Counter()
    metadata=dict(kind='metadata',format='duo2-feature-records-v1',
        scope='paired feature/score records with fixed external context; no detector matching, contact tracking or host output',
        capture_sha256=digest(args.capture),descriptor_sha256=digest(args.descriptor),profile_sha256=digest(args.profile),
        private_profile=fixture.get('private_fixture',False),profile_source=fixture.get('source'),
        palm_active=args.palm_active,pen_position=args.pen_position,summary_only=args.summary_only,
        record_encoding='base64',record_schema='duo2-detector-blob-research-v1',record_size=176)
    with args.output.open('x') as out:
        out.write(json.dumps(metadata)+'\n')
        for timestamp,raw in paired_records(args.capture,descriptor):
            if not raw or raw[0] not in TOUCH_REPORT_REGIONS:counts['non_touch_reports']+=1;continue
            counts['packets']+=1
            frame=pipeline.push(decode_touch_packet(raw),palm_active=args.palm_active,pen_position=args.pen_position)
            if frame is None:continue
            counts['paired_frames']+=1
            segmentation=frame.segmentation
            if frame.features is None:counts['segmentation_errors']+=1
            elif frame.classification is None:counts['feature_errors']+=1
            else:
                counts['classified_frames']+=1;counts['scored_blobs']+=len(frame.classification.blobs)
            if not args.summary_only:
                scores={} if frame.classification is None else {blob.index:blob.scores for blob in frame.classification.blobs}
                records=[] if frame.features is None else [base64.b64encode(encode_detection_blob(feature,scores.get(index,(0.,)*4))).decode('ascii') for index,feature in enumerate(frame.features.blobs)]
                row=dict(kind='features',timestamp_ns=timestamp,packet_index=segmentation.packet_index,cycle=segmentation.cycle,
                    region=segmentation.region,noise=segmentation.noise,segmentation_status=segmentation.result.status,
                    feature_status=None if frame.features is None else frame.features.status,
                    occupied_rows=None if frame.classification is None else frame.classification.occupied_rows,records=records)
                out.write(json.dumps(row,allow_nan=False)+'\n')
        footer=dict(kind='end',complete_capture=True,counts=counts);out.write(json.dumps(footer)+'\n')
    print(json.dumps(footer))


if __name__=='__main__':main()
