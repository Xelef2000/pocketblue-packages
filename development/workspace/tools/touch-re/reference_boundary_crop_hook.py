"""Private replay bridge for independent physical-boundary cropping."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_boundary_crop import crop_boundary


def install_reference_boundary_crop(runtime):
    stats = {'calls': 0, 'changed_xy': 0, 'cleared': 0}

    def replace(uc, address, size, unused):
        obj, report, physical = (uc.reg_read(reg) for reg in
                                (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1, arm.UC_ARM64_REG_X2))
        cfg = runtime.read(obj + 8, '<Q')[0]
        xy = runtime.read(report, '<ii')
        out, category, mask, clear = crop_boundary(
            xy, runtime.read(obj + 0x30, '<ii'), runtime.read(physical, '<4i'),
            runtime.read(report + 0xa8, '<I')[0], runtime.read(cfg + 0x10, '<h')[0],
            runtime.read(cfg + 0xe, '<h')[0],
            started=bool(runtime.read(obj + 0x22, '<B')[0]),
            prediction_enabled=bool(runtime.read(cfg + 0x1c, '<B')[0]),
            previous_valid=bool(runtime.read(obj + 0x109, '<B')[0]))
        runtime.write(report, '<ii', *out)
        runtime.write(report + 0xa8, '<I', category)
        if clear:
            runtime.write(obj + 0x22, '<H', 0)
        stats['calls'] += 1
        stats['changed_xy'] += out != xy
        stats['cleared'] += clear
        uc.reg_write(arm.UC_ARM64_REG_W0, mask)
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5f7b70, end=0x5f7b70)
    return stats
