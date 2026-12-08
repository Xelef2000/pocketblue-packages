"""Private pinned scalar ABI adapter; never executes the replaced stock body."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_interpolation_correction import InterpolationCorrection


def install_reference_interpolation_correction(runtime):
    stats = {'calls': 0}

    def replace(uc, address, size, unused):
        obj, report = (uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1))
        stage = InterpolationCorrection(
            runtime.read(obj + 0xc0, '<2i'), runtime.read(obj + 0xa8, '<2i'),
            runtime.read(obj + 0xd8, '<2i'), runtime.read(obj + 0xe0, '<2I'))
        cfg = runtime.read(obj, '<Q')[0]
        result, valid, hold = stage.update(
            category=runtime.read(report + 0xa8, '<I')[0],
            report_state=runtime.read(report + 0xa0, '<I')[0],
            valid=runtime.read(report + 0xb6, '<B')[0],
            hold=runtime.read(report + 0xb7, '<B')[0],
            xy=runtime.read(report, '<2i'), correction=runtime.read(report + 0x24, '<2i'),
            methods=runtime.read(report + 0x8c, '<2I'),
            mode=runtime.read(obj + 0x104, '<I')[0],
            previous_mode=runtime.read(obj + 0x100, '<I')[0],
            prior_category=runtime.read(obj + 0xa0, '<I')[0],
            weight=runtime.read(cfg + 0x30, '<f')[0])
        runtime.write(obj + 0xc0, '<2i', *stage.retained)
        runtime.write(obj + 0xa8, '<2i', *stage.previous)
        runtime.write(obj + 0xd8, '<2i', *stage.previous_xy)
        runtime.write(obj + 0xe0, '<2I', *stage.methods)
        runtime.write(report + 0x24, '<2i', *result)
        runtime.write(report + 0xb6, '<2B', valid, hold)
        stats['calls'] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5ec9fc, end=0x5ec9fc)
    return stats
