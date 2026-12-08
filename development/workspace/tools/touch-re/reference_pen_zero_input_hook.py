from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_zero_force_input import prepare_zero_force
from reference_pen_zero_force_hook import run_zero_force


def install_reference_pen_zero_input(r):
    scratch = r.alloc(0x28)
    pressure = r.symbol("g_IsPenPressureEnabled")
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        obj, source, output = [
            uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(3)
        ]
        prepared = prepare_zero_force(
            bytes(uc.mem_read(source, 0x14C)), r.read(pressure, "<B")[0]
        )
        uc.mem_write(scratch, bytes(prepared))
        run_zero_force(r, obj + 0xCB8, scratch, output + 0x140)
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5F2CA4, end=0x5F2CA4)
    return stats
