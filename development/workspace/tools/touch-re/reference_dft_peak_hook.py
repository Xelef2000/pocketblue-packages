"""Private bridge for the nine-bin stock DFT peak helper."""
from unicorn import UC_HOOK_CODE, arm64_const as arm

from pen_dft_peak import find_peak


def install_reference_dft_peak(runtime):
    stats = {'calls': 0, 'empty': 0, 'zero_power': 0}

    def replace(uc, address, size, unused):
        index_out, power_out, dft, start, end = [uc.reg_read(reg) for reg in (
            arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1, arm.UC_ARM64_REG_X2,
            arm.UC_ARM64_REG_X3, arm.UC_ARM64_REG_X4)]
        start, end = start & 255, end & 255
        if start < end:
            if end > 9:
                raise ValueError('Unverified DFT window length')
            real, imag = runtime.read(dft+8, '<9h'), runtime.read(dft+0x1a, '<9h')
        else:
            real, imag = (), ()
        index, power = find_peak(real, imag, start, end)
        runtime.write(index_out, '<B', index)
        runtime.write(power_out, '<I', power)
        stats['calls'] += 1
        stats['empty'] += start >= end
        stats['zero_power'] += power == 0
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=0x6870d4, end=0x6870d4)
    return stats
