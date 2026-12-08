from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_hover_com import hover_com


def run_hover_com(r, obj, source, x, y, raw):
    powers = [r.read(obj + offset, "<5I") for offset in (0x170, 0x194)]
    # A flat axis returns before consulting the DFT selectors.
    from pen_acos import f32
    import math

    if any(len({int(f32(math.sqrt(f32(v)))) for v in axis}) == 1 for axis in powers):
        r.write(obj + 0xE8, "<2I", 6, 6)
        return
    selectors = r.read(source + 0x2B1, "<2B")
    if any(selector >= 16 for selector in selectors):
        raise ValueError("hover DFT selector outside bounded 16-window bank")
    starts = [
        r.read(raw + bank + selector * 0x30 + 0x2C, "<B")[0]
        for bank, selector in zip((0x300, 0), selectors)
    ]
    result = hover_com(powers, starts)
    r.write(x, "<f", result[0])
    r.write(y, "<f", result[1])


def install_reference_pen_hover_com(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        run_hover_com(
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
        )
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x667ED8, end=0x667ED8)
    return stats
