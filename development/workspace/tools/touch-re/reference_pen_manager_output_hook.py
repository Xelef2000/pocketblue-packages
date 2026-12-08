"""Whole manager report assembly and panel routing over owned preparation."""

from unicorn import UC_HOOK_CODE, arm64_const as arm
from reference_pen_manager_report_hook import prepare_report
from reference_pen_manager_prepare_hook import run_manager_prepare


def update_reporter(r, obj):
    count = r.read(obj + 0x47F, "<B")[0]
    if count > 9:
        raise ValueError("pen report count outside nine-report layout")
    r.write(obj, "<B", count)
    for index in range(count):
        source, output = obj + 0x35C + index * 20, obj + 4 + index * 32
        timestamp = (r.read(source, "<H")[0] + index) & 65535
        prepare_report(r, obj, source, output, timestamp, 1)
        run_manager_prepare(r, 0x3652D4, [obj, output])
        history = r.read(obj + 0x34F8, "<Q")[0]
        r.write(output + 28, "<2B", 0x5E, 4)
        r.uc.mem_write(output + 24, bytes(r.uc.mem_read(history + 0x30, 4)))


def install_reference_pen_manager_output(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        update_reporter(r, uc.reg_read(arm.UC_ARM64_REG_X0))
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x361944, end=0x361944)
    return stats
