#!/usr/bin/env python3
"""Offline weighted multi-component boundary-fit experiment; never deploys.

Fits the existing inverse-power quadratic to additional in-bounds components.
Weights approximate amplitude-noise propagation. This is a model experiment,
not an established sensor model or complete decoder replay.
"""
import argparse
import importlib.util
import json
import math
from pathlib import Path
import struct
import numpy as np

spec = importlib.util.spec_from_file_location(
    'positions', Path(__file__).with_name('analyze-d6-pen-positions.py'))
pos = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pos)


def fit(row):
    re, im = np.array(row[2:11], dtype=float), np.array(row[11:20], dtype=float)
    left = re[3] == im[3] == 0
    right = re[5] == im[5] == 0
    old = pos.interpolate(row, edge_extension=.5, peak_phase=True)
    if not (left or right):
        return old
    amp = math.hypot(re[4], im[4])
    if amp < 50:
        return math.nan
    projected = (re[4]*re + im[4]*im)/(amp*amp)
    indices = np.arange(9)
    mask = (indices >= 4 if left else indices <= 4) & (projected > .01)
    if mask.sum() < 4:
        return old
    x = indices[mask]-4
    values = projected[mask]
    weights = values**1.7
    matrix = np.column_stack((x*x, x, np.ones(len(x))))
    coeff, _, rank, _ = np.linalg.lstsq(matrix*weights[:, None], values**(-.7)*weights, rcond=None)
    if rank != 3 or coeff[0] <= 0:
        return old
    centre = -coeff[1]/(2*coeff[0])
    lower, upper = (-.5, 1.5) if left else (-1.5, .5)
    return row[20]+4+max(lower, min(upper, centre))


def frames(path, dft_type=6):
    row = struct.Struct('<II9h9h4b')
    with open(path, 'rb') as stream:
        while header := stream.read(10):
            ns, size = struct.unpack('<QH', header)
            data = stream.read(size)
            if len(data) != size:
                raise ValueError('Truncated capture')
            for kind, payload in pos.module.reports(data, 3, 3+struct.unpack_from('<I', data, 3)[0]):
                if kind != 0x5c or payload[9] != dft_type or payload[4] < 2:
                    continue
                y = row.unpack_from(payload, 12)
                x = row.unpack_from(payload, 12+payload[4]*48)
                if min(x[1], y[1]) <= 2000 or not math.isfinite(pos.interpolate(y)):
                    continue
                old = pos.interpolate(x, edge_extension=.5, peak_phase=True)
                new = fit(x)
                if not (math.isfinite(old) and math.isfinite(new)):
                    continue
                yield (ns/1e6, data[0], (old+.5)/42, (new+.5)/42,
                       min(math.hypot(x[6], x[15]), math.hypot(y[6], y[15])))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('raw')
    p.add_argument('--browser')
    p.add_argument('--type', type=int, choices=(6,7), default=6,
                   help='6: current position report; 7: MPP2 comparison only')
    args = p.parse_args()
    data = list(frames(args.raw, args.type))
    if args.browser:
        capture = json.loads(Path(args.browser).read_text())
        width = capture['geometry']['width']
        for contact in capture['rows']:
            t = contact['samples'][0][8]
            panel = bool(contact['target']['panel'])
            near = [f for f in data if abs(f[0]-t)<80 and (f[1] in (11,13,26)) == panel]
            if not near:
                print(contact['index']+1, 'NO MATCH'); continue
            f = min(near, key=lambda f:abs(f[0]-t))
            target = contact['target']['x']
            print(contact['index']+1, 'raw error CSS px', round((f[2]-target)*width,2),
                  '->', round((f[3]-target)*width,2))
    pairs = [(a,b) for a,b in zip(data,data[1:])
             if 0 < b[0]-a[0] < 25 and a[1] == b[1] and min(a[4],b[4]) > 100]
    for column, name in [(2,'existing'),(3,'weighted')]:
        steps = [abs(b[column]-a[column])*1344 for a,b in pairs]
        if steps:
            print(name, 'strong-signal steps',len(steps), 'p95',round(float(np.percentile(steps,95)),2),
                  'max',round(max(steps),2))


if __name__ == '__main__':
    main()
