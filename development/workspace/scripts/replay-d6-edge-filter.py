#!/usr/bin/env python3
"""Replay horizontal DFT estimates through the compiled edge-filter helper.

Not a full decoder replay: no pressure, transforms, input routing or live
motion ground truth. Jump metrics include intentional movement.
"""
import argparse
import importlib.util
import json
import math
from pathlib import Path
import struct
import subprocess

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('binary')
p.add_argument('raw')
p.add_argument('browser')
args = p.parse_args()
spec = importlib.util.spec_from_file_location(
    'positions', Path(__file__).with_name('analyze-d6-pen-positions.py'))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
row = struct.Struct('<II9h9h4b')
frames = []
inputs = []
with open(args.raw, 'rb') as stream:
    while header := stream.read(10):
        ns, size = struct.unpack('<QH', header)
        data = stream.read(size)
        if len(data) != size:
            raise ValueError('Truncated report')
        group = None
        for kind, payload in m.module.reports(data, 3, 3+struct.unpack_from('<I', data, 3)[0]):
            if kind == 0x5f:
                group = struct.unpack_from('<I', payload)[0]
            if kind != 0x5c or payload[9] != 6 or payload[4] < 2:
                continue
            vertical = row.unpack_from(payload, 12)
            horizontal = row.unpack_from(payload, 12+payload[4]*48)
            x = (m.interpolate(horizontal, edge_extension=.5)+.5)/42
            y = m.interpolate(vertical)
            valid = min(horizontal[1], vertical[1]) > 2000 and math.isfinite(x) and math.isfinite(y)
            real, imag = horizontal[2:11], horizontal[11:20]
            edge = ((real[3] == imag[3] == 0) or (real[5] == imag[5] == 0))
            filtered_edge = valid and edge and group is not None
            inputs.append(f'{x if valid else 0} {int(filtered_edge)} {horizontal[20]} {group or 0}\n')
            frames.append((ns/1e6, data[0], x, valid, edge))
result = subprocess.run([args.binary, '--replay'], input=''.join(inputs),
                        capture_output=True, text=True, check=True)
values = [float(s) for s in result.stdout.splitlines()]
assert len(values) == len(frames)
capture = json.loads(Path(args.browser).read_text())
width = capture['geometry']['width']
for contact in capture['rows']:
    timestamp = contact['samples'][0][8]
    panel = bool(contact['target']['panel'])
    selected = [(f, v) for f, v in zip(frames, values)
                if f[3] and timestamp-700 < f[0] < timestamp+100
                and (f[1] in (0x0b, 0x0d, 0x1a)) == panel]
    pairs = [(a, b) for a, b in zip(selected, selected[1:]) if b[0][0]-a[0][0] < 30]
    if not pairs:
        continue
    old = max(abs(b[0][2]-a[0][2])*width for a, b in pairs)
    new = max(abs(b[1]-a[1])*width for a, b in pairs)
    print(f'target {contact["index"]+1}: max step {old:.2f} -> {new:.2f} CSS px')
