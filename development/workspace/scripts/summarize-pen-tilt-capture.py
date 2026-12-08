#!/usr/bin/env python3
"""Summarize evdev tilt state at SYN_REPORT; assumes initial ABS tilt is zero.

Counts are event frames, not time-weighted coverage or physical-angle accuracy.
"""
import argparse
import collections
import json

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('events')
parser.add_argument('--targets')
args = parser.parse_args()
state = collections.defaultdict(int)
keys = collections.defaultdict(int)
counts = collections.Counter()
frames = []
events = [json.loads(line) for line in open(args.events)]
for ns, sec, usec, kind, code, value in events:
    if kind == 3:
        state[code] = value
        if code in (26, 27):
            counts['tilt_axis_updates'] += 1
    elif kind == 1:
        keys[code] = value
        counts[f'key_{code}_{value}'] += 1
    elif kind == 0 and code == 0 and keys[320]:
        panel = 'left' if state[0] < 4800 else 'right'
        local_x = state[0] % 4800 / 4800
        region = 'middle' if .2 < local_x < .8 else 'edge'
        nonzero = bool(state[26] or state[27])
        counts[f'{panel}_{region}_frames'] += 1
        counts[f'{panel}_{region}_nonzero'] += nonzero
        counts['proximity_frames'] += 1
        counts['nonzero_frames'] += nonzero
        frames.append((ns / 1e6, panel, region, nonzero))
print(args.events, 'events', len(events), 'duration_s',
      round((events[-1][0] - events[0][0]) / 1e9, 2))
print(dict(sorted(counts.items())))
if args.targets:
    data = json.load(open(args.targets))
    print('targets', len(data['rows']))
    for row in data['rows']:
        s = row['samples'][0]
        print('target', row['index'] + 1, 'panel', row['target']['panel'],
              'angle_prompt', row['target']['repeat'], 'first_tilt', s[6:8])
    last = max(s[8] for r in data['rows'] for s in r['samples'])
    recovery = collections.Counter((panel, nonzero) for t, panel, region, nonzero in frames
                                   if t > last and region == 'middle')
    print('middle_frames_after_last_target', dict(recovery))
