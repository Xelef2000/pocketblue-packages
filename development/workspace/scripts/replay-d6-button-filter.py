#!/usr/bin/env python3
"""Replay evdev button states through the compiled production filter helper.

This checks output filtering, not raw DFT decoding or end-to-end GUI behavior.
"""
import argparse
import json
import subprocess

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('binary')
p.add_argument('captures', nargs='+')
args = p.parse_args()
for path in args.captures:
    frames = []
    button = proximity = False
    with open(path, encoding='utf-8') as stream:
        for line in stream:
            wall, _, _, typ, code, value = json.loads(line)
            if typ == 1 and code == 331:
                button = bool(value)
            if typ == 1 and code == 320:
                proximity = bool(value)
            if typ == 0 and code == 0:
                frames.append((wall//1000000, int(button), int(proximity)))
    result = subprocess.run([args.binary], input=''.join(f'{t} {b} {p}\n' for t,b,p in frames),
                            text=True, capture_output=True, check=True)
    filtered = list(map(int, result.stdout.split()))
    assert len(filtered) == len(frames)
    def rises(states):
        return sum(value and not prev for prev, value in zip([0]+states, states))
    before = rises([b for _, b, _ in frames])
    after = rises(filtered)
    print(f'{path}: {len(frames)} frames; button presses {before} -> {after}')
