#!/usr/bin/env python3
"""Decode saved Duo 2 touch packets without a vendor library or emulator."""
import argparse
import base64
from collections import Counter
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
from touch_capture import paired_records,TOUCH_REPORT_REGIONS
from touch_packet import decode_touch_packet


def encode(value):
    if isinstance(value,bytes):return {'encoding':'base64','data':base64.b64encode(value).decode('ascii')}
    raise TypeError(type(value).__name__)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture',type=Path)
    parser.add_argument('--descriptor',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--summary-only',action='store_true',help='validate every packet and write only metadata/counts')
    args=parser.parse_args();descriptor=args.descriptor.read_bytes();counts=Counter();sections=Counter();skipped=Counter()
    metadata=dict(kind='metadata',format='duo2-decoded-touch-v1',capture_sha256=hashlib.sha256(args.capture.read_bytes()).hexdigest(),descriptor_sha256=hashlib.sha256(descriptor).hexdigest(),summary_only=args.summary_only,
                  scope='packet decoding only; no panel pairing, detection, tracking or telemetry interpretation')
    with args.output.open('x') as out:
        out.write(json.dumps(metadata)+'\n')
        for timestamp,frame in paired_records(args.capture,descriptor):
            if not frame or frame[0] not in TOUCH_REPORT_REGIONS:counts['non_touch_reports']+=1;continue
            packet=decode_touch_packet(frame);counts['packets']+=1;counts['heat' if packet.heat is not None else 'auxiliary_only']+=1
            sections.update(u.kind for u in packet.auxiliary);skipped.update(packet.skipped_sections)
            if not args.summary_only:out.write(json.dumps(dict(kind='packet',timestamp_ns=timestamp,**asdict(packet)),default=encode)+'\n')
        footer=dict(kind='end',complete_capture=True,counts=counts,sections=sections,skipped_sections=skipped)
        out.write(json.dumps(footer)+'\n')
    print(json.dumps(footer))


if __name__=='__main__':main()
