#!/usr/bin/env python3
"""Validate the recovered pen callback boundary against the stock ARM64 code.

Synthetic intermediate records only: no DFT reconstruction, Android lifecycle,
or claimed replay of a real pen. Vendor binary stays local and hash-checked.
"""
import argparse
import json
import struct
from pathlib import Path
from stock_runtime import StockRuntime


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('library')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    r = StockRuntime(args.library)
    service, vtable, adaptor = r.alloc(8), r.alloc(64), r.alloc(32)
    r.write(service, '<Q', vtable)
    r.write(adaptor + 8, '<Q', service)
    # Disable optional diagnostic forwarding; no transport/logging is modeled.
    r.write(r.symbol('g_IsShouldSendVvToolReports'), '<B', 0)
    batches = []

    def receive(this, pointer, count, *unused):
        if this != service or count > 9:
            raise RuntimeError('Unexpected callback receiver/count')
        batches.append([bytes(r.uc.mem_read(pointer + i * 31, 31)) for i in range(count)])
        return 0

    r.callbacks['research_receive_pen_reports'] = receive
    r.write(vtable + 0x20, '<Q', r._external_address('research_receive_pen_reports'))
    identity = bytes.fromhex('0200000001000000')
    device = r.alloc(16)
    r.uc.mem_write(device, identity + bytes(8))
    # Distinct boundary/sentinel values expose signedness, offset and stride errors.
    states = (4, 5, 12, 28, 0, 0x25, 0x2c, 0x3c, 0x24)
    source, expected = r.alloc(40 * len(states)), []
    for i, state in enumerate(states):
        x, y = -123456 + i * 100003, 17455 - i * 271
        pressure, tilt_a, tilt_b = i * 8191, -9000 + i * 2000, 9000 - i * 1999
        unknown_a, unknown_b = 0xdead0000 + i, 0xa000 + i
        values = (state, x, y, pressure, tilt_a, tilt_b, unknown_a, unknown_b)
        r.write(source + i * 40 + 8, '<B3xiiHhh2xIH', *values)
        expected.append(struct.pack('<BiiHhhIH8s', *values, identity))
    results = []
    for count in (0, 1, 2, 9):
        batches.clear()
        r.call(0x2d6e9c, adaptor, source, count, device)
        if len(batches) != 1 or len(batches[0]) != count:
            raise RuntimeError(f'Callback shape mismatch for count {count}')
        for i, record in enumerate(batches[0]):
            # Bytes 0..1 remain unresolved; do not bless zero stack bytes as ABI.
            if record[2:] != expected[i]:
                raise RuntimeError(f'Output mismatch at count={count}, record={i}')
        results.append({'count': count, 'verified_records': count, 'status': 'pass'})
    # Validate the preceding reporter against independent protocol expectations.
    # Flags encode presence/contact/button in different positions at this stage.
    reporter, pen_hid, heat_pen = r.alloc(0x600), r.alloc(32), r.alloc(40)
    for flags in range(256):
        r.uc.mem_write(pen_hid, bytes(32))
        r.uc.mem_write(heat_pen, bytes([0xa5]) * 40)
        r.write(pen_hid + 1, '<B', flags)
        r.write(pen_hid + 4, '<iiHhhH', -12345, 67890, 65535, -9000, 9000, 0x9876)
        r.write(pen_hid + 24, '<IH', 0x1234abcd, 0xfedc)
        r.call(0x393010, reporter, heat_pen, pen_hid)
        mapped = (flags & 0x18) | ((flags >> 1) & 1) | ((flags & 1) << 2) | ((flags & 4) << 3)
        if r.read(heat_pen, '<Q')[0] != 0x9876:
            raise RuntimeError('Reporter counter expansion mismatch')
        if r.read(heat_pen + 8, '<B')[0] != mapped:
            raise RuntimeError(f'Reporter flags mismatch at {flags:#x}')
        if r.read(heat_pen + 12, '<iiHhh') != (-12345, 67890, 65535, -9000, 9000):
            raise RuntimeError('Reporter coordinate/pressure/tilt copy mismatch')
        if r.read(heat_pen + 28, '<IH') != (0x1234abcd, 0xfedc):
            raise RuntimeError('Reporter tail copy mismatch')
    result = {'scope': 'synthetic stock pen adaptor, not pen processing',
              'tests': results, 'imports': dict(r.hook_counts),
              'reporter_flag_cases': 256,
              'unresolved': ['output bytes 0..1', 'semantics of copied unknown fields',
                             'full initialization and pen reconstruction']}
    with args.output.open('x') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
