"""Private bounded coarse-angle feature bridge."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_coarse_angles import coarse_angles


def install_reference_coarse_angles(runtime):
    stats = {'calls': 0, 'capped_tilt': 0}

    def replace(uc, address, size, unused):
        obj, aux = (uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1))
        cfg = runtime.read(obj + 0x108, '<Q')[0]
        result = coarse_angles(runtime.read(aux + 0xbb8, '<d')[0],
                               runtime.read(aux + 0xc28, '<d')[0],
                               runtime.read(cfg + 0x58, '<ff'),
                               runtime.read(obj + 0x18, '<f')[0])
        runtime.write(aux + 0xc30, '<2d', *result)
        stats['calls'] += 1
        stats['capped_tilt'] += result[0] == 80.
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=0x672c00, end=0x672c00)
    return stats
