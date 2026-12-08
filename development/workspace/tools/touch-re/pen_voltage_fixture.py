"""Explicit partial warm-state restoration from a private pre-capture snapshot.

Copies only accumulator/count/last-average scalars, never process pointers,
clock-relative fields, or the pen-ID state machine. Not a full runtime restore.
"""
import hashlib
import math
import struct

from pen_history_fixture import from_snapshot


STATE_ADDRESS = 0xd1d630 + 0x530 + 0xcb8 + 0x5c


def validate(snapshot, library_hash):
    history = from_snapshot(snapshot, library_hash)
    control = snapshot['algorithm_controls']['pen_voltage_average_state']
    if control['elf_address'] != STATE_ADDRESS:
        raise ValueError('Voltage state layout mismatch')
    raw = bytes.fromhex(control['hex'])
    if len(raw) != 28:
        raise ValueError('Expected 28 scalar voltage-state bytes')
    pen, _clock, total, count, alpha, initial, average = struct.unpack('<IIfIfff', raw)
    recent = bytes.fromhex(snapshot['pen_history']['recent_db_hex'])
    if (len(recent) != 0x11c or not recent[0x1a] or recent[0x1b] > 7 or
            struct.unpack_from('<I', recent)[0] != pen or not pen):
        raise ValueError('Voltage state and active pen identity differ')
    if recent[0x14:0x14 + 241] != history:
        raise ValueError('Recent-pen storage and live snapshot disagree')
    if (not all(math.isfinite(v) for v in (total, alpha, initial, average)) or
            not 0 <= total < 1e7 or not 0 < alpha < 1 or
            not 0 <= initial < 1e7 or not 0 <= average < 10):
        raise ValueError('Unbounded voltage snapshot')
    return raw, pen, count


def install(runtime, manager, snapshot, library_hash):
    raw, pen, count = validate(snapshot, library_hash)
    config = runtime.symbol('PS_CFG_DATA_Zeta')
    if hashlib.sha256(bytes(runtime.uc.mem_read(config, 41088))).hexdigest() != snapshot['config_sha256']:
        raise ValueError('Voltage snapshot configuration mismatch')
    obj = manager + 0x530 + 0xcb8
    if bytes(runtime.uc.mem_read(obj + 0x6c, 8)) != raw[16:24]:
        raise ValueError('Voltage averaging parameters differ')
    result = dict(scope='captured partial voltage state; not full lifecycle restoration',
                  pen_id=pen, count=count, applications=0)

    def step():
        if result['applications'] or runtime.read(obj + 0x5c, '<I')[0] != pen:
            return
        runtime.uc.mem_write(obj + 0x64, raw[8:16])
        runtime.uc.mem_write(obj + 0x74, raw[24:28])
        result['applications'] = 1

    return result, step
