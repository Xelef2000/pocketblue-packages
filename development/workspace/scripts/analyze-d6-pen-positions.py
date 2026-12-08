#!/usr/bin/env python3
"""Inspect pre-clamp DFT coordinates at browser pen-down timestamps.

Exploratory translation of the current position interpolator, not a complete
IPTSD replay (no filtering, report-group state, output transforms or pressure).
"""
import argparse
import importlib.util
import json
import math
from pathlib import Path
import struct

spec = importlib.util.spec_from_file_location('button_frames', Path(__file__).with_name('inspect-d6-pen-buttons.py'))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def interpolate(row, edge_exponent=None, edge_extension=0, peak_phase=False):
    real, imag = row[2:11], row[11:20]
    maximum, lower, upper = 4, -.5, .5
    if real[3] == 0 and imag[3] == 0:
        maximum, lower = 5, -1-edge_extension
    elif real[5] == 0 and imag[5] == 0:
        maximum, upper = 3, 1+edge_extension
    reference = 4 if peak_phase else maximum
    amp = math.hypot(real[reference], imag[reference])
    if amp < 50:
        return math.nan
    projected = [(real[reference]*real[i]+imag[reference]*imag[i])/amp
                 for i in range(maximum-1, maximum+2)]
    if min(projected) <= 0:
        return math.nan
    exponent = edge_exponent if maximum != 4 and edge_exponent is not None else -.7
    a, b, c = [v**exponent for v in projected]
    if a+c <= 2*b:
        return math.nan
    delta = (a-c)/(2*(a-2*b+c))
    return row[20]+maximum+max(lower, min(upper, delta))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('raw')
    p.add_argument('browser')
    p.add_argument('--type', type=int, choices=(6, 7), default=6,
                   help='6: current position path; 7: exploratory MPP2 comparison')
    p.add_argument('--edge-exponent', type=float, help='Offline experiment for truncated edge windows only')
    p.add_argument('--edge-extension', type=float, default=0, choices=(0, 0.5),
                   help='Offline horizontal half-cell boundary extrapolation')
    p.add_argument('--cell-centres', action='store_true',
                   help='Offline horizontal normalization (position + 0.5) / 42')
    p.add_argument('--peak-phase', action='store_true',
                   help='Use horizontal signal peak for phase and amplitude eligibility')
    args = p.parse_args()
    with open(args.browser, encoding='utf-8') as stream:
        capture = json.load(stream)
    frames = []
    row = struct.Struct('<II9h9h4b')
    with open(args.raw, 'rb') as stream:
        while header := stream.read(10):
            ns, length = struct.unpack('<QH', header)
            data = stream.read(length)
            if len(data) != length:
                raise ValueError('Truncated report')
            end = 3+struct.unpack_from('<I', data, 3)[0]
            for typ, payload in module.reports(data, 3, end):
                if typ != 0x5c or payload[9] != args.type or payload[4] < 2:
                    continue
                n = payload[4]
                x = row.unpack_from(payload, 12)
                y = row.unpack_from(payload, 12+n*48)
                if min(x[1], y[1]) <= 2000:
                    continue
                # D6 primary X is panel vertical; Y spans both panels.
                horizontal = interpolate(y, args.edge_exponent, args.edge_extension, args.peak_phase)
                px = (horizontal + .5)/42 if args.cell_centres else horizontal/41
                py = interpolate(x, args.edge_exponent)/29
                frames.append((ns/1e6, data[0], px, py))
    for contact in capture['rows']:
        s = contact['samples'][0]
        t = s[8] if len(s)>8 else capture['geometry']['timeOrigin']+s[0]
        panel = contact['target']['panel']
        candidates = [v for v in frames if abs(v[0]-t)<80 and (v[1] in (0x0b,0x0d,0x1a)) == bool(panel)]
        if not candidates:
            print(contact['index']+1, 'NO MATCH')
            continue
        f = min(candidates, key=lambda v: abs(v[0]-t))
        print(contact['index']+1, 'target', contact['target']['x'], contact['target']['y'],
              'raw', round(f[2],6), round(f[3],6), 'tilt', s[6:8], 'delta_ms',round(f[0]-t,1))


if __name__ == '__main__':
    main()
