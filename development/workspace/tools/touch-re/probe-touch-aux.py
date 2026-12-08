#!/usr/bin/env python3
"""Private bounded auxiliary-only parser diagnostic; no error suppression."""
import argparse
from collections import deque
import json
import importlib.util
from pathlib import Path
from unicorn import UC_HOOK_BLOCK, arm64_const as arm
from touch_capture import paired_records, heat_sections


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('library')
    ap.add_argument('descriptor', type=Path)
    ap.add_argument('capture', type=Path)
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--initialize-telemetry', action='store_true')
    args = ap.parse_args()
    if args.output.exists():
        ap.error('output exists')
    spec = importlib.util.spec_from_file_location('touch_core', Path(__file__).with_name('probe-core.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    r, _, _ = module.initialize_core(args.library)
    parser, info, raw = r.alloc(0x7000), r.alloc(0xecec), r.alloc(4096)
    r.call(0x33c1d0, parser)
    r.call(0x33c1ec, parser, r.alloc(16))
    if args.initialize_telemetry:
        r.call(0x335304, r.alloc(0x2c760), info)
    blocks = deque(maxlen=80)
    def trace(uc, address, size, unused):
        owner = next((s.name for s in r.syms if s['st_value'] <= address < s['st_value']+s['st_size']), '')
        blocks.append(dict(pc=hex(address), function=owner,
                           x0=hex(uc.reg_read(arm.UC_ARM64_REG_X0))))
    r.uc.hook_add(UC_HOOK_BLOCK, trace)
    results = []
    for ns, frame in paired_records(args.capture, args.descriptor.read_bytes()):
        if frame[0] not in (10, 60):
            continue
        heat, (offset, length) = heat_sections(frame)
        if heat is not None:
            continue
        r.uc.mem_write(raw, frame)
        blocks.clear()
        r.call(0x349d60, parser, length, raw+offset, 0, info, int(frame[0] == 60))
        results.append(dict(timestamp_ns=ns, report_id=frame[0], auxiliary_size=length,
                            error=hex(r.read(parser+12, '<I')[0]), blocks=list(blocks)))
    with args.output.open('x') as out:
        json.dump(results, out, indent=2)
    print(json.dumps([{k: v for k, v in row.items() if k != 'blocks'} for row in results]))


if __name__ == '__main__':
    main()
