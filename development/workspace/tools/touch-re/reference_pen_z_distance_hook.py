"""Bounded ABI bridge for zero-force distance handling."""

import struct
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_z_distance import ZDistance


def run_distance(r, obj, valid, mode, physical, output, value):
    data = bytearray(r.uc.mem_read(obj, 0x1F0))
    cfg, history = struct.unpack_from("<2Q", data)
    state = ZDistance(
        data,
        bytes(r.uc.mem_read(cfg, 0x18)),
        r.read(0x1A2A60, "<d")[0],
        r.read(0x24DDD0, "<d")[0],
    )
    stats = bytearray(r.uc.mem_read(output, 0x46))
    state.put(0x1D8, output, "Q")
    state.handle(valid, value, mode, physical, stats)
    if state.average_update is not None:
        db = history + 0x2C
        index = r.read(db + 0x1B, "<B")[0]
        if index >= 8:
            raise ValueError("Unbounded recent pen index")
        r.write(db + index * 29 + 0x2A, "<Bf", 1, state.average_update)
        r.write(db + 0x10, "<I", (r.read(db + 0x10, "<I")[0] + 1) & 0xFFFFFFFF)
    r.uc.mem_write(obj, bytes(state.data))
    r.uc.mem_write(output, bytes(stats))


def install_reference_pen_z_distance(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        args = [uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(5)]
        value = struct.unpack(
            "<f", struct.pack("<I", uc.reg_read(arm.UC_ARM64_REG_S0))
        )[0]
        run_distance(r, *args, value)
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x64F728, end=0x64F728)
    return stats
