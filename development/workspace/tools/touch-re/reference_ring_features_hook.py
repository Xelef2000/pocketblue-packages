"""Private ABI bridge for independently reconstructed ring normalization."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_ring_features import alternate_ring, normalize_ring


def install_reference_ring_features(runtime):
    stats = {'calls': 0, 'alternate': 0, 'silent_axes': 0}

    def replace(uc, address, size, unused):
        aux = uc.reg_read(arm.UC_ARM64_REG_X1)
        alternate = alternate_ring(runtime.read(aux + 0xe4c, '<2I'))
        samples = runtime.read(aux + (0x818 if alternate else 0x788), '<19I')
        runtime.write(aux + 0x8b0, '<19d', *normalize_ring(samples))
        stats['calls'] += 1
        stats['alternate'] += int(alternate)
        stats['silent_axes'] += sum(not any(samples[a*9:a*9+9]) for a in range(2))
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=0x672780, end=0x672780)
    return stats
