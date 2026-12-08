#!/usr/bin/env python3
"""Nearest Type6 vertical-fit survey, not full event/filter replay.

Assumes current top-area correction and bottom=0. Alternative exponents and
cell-centre normalization are diagnostics only, not calibration proposals.
"""
import argparse
import collections
import importlib.util
import json
import math
from pathlib import Path
import statistics
import struct

spec = importlib.util.spec_from_file_location('p', Path(__file__).with_name('analyze-d6-pen-positions.py'))
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)


def fit(row, exponent):
    real, imag = row[2:11], row[11:20]
    middle, lo, hi = 4, -.5, .5
    if real[3] == imag[3] == 0:
        middle, lo = 5, -1
    elif real[5] == imag[5] == 0:
        middle, hi = 3, 1
    amp = math.hypot(real[4], imag[4])
    if amp < 50:
        return None
    projected = [(real[4]*real[i]+imag[4]*imag[i])/amp for i in range(middle-1, middle+2)]
    if min(projected) <= 0:
        return None
    a, b, c = [v**exponent for v in projected]
    if a+c <= 2*b:
        return None
    delta = (a-c)/(2*(a-2*b+c))
    return row[20]+middle+max(lo, min(hi, delta)), middle, delta


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('raw')
parser.add_argument('browser')
parser.add_argument('--type', type=int, choices=(6, 7), default=6,
                    help='Select primary or alternate report; neither models cache selection')
args = parser.parse_args()
frames = []
row = struct.Struct('<II9h9h4b')
with open(args.raw, 'rb') as stream:
    while header := stream.read(10):
        ns, size = struct.unpack('<QH', header)
        data = stream.read(size)
        if len(data) != size:
            raise ValueError('Truncated capture')
        for kind, b in p.module.reports(data, 3, 3+struct.unpack_from('<I', data, 3)[0]):
            if kind != 0x5c or b[9] != args.type or b[4] < 2:
                continue
            v = row.unpack_from(b, 12)
            h = row.unpack_from(b, 12+b[4]*48)
            if min(v[1], h[1]) > 2000 and fit(v, -.7) is not None:
                frames.append((ns/1e6, data[0] in (11,13,26), v))
data = json.loads(Path(args.browser).read_text())
groups = collections.defaultdict(lambda: collections.defaultdict(list))
top = -.0063425004482269287
for target in data['rows']:
    s, t = target['samples'][0], target['target']
    candidates = [f for f in frames if f[1] == bool(t['panel']) and abs(f[0]-s[8]) < 50]
    if not candidates:
        continue
    f = min(candidates, key=lambda f: abs(f[0]-s[8]))
    values = {}
    for exponent in (-.5, -.6, -.7, -.8, -.9):
        result = fit(f[2], exponent)
        if result is not None:
            values[str(exponent)] = ((result[0]/29-top)/(1-top)-t['y'])*data['geometry']['height']
    base = fit(f[2], -.7)
    values['cell_centres'] = (((base[0]+.5)/30-top)/(1-top)-t['y'])*data['geometry']['height']
    values['browser'] = s[2]-t['y']*data['geometry']['height']
    for key, value in values.items():
        groups[t['y']][key].append(value)
    print(json.dumps({'target': target['index']+1, 'panel':t['panel'], 'y':t['y'],
                      'row_first':f[2][20], 'fit_middle':base[1], 'delta':round(base[2],4),
                      'lag_ms':round(f[0]-s[8],2), 'errors':{k:round(v,3) for k,v in values.items()}}))
for height, variants in groups.items():
    print(json.dumps({'height':height, 'summary':{k:{'n':len(v),'median_signed':round(statistics.median(v),3),
                      'median_absolute':round(statistics.median(abs(x) for x in v),3)} for k,v in variants.items()}}))
