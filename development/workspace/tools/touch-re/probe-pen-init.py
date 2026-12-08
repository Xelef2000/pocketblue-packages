#!/usr/bin/env python3
"""Exercise stock pen initialization with declared synthetic persistence.

Not Android lifecycle parity: stock Zeta/model selection, neutral alignment, an existing
synthetic host ID and absent optional settings. Executes the manager singleton
construction path, not all ELF constructors. No hardware I/O.
Unknown imports abort. Private results must not be treated as live calibration.
"""
import argparse
import json
import math
import struct
from pathlib import Path
from unicorn import arm64_const as arm
from stock_runtime import SHA256, StockRuntime


def initialize(library, *, stats_counters=False, project_models=True, speed_history=True,
               recent_pens=None, heap_capacity_mib=32):
    if recent_pens is not None:
        from pen_history_fixture import validate_history
        validate_history(recent_pens)
    r = StockRuntime(library, heap_capacity_mib=heap_capacity_mib)
    config = r.symbol('PS_CFG_DATA_Zeta')
    database = r.symbol('_ZZN21ConfigurationDataBase8InstanceEvE8instance')
    if project_models:
        # Explicitly scoped ELF initializer: builds project metadata used by
        # the database constructor. This is not all ELF/runtime initialization.
        r.call(0x367d90)
        r.call(0x368048, database)
        r.call(0x389adc, database, 3101)
        if r.read(database, '<Q')[0] != config or r.read(database + 24, '<Q')[0] != 5:
            raise RuntimeError('Unexpected Zeta configuration/model registry')
    else:
        r.write(database, '<Q', config)
    r.write(r.symbol('_ZGVZN21ConfigurationDataBase8InstanceEvE8instance'), '<B', 1)
    if speed_history:
        # Separate ELF initializer for speed-history weights/count and scale.
        # No processing method is patched or bypassed.
        r.call(0x6621c8)
        if r.read(r.symbol('_ZN25PenSpeedEstimationManager18mSpeedHistoryCountE'), '<Q')[0] != 3:
            raise RuntimeError('Unexpected speed-history configuration')
    r.research_stats_fixture = None
    if stats_counters:
        from stock_stats_fixture import initialize_stats_counters
        r.research_stats_fixture = initialize_stats_counters(r)
    # The real singleton path constructs embedded C++ containers. A zero-filled
    # allocation can survive Init but leaves list sentinels invalid in replay.
    manager = r.call(0x2f6c14)
    if not 0 < manager < 0x1000000:
        raise RuntimeError('Unexpected stock manager singleton address')
    storage, vtable = r.alloc(8), r.alloc(64)
    r.write(storage, '<Q', vtable)
    reads = []
    saved = {10: struct.pack('<H', 1234)}
    if recent_pens is not None:
        saved[1] = recent_pens
    r.research_storage_writes = []

    def read_setting(this, key, buffer, length, *unused):
        size = r.read(length, '<I')[0]
        if this != storage or (key, size) not in ((1, 241), (10, 2), (0, 24), (6, 2)):
            raise RuntimeError(f'Unmodeled storage read {(key, size)}')
        reads.append({'key': key, 'size': size, 'present': key in saved})
        if key in saved:
            r.uc.mem_write(buffer, saved[key])
            return 0
        return 1  # Explicit missing-setting path, not zero-filled success.

    def write_setting(this, key, buffer, size, option, *unused):
        if this != storage or (key, size, option) != (1, 241, 0):
            raise RuntimeError(f'Unmodeled storage write {(key, size, option)}')
        # Persist only within this emulator instance. Never touch phone/files.
        saved[key] = bytes(r.uc.mem_read(buffer, size))
        r.research_storage_writes.append({'key': key, 'size': size})
        return 0

    def logbf(*unused):
        bits = r.uc.reg_read(arm.UC_ARM64_REG_S0)
        value = struct.unpack('<f', struct.pack('<I', bits))[0]
        # This bounded fixture permits only positive finite inputs. Do not
        # silently model errno/FP exceptions or non-finite cases.
        if not math.isfinite(value) or value <= 0:
            raise RuntimeError(f'Unmodeled logbf input {value}')
        exponent = math.frexp(value)[1] - 1
        result = struct.unpack('<I', struct.pack('<f', exponent))[0]
        r.uc.reg_write(arm.UC_ARM64_REG_S0, result)
        return None

    r.callbacks['research_storage_read'] = read_setting
    r.callbacks['research_storage_write'] = write_setting
    r.callbacks['logbf'] = logbf
    def scalbnf(exponent, *unused):
        bits = r.uc.reg_read(arm.UC_ARM64_REG_S0)
        value = struct.unpack('<f', struct.pack('<I', bits))[0]
        exponent = struct.unpack('<i', struct.pack('<I', exponent & 0xffffffff))[0]
        if not math.isfinite(value) or abs(exponent) > 126:
            raise RuntimeError('Unmodeled scalbnf range')
        result = math.ldexp(value, exponent)
        if result != 0 and not 2 ** -126 <= abs(result) < 2 ** 128:
            raise RuntimeError('Unmodeled scalbnf underflow/overflow')
        r.uc.reg_write(arm.UC_ARM64_REG_S0,
                       struct.unpack('<I', struct.pack('<f', result))[0])
        return None

    r.callbacks['scalbnf'] = scalbnf
    def hypotf(*unused):
        values = [struct.unpack('<f', struct.pack('<I', r.uc.reg_read(reg)))[0]
                  for reg in (arm.UC_ARM64_REG_S0, arm.UC_ARM64_REG_S1)]
        if not all(math.isfinite(value) for value in values):
            raise RuntimeError('Unmodeled non-finite hypotf input')
        result = math.hypot(*values)
        r.uc.reg_write(arm.UC_ARM64_REG_S0,
                       struct.unpack('<I', struct.pack('<f', result))[0])
        return None

    r.callbacks['hypotf'] = hypotf
    r.write(vtable + 16, '<Q', r._external_address('research_storage_read'))
    r.write(vtable + 24, '<Q', r._external_address('research_storage_write'))
    # Non-owning shared_ptr-shaped references: object pointer + null control
    # block. Ownership/destruction behavior is deliberately outside this probe.
    storage_ref, timer_ref = r.alloc(16), r.alloc(16)
    r.write(storage_ref, '<Q', storage)
    r.write(timer_ref, '<Q', r.alloc(8))
    alignment = r.alloc(24)
    r.call(0x35d50c, manager, timer_ref, storage_ref, alignment)
    if stats_counters:
        stats = r.symbol('_ZZN12StatsManager8InstanceEvE8instance')
        expected_stats = r.call(0x3a0598, stats, 6)
        if not expected_stats or r.read(manager + 0x3490, '<Q')[0] != expected_stats:
            raise RuntimeError('Pen manager cached an invalid PenStudyStats pointer')
    if [(item['key'], item['size']) for item in reads] != [(1, 241), (10, 2), (0, 24), (6, 2)]:
        raise RuntimeError('Unexpected initialization storage sequence')
    # Check wiring, not just a successful return. These offsets were recovered
    # independently from the initialization routines and their consumers.
    for offset, expected in ((0x3310, 0), (0x3318, config + 0x11c),
                             (0x3320, config + 0x280), (0x3328, config + 0x1e0),
                             (0x34d8, storage), (0x34e8, alignment)):
        if r.read(manager + offset, '<Q')[0] != expected:
            raise RuntimeError(f'Initialization pointer mismatch at {offset:#x}')
    if r.read(manager + 0x149, '<B')[0] != r.read(config + 0x38, '<B')[0] - 1:
        raise RuntimeError('Topology initialization mismatch')
    return r, manager, reads


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('library')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    r, manager, reads = initialize(args.library)
    result = {'scope': 'synthetic manager initialization only',
              'library_sha256': SHA256, 'status': 'returned',
              'manager_bytes_148_149': list(r.read(manager + 0x148, '<BB')),
              'storage_reads': reads, 'imports': dict(r.hook_counts),
              'limitations': ['neutral alignment', 'not live configuration',
                              'no raw pen replay', 'ownership lifecycle untested',
                              'host math hooks are not bit-exact Bionic validation']}
    with args.output.open('x') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
