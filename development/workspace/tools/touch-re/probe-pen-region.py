#!/usr/bin/env python3
"""Bounded synthetic oracle for stock pen region routing, not full pen replay.

Runs the original routing routine and its real getters. Explicitly constructs
only the configuration/posture fields they consume; skips singleton constructors.
No factory calibration, Android runtime, sensor reconstruction or device writes.
"""
import argparse
import itertools
import json
import struct
from pathlib import Path

from stock_runtime import SHA256, StockRuntime


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('library')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    r = StockRuntime(args.library)
    config = r.alloc(0x900)
    r.write(r.symbol('_ZZN21ConfigurationDataBase8InstanceEvE8instance'), '<Q', config)
    r.write(r.symbol('_ZGVZN21ConfigurationDataBase8InstanceEvE8instance'), '<B', 1)
    posture = r.symbol('_ZZN14PostureManager8InstanceEvE9mInstance')
    r.write(r.symbol('_ZGVZN14PostureManager8InstanceEvE9mInstance'), '<B', 1)
    manager, report = r.alloc(0x160), r.alloc(32)
    results = []
    # Odd gaps test integer rounding; swapped region IDs test posture dependence.
    for topologies, gap, stitched, localize, left in itertools.product(
            (0, 1, 2, 3, 4), (0, 5, 120), (0, 1), (0, 1), (0, 1)):
        width = 8000  # Synthetic boundary, not a measured device dimension.
        boundary = width + gap // 2
        r.write(config + 0x38, '<B', topologies)
        r.write(config + 0x68, '<i', width)
        r.write(config + 0x863, '<B', localize)
        r.write(posture + 4, '<I', left)
        r.write(posture + 0x20, '<B', stitched)
        r.write(posture + 0x30, '<I', gap)
        for x in (-100, 0, boundary - 1, boundary, boundary + 1, 17455):
            original = bytearray([0xa5] * 32)
            struct.pack_into('<ii', original, 4, x, 1234)
            expected = bytearray(original)
            expected[21] = 0
            expected_manager = 0xabcdef01
            if topologies > 2:
                right_side = x > boundary
                expected[21] = 1 - left if right_side else left
                expected_manager = expected[21]
                if right_side and localize:
                    struct.pack_into('<i', expected, 4,
                                     x - boundary + (gap if stitched else 0))
            r.uc.mem_write(report, bytes(original))
            manager_before = bytearray([0x5a] * 0x160)
            struct.pack_into('<I', manager_before, 0x144, 0xabcdef01)
            r.uc.mem_write(manager, bytes(manager_before))
            manager_expected = bytearray(manager_before)
            struct.pack_into('<I', manager_expected, 0x144, expected_manager)
            r.call(0x3652d4, manager, report)
            if bytes(r.uc.mem_read(report, 32)) != expected:
                raise RuntimeError(f'Report mismatch: {(topologies, gap, stitched, localize, left, x)}')
            if bytes(r.uc.mem_read(manager, 0x160)) != manager_expected:
                raise RuntimeError('Manager state mismatch')
            results.append({'topologies': topologies, 'gap': gap, 'stitched': stitched,
                            'localize': localize, 'left_region': left, 'x': x,
                            'output_x': struct.unpack_from('<i', expected, 4)[0],
                            'region': expected[21], 'manager_region': expected_manager})
    if r.hook_counts:
        raise RuntimeError(f'Unexpected external calls: {dict(r.hook_counts)}')
    result = {'scope': 'synthetic region routing with real stock getters',
              'library_sha256': SHA256, 'passed_cases': len(results),
              'imports': dict(r.hook_counts), 'cases': results,
              'limitations': ['synthetic state, not full initialization',
                              'no claim about live configuration values',
                              'no DFT/position/pressure reconstruction']}
    with args.output.open('x') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    print(f'PASS: {len(results)} region cases; no external calls')


if __name__ == '__main__':
    main()
