"""Private native-layout bridge for independent radius-history arithmetic."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_radius_history import update_radius


def install_reference_touch_radius_history(runtime):
    stats = {'calls': 0, 'held': 0, 'direct': 0, 'smoothed': 0}

    def replace(uc, address, size, unused):
        obj, track, blob = (uc.reg_read(reg) for reg in
                            (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1, arm.UC_ARM64_REG_X2))
        edge = runtime.read(blob+0x49, '<B')[0]
        retained = runtime.read(track+0x258, '<B')[0]
        history = runtime.read(track+0x252, '<H')[0]
        # The native leaf only dereferences this config on the smoothing path.
        alpha = 0.
        if (not edge or not retained) and history:
            cfg = runtime.read(obj+0x19600, '<Q')[0]
            alpha = runtime.read(cfg, '<f')[0]
        result, flag = update_radius(runtime.read(track+0x18, '<f')[0],
            runtime.read(blob+0x2c, '<f')[0], alpha, history, edge, retained)
        runtime.write(track+0x18, '<f', result)
        runtime.write(track+0x258, '<B', flag)
        stats['calls'] += 1
        stats['held' if edge and retained else 'smoothed' if history else 'direct'] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5e7cf8, end=0x5e7cf8)
    return stats
