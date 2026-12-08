"""Private, nonaliased ABI bridge for tip/ring cross features."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_cross_features import cross_features


def install_reference_cross_features(runtime):
    stats = {'calls': 0}

    def replace(uc, address, size, unused):
        tip, ring, output = (uc.reg_read(reg) for reg in
                            (arm.UC_ARM64_REG_X1, arm.UC_ARM64_REG_X2, arm.UC_ARM64_REG_X3))
        if any(max(output, start) < min(output+144, start+length)
               for start, length in ((tip, 40), (ring, 72))):
            raise ValueError('Unverified aliased cross-feature buffers')
        values = cross_features(runtime.read(tip, '<5d'), runtime.read(ring, '<9d'))
        runtime.write(output, '<18d', *values)
        stats['calls'] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=0x671b40, end=0x671b40)
    return stats
