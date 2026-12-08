#!/usr/bin/env python3
"""Approximate r26 cache eligibility using decoded groups and receipt timestamps.

Read-only diagnostic: not full decoder replay; omits tilt/contact/evdev and
uses the Python interpolation model. Captured wall time approximates cache age.
"""
import argparse
import collections
import importlib.util
import math
from pathlib import Path
import struct

spec = importlib.util.spec_from_file_location('p', Path(__file__).with_name('analyze-d6-pen-positions.py'))
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)


def analyze(path):
    cache = None
    primary_group = None
    proximity = False
    meta = None
    counts = collections.Counter()
    origins = collections.Counter()
    flips = collections.Counter()
    previous = None
    row = struct.Struct('<II9h9h4b')
    edge = lambda r: r[5] == r[14] == 0 or r[7] == r[16] == 0
    with open(path, 'rb') as stream:
        while header := stream.read(10):
            ns, size = struct.unpack('<QH', header)
            data = stream.read(size)
            if len(data) != size:
                raise ValueError('Truncated capture')
            t = ns/1e6
            for kind,b in p.module.reports(data,3,3+struct.unpack_from('<I',data,3)[0]):
                if kind == 0x5f:
                    meta = struct.unpack_from('<IBB',b)
                if kind != 0x5c or b[9] not in (6,7):
                    continue
                group = meta[0] if meta and meta[1:] == (b[5],b[9]) else None
                if b[4] < 2:
                    if b[9] == 6:
                        cache, proximity = None, False
                    else:
                        cache = None
                    continue
                v = row.unpack_from(b,12)
                h = row.unpack_from(b,12+b[4]*48)
                y = p.interpolate(v,peak_phase=True)/29
                x = (p.interpolate(h,edge_extension=.5,peak_phase=True)+.5)/42
                valid = min(v[1],h[1]) > 2000 and math.isfinite(x) and math.isfinite(y)
                key = v[20]+256*h[20]
                if b[9] == 7:
                    cache = None
                    if proximity and valid and edge(v) and group is not None and group == primary_group and 0 <= y <= 1:
                        cache = (group,key,t,y)
                    continue
                if min(v[1],h[1]) > 2000:
                    primary_group = group
                if not valid:
                    cache, proximity, previous = None, False, None
                    counts['primary_invalid'] += 1
                    continue
                proximity = True
                if not edge(v):
                    previous = None
                    continue
                reason = ('missing' if cache is None else
                          'group' if group is None or (group-cache[0]) % 2**32 != 1 else
                          'window' if key != cache[1] else
                          'age' if not 0 <= t-cache[2] <= 50 else 'alternate')
                area = 'corner' if edge(h) else 'vertical_only'
                counts[area+':'+reason] += 1
                origins[(v[20],h[20])] += 1
                if previous and t-previous[0] < 25 and key == previous[1] and area == previous[2]:
                    if reason != previous[3]:
                        flips[area] += 1
                previous = (t,key,area,reason)
    print(path)
    print('eligibility',dict(counts))
    print('reason_transitions_same_window',dict(flips))
    print('vertical/horizontal_origins',origins.most_common(12))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('captures',nargs='+')
    for path in parser.parse_args().captures:
        analyze(path)
