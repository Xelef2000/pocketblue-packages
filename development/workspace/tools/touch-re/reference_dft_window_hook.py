"""Strict private bridge for ordinary valid nine-bin power windows."""
from unicorn import UC_HOOK_CODE, arm64_const as arm

from pen_dft_window import power_window


def install_reference_dft_window(runtime):
    stats = {'calls': 0, 'axes': [0, 0], 'hover_modes': {}, 'extrapolated_windows': 0}

    def replace(uc, address, size, unused):
        dft, cooked, raw, axis, hover, roi = [uc.reg_read(reg) for reg in (
            arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1, arm.UC_ARM64_REG_X2,
            arm.UC_ARM64_REG_X3, arm.UC_ARM64_REG_X4, arm.UC_ARM64_REG_X5)]
        start, end, center = runtime.read(dft+0x2c, '<bbB')
        if axis not in (0, 1) or hover not in (0, 1, 2):
            raise ValueError(f'Unverified power-window axis/mode: {axis}/{hover}')
        if start != center-4 or end != center+4:
            raise ValueError(f'Unverified power-window shape: {start}/{end}/{center}')
        bounds = runtime.read(roi+axis*2, '<2B')
        config = runtime.read(runtime.read(0xc2e3a8, '<Q')[0], '<Q')[0]
        coefficients = runtime.read(config+0x140+hover*16+axis*8, '<2f')
        result = power_window(runtime.read(dft+8, '<9h'), runtime.read(dft+0x1a, '<9h'),
                              center, bounds, coefficients)
        runtime.write(cooked, '<9I', *result[0])
        runtime.write(raw, '<9I', *result[1])
        stats['calls'] += 1
        stats['axes'][axis] += 1
        stats['hover_modes'][str(hover)] = stats['hover_modes'].get(str(hover), 0)+1
        stats['extrapolated_windows'] += start < bounds[0] or end > bounds[1]
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=0x686374, end=0x686374)
    return stats
