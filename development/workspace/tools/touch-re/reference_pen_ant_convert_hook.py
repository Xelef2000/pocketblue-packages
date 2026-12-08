import struct
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_ant_convert import convert_ant


def run_ant_convert(r, obj, axis, bypass, flag, peak, value):
    if axis not in (0, 1):
        raise ValueError("invalid sensor axis")
    cfg = r.read(obj + 0x108, "<Q")[0]
    scale = r.read(cfg + 0x60 + axis * 4, "<f")[0]
    count = r.read(obj + 0x240, "<I")[0]
    enabled = 0 if count < 2 else r.read(r.read(obj + 0x258, "<Q")[0] + axis, "<B")[0]
    width = gap = 0
    starts, edges, seam = [], [], (0, 0)
    if count >= 2 and not enabled and not bypass & 1:
        if count > 3:
            raise ValueError("bounded sensor topology supports at most three regions")
        width = r.read(cfg + 0x18 + axis * 4, "<I")[0]
        gap = r.read(obj + 0x250, "<H")[0]
        table = r.read(obj + 0x248, "<Q")[0]
        starts = [
            r.read(table + region * 8 + axis * 2 + 4, "<B")[0]
            for region in range(count)
        ]
        edges = r.read(obj + 0xB74, "<2B")
        seam = r.read(obj + 0xB76, "<2H")
    result, new_flag = convert_ant(
        value,
        scale,
        count,
        enabled,
        bypass,
        peak,
        width,
        gap,
        starts,
        edges,
        seam,
        r.read(flag, "<B")[0],
    )
    r.write(flag, "<B", new_flag)
    return result & 0xFFFFFFFF


def install_reference_pen_ant_convert(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        value = struct.unpack(
            "<d", struct.pack("<Q", uc.reg_read(arm.UC_ARM64_REG_D0))
        )[0]
        result = run_ant_convert(
            r,
            *(
                uc.reg_read(reg)
                for reg in (
                    arm.UC_ARM64_REG_X0,
                    arm.UC_ARM64_REG_X1,
                    arm.UC_ARM64_REG_X2,
                    arm.UC_ARM64_REG_X3,
                    arm.UC_ARM64_REG_X4,
                )
            ),
            value,
        )
        uc.reg_write(arm.UC_ARM64_REG_X0, result)
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x668114, end=0x668114)
    return stats
