"""Private ABI and immutable coefficient bridge for pressure curves."""

from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_pressure_curve import adjust_pressure


def coefficients(r):
    return tuple(
        (
            r.read(a, "<d")[0],
            r.read(b, "<d")[0],
            r.read(0x5D1A0 + i * 8, "<d")[0],
            r.read(0x53C50 + i * 8, "<d")[0],
            r.read(0x5ACC0 + i * 8, "<d")[0],
        )
        for i, (a, b) in enumerate(((0x1A2A68, 0x1B3C48), (0x1C4FC0, 0x280F78)))
    )


def install_reference_pen_pressure_curve(r):
    constants = coefficients(r)
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        obj, output = (
            uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1)
        )
        profile = bytes(uc.mem_read(obj + 0x1C, 12))
        r.write(
            output, "<H", adjust_pressure(r.read(output, "<H")[0], profile, constants)
        )
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x686150, end=0x686150)
    return stats
