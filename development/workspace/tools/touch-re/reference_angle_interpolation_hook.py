"""Private scalar ABI adapter for angle interpolation and its retained history."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_angle_interpolation import interpolate_angle


def install_reference_angle_interpolation(r):
    stats = dict(calls=0)
    def replace(uc, address, size, unused):
        obj, history, value = (uc.reg_read(reg) for reg in
            (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1, arm.UC_ARM64_REG_W2))
        result, samples = interpolate_angle(r.read(history, '<4H'), value & 65535,
            r.read(obj+0x104, '<I')[0])
        r.write(history, '<4H', *samples)
        uc.reg_write(arm.UC_ARM64_REG_W0, result)
        stats['calls'] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5ec51c, end=0x5ec51c)
    return stats
