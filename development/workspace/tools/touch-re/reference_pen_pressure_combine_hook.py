from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_pressure_combine import combine_pressure


def run_pressure_combine(r, obj, output, source):
    result = bytearray(r.uc.mem_read(output, 0xC8))
    threshold = r.read(r.read(obj + 0x40, "<Q")[0], "<f")[0]
    combine_pressure(result, bytes(r.uc.mem_read(source, 0x460)), threshold)
    r.uc.mem_write(output, bytes(result))


def install_reference_pen_pressure_combine(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        run_pressure_combine(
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

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x685E50, end=0x685E50)
    return stats
