"""Whole legacy digital wrapper, including output initialization and enable gate."""

from unicorn import UC_HOOK_CODE, arm64_const as arm
from reference_pen_legacy_flow_hook import run_legacy


def run_legacy_input(r, obj, output, source):
    r.uc.mem_write(output, bytes(10))
    r.write(output + 12, "<I", 0)
    if r.read(source + 0x10, "<B")[0]:
        run_legacy(r, obj, output, source)


def install_reference_pen_legacy_input(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        run_legacy_input(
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

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x691444, end=0x691444)
    return stats
