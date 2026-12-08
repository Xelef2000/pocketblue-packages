#!/usr/bin/env python3
"""Compare raw button row dominance during captured evdev button assertions.

This is a signal comparison, not a decoder replay: evdev intervals select the
windows, timestamps are userspace receipt times, and transitions are included.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import statistics
import struct

spec = importlib.util.spec_from_file_location(
    'button_frames', Path(__file__).with_name('inspect-d6-pen-buttons.py'))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
reports = module.reports


def intervals(path, event_code):
    start = None
    with open(path, encoding='utf-8') as stream:
        for line in stream:
            ns, _, _, kind, code, value = json.loads(line)
            if kind != 1 or code != event_code:
                continue
            if value == 1 and start is None:
                start = ns / 1e9
            elif value == 0 and start is not None:
                yield start, ns / 1e9
                start = None
    if start is not None:
        raise ValueError('Incomplete button assertion at end of capture')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('raw')
    parser.add_argument('events')
    parser.add_argument('--lead-ms', type=float, default=25)
    parser.add_argument('--event-code', type=int, choices=(331, 321), default=331,
                        help='331: side button; 321: eraser proximity')
    args = parser.parse_args()
    spans = list(intervals(args.events, args.event_code))
    samples = [[] for _ in spans]
    with open(args.raw, 'rb') as stream:
        while header := stream.read(10):
            if len(header) != 10:
                raise ValueError('Truncated capture header')
            ns, size = struct.unpack('<QH', header)
            data = stream.read(size)
            if len(data) != size or size < 7:
                raise ValueError('Truncated capture report')
            selected = [i for i, (a, b) in enumerate(spans)
                        if a - args.lead_ms / 1000 <= ns / 1e9 <= b]
            if not selected:
                continue
            end = 3 + struct.unpack_from('<I', data, 3)[0]
            if end > len(data):
                raise ValueError('Frame exceeds captured report')
            for kind, payload in reports(data, 3, end):
                if kind != 0x5c or len(payload) < 12 or payload[9] != 9:
                    continue
                count = payload[4]
                if count < 2 or len(payload) < 12 + 96 * count:
                    raise ValueError('Invalid button DFT window')
                mags = [sum(struct.unpack_from('<I', payload, 16 + 48 * j)[0]
                            for j in (i, i + count)) for i in range(count)]
                strongest = max(mags[1:])
                ratio = mags[0] / strongest if strongest else float('inf')
                for index in selected:
                    samples[index].append((ratio, mags[0] > strongest))
    for index, ((start, end), values) in enumerate(zip(spans, samples), 1):
        median = statistics.median(v[0] for v in values) if values else None
        print(json.dumps(dict(interval=index, start=start,
                              duration_ms=round((end-start)*1000, 2),
                              windows=len(values), dominant=sum(v[1] for v in values),
                              median_ratio=median)))


if __name__ == '__main__':
    main()
