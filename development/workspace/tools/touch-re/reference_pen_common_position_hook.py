from unicorn import UC_HOOK_CODE, arm64_const as arm
from reference_direct_power import run_power


def run_common_position(r, obj, output, source):
    mode = r.read(source + 0x18, "<B")[0]
    if mode > 7:
        raise ValueError("unbounded pen processing mode")
    state = r.read(obj + 0x94 if mode == 5 else source + 0x1320 + mode * 4, "<I")[0]
    valid = state not in (2, 3, 4)
    r.write(obj + 0x1698, "<2B", valid, 1)
    hover = r.read(r.symbol("_ZN12PenHistoryDb9mInstanceE"), "<B")[0]
    consistent = run_power(
        r, obj, output, source, source + 0x558, hover, int(valid and mode in (1, 2))
    )
    if not consistent:
        r.write(obj + 0x1699, "<B", 0)


def install_reference_pen_common_position(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        run_common_position(
            r,
            *(
                uc.reg_read(reg)
                for reg in (
                    arm.UC_ARM64_REG_X0,
                    arm.UC_ARM64_REG_X1,
                    arm.UC_ARM64_REG_X2,
                )
            ),
        )
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x682340, end=0x682340)
    return stats
