#!/usr/bin/env python3
"""Read-only vertical interpolation comparison; not a complete decoder replay.

Pairs Type6/7 by same HID and receipt delay <=8ms, not decoded report group.
Includes intentional motion. Pixel values assume 946 CSS pixels vertically.
"""
import argparse
import bisect
import collections
import importlib.util
import json
import math
from pathlib import Path
import struct

spec = importlib.util.spec_from_file_location(
    'positions', Path(__file__).with_name('analyze-d6-pen-positions.py'))
pos = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pos)


def percentile(values, fraction):
    values = sorted(values)
    return round(values[int((len(values)-1)*fraction)], 3) if values else None


def analyze(path):
    frames = {6: [], 7: []}
    counts = collections.Counter()
    row = struct.Struct('<II9h9h4b')
    with open(path, 'rb') as stream:
        while header := stream.read(10):
            ns, size = struct.unpack('<QH', header)
            data = stream.read(size)
            if len(data) != size:
                raise ValueError('Truncated capture')
            for kind, payload in pos.module.reports(
                    data, 3, 3+struct.unpack_from('<I', data, 3)[0]):
                if kind != 0x5c or payload[9] not in frames or payload[4] < 2:
                    continue
                typ = payload[9]
                vertical = row.unpack_from(payload, 12)
                horizontal = row.unpack_from(payload, 12+payload[4]*48)
                if min(vertical[1], horizontal[1]) <= 2000:
                    continue
                if not math.isfinite(pos.interpolate(horizontal, edge_extension=.5, peak_phase=True)):
                    continue
                edge = (vertical[5] == vertical[14] == 0 or
                        vertical[7] == vertical[16] == 0)
                old = pos.interpolate(vertical)
                peak = pos.interpolate(vertical, peak_phase=True)
                amplitude = math.hypot(vertical[6], vertical[15])
                if edge:
                    counts[f'{typ}:boundary'] += 1
                    counts[f'{typ}:legacy_invalid'] += not math.isfinite(old)
                    counts[f'{typ}:peak_invalid'] += not math.isfinite(peak)
                    counts[f'{typ}:recovered'] += not math.isfinite(old) and math.isfinite(peak)
                    counts[f'{typ}:regressed'] += math.isfinite(old) and not math.isfinite(peak)
                frames[typ].append((ns/1e6, data[0], edge, old, peak, amplitude, vertical[20]))
    pairs = []
    times = [f[0] for f in frames[7]]
    for primary in frames[6]:
        i = bisect.bisect_left(times, primary[0])
        while i < len(times) and times[i]-primary[0] <= 8:
            alternate = frames[7][i]
            if primary[1] == alternate[1]:
                if (primary[2] and alternate[2] and primary[6] == alternate[6]
                        and min(primary[5], alternate[5]) > 100
                        and all(math.isfinite(f[c]) for f in (primary, alternate) for c in (3,4))):
                    pairs.append((primary, alternate))
                break
            i += 1
    output = {'capture': str(path), 'counts': dict(counts), 'matched_boundary_pairs': len(pairs)}
    for stream_index, name in [(0, 'type6'), (1, 'type7')]:
        for column, variant in [(3, 'legacy'), (4, 'peak')]:
            steps = [abs(b[stream_index][column]-a[stream_index][column])*946/29
                     for a,b in zip(pairs,pairs[1:])
                     if a[0][1] == b[0][1] and a[0][6] == b[0][6]
                     and 0 < b[0][0]-a[0][0] < 25]
            output[f'{name}_{variant}'] = {'n': len(steps), 'p95': percentile(steps,.95),
                                         'max': round(max(steps),3) if steps else None}
    differences = [abs(a[3]-b[3])*946/29 for a,b in pairs]
    output['legacy_stream_disagreement'] = {'median': percentile(differences,.5),
                                           'p95': percentile(differences,.95)}
    print(json.dumps(output, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('captures', nargs='+', type=Path)
    for capture in parser.parse_args().captures:
        analyze(capture)
