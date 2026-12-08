"""Whole analog voltage and zero-force distance processing."""

from unicorn import UC_HOOK_CODE, arm64_const as arm
from reference_pen_analog_zero_calculators_hook import voltage, distance
from reference_pen_analog_zero_signals_hook import run_zero_signals


def make_analog_zero_flow(r):
    scratch = r.alloc(8)

    def run(obj, source, out):
        r.write(out + 8, "<B", 0)
        r.write(out, "<B", 0)
        r.write(out + 0x10, "<Q", 0)
        r.write(obj + 0xB0, "<Q", out + 0x10)
        if not r.read(source + 0x95, "<B")[0]:
            return
        control = r.read(obj + 0xAC, "<B")[0]
        r.write(scratch, "<H", 65535)
        if not run_zero_signals(
            r, 0x6963E4, [obj, r.read(source + 0x9D, "<B")[0], scratch]
        ):
            return
        vendor = r.read(scratch, "<H")[0]
        r.write(scratch + 2, "<B", 1)
        if not run_zero_signals(r, 0x697408, [obj, source, vendor, scratch + 2]):
            return
        pointer = r.read(obj + 0xB0, "<Q")[0]
        r.write(pointer, "<I", (r.read(pointer, "<I")[0] + 1) & 0xFFFFFFFF)
        cfg = r.read(obj, "<Q")[0] + vendor * 0x1658
        if not r.read(source + 0x9E, "<B")[0]:
            r.write(out + 0xC, "<f", voltage(r, obj + 0x14, obj + 0xA4, cfg + 8))
            r.write(out + 8, "<B", 1)
            pointer = r.read(obj + 0xB0, "<Q")[0] + 4
            r.write(pointer, "<I", (r.read(pointer, "<I")[0] + 1) & 0xFFFFFFFF)
        if control == 1 and r.read(source + 0x9C, "<B")[0]:
            result = distance(
                r,
                obj + 0x14,
                obj + 0xA4,
                cfg + 0x2E0,
                r.read(source + 0x98, "<f")[0],
                r.read(scratch + 2, "<B")[0],
                r.read(source + 0xB4, "<I")[0],
                out + 4,
            )
            r.write(out, "<B", result & 1)

    return run


def install_reference_pen_analog_zero_flow(r):
    run = make_analog_zero_flow(r)
    stats = dict(
        calls=0, libm="host exp rounded to binary32, matching replay oracle convention"
    )

    def replace(uc, address, size, unused):
        run(*(uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(3)))
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x695234, end=0x695234)
    return stats
