"""Private ABI bridge for bounded power assembly; no nested stock algorithm calls."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_power_assembly import assemble_windows


def install_reference_power_assembly(runtime):
    stats = {'calls': 0, 'tip_only': 0, 'tip_and_ring': 0,
             'inconsistent': 0, 'boundary': 0}

    def replace(uc, address, size, unused):
        obj, out, inp, dfts, hover, ring = [uc.reg_read(reg) for reg in (
            arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1, arm.UC_ARM64_REG_X2,
            arm.UC_ARM64_REG_X3, arm.UC_ARM64_REG_X4, arm.UC_ARM64_REG_X5)]
        if hover not in (0, 1, 2):
            raise ValueError('Unverified hover mode')
        count = 2 if ring & 1 else 1
        config = runtime.read(runtime.read(0xc2e3a8, '<Q')[0], '<Q')[0]
        coefficients = tuple(runtime.read(config+0x140+hover*16+axis*8, '<2f')
                             for axis in range(2))
        roi = tuple(runtime.read(inp+7+axis*2, '<2B') for axis in range(2))
        windows = []
        for transmitter in range(count):
            pair = []
            for axis in range(2):
                selector = runtime.read(inp+0x12e4+transmitter*2+axis, '<B')[0]
                if selector >= 16:
                    raise ValueError('Unverified DFT selector')
                dft = dfts + (0x300 if axis == 0 else 0) + selector*0x30
                start, end, center = runtime.read(dft+0x2c, '<bbB')
                if (start, end) != (center-4, center+4):
                    raise ValueError('Nonstandard nine-bin DFT window')
                pair.append((runtime.read(dft+8, '<9h'), runtime.read(dft+0x1a, '<9h'), center))
            windows.append(tuple(pair))
        powers, consistent, boundary = assemble_windows(
            windows, roi, coefficients, runtime.read(obj+0x1694, '<2H'))
        for transmitter, pair in enumerate(powers):
            for axis, (cooked, raw) in enumerate(pair):
                offset = transmitter*0x48+axis*0x24
                runtime.write(obj+0x1570+offset, '<9I', *cooked)
                runtime.write(obj+0x1600+offset, '<9I', *raw)
                runtime.write(obj+0x1690+transmitter*2+axis, '<B', windows[transmitter][axis][2])
        runtime.write(out+0x178, '<B', boundary)
        stats['calls'] += 1
        stats['tip_and_ring' if count == 2 else 'tip_only'] += 1
        stats['inconsistent'] += not consistent
        stats['boundary'] += boundary
        uc.reg_write(arm.UC_ARM64_REG_X0, int(consistent))
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=0x683168, end=0x683168)
    return stats
