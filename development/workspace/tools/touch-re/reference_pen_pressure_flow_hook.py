"""Complete pressure processing using reconstructed analog and digital stages."""

from unicorn import UC_HOOK_CODE, arm64_const as arm
from reference_pen_analog_pressure_hook import make_analog_pressure
from reference_pen_pressure_helpers_hook import run_pressure_helper
from reference_pen_pressure_combine_hook import run_pressure_combine
from reference_pen_pressure_curve_hook import coefficients
from pen_pressure_curve import adjust_pressure


def make_pressure_flow(r):
    analog = make_analog_pressure(r)
    constants = coefficients(r)
    scratch = r.alloc(0x530)
    incoming, result = scratch, scratch + 0x460

    def run(obj, source, out, digital):
        r.uc.mem_write(scratch, bytes(0x528))
        if r.read(out + 0xE1, "<B")[0]:
            r.write(out + 0xE6, "<B", 0)
            r.write(out + 0x74, "<H", 0)
            r.write(out + 0xD8, "<I", 2)
        else:
            run_pressure_helper(r, 0x682DA4, obj, out, digital, incoming, source)
            pressure = obj + 0x1408
            analog(pressure, result, incoming)
            run_pressure_combine(r, pressure, result, incoming)
            value = r.read(result, "<H")[0]
            if value != 65535:
                r.write(
                    result,
                    "<H",
                    adjust_pressure(
                        value, bytes(r.uc.mem_read(pressure + 0x1C, 12)), constants
                    ),
                )
            run_pressure_helper(r, 0x683034, obj, out, result)
        r.write(out + 0xA0, "<I", 0xFFFFFFFF)

    return run


def install_reference_pen_pressure_flow(r):
    run = make_pressure_flow(r)
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        run(*(uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(4)))
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x682520, end=0x682520)
    return stats
