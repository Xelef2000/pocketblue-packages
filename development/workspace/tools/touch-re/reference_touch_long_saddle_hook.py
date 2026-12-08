"""Private adapter for the independent long-saddle peak rule."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_long_saddle import suppress_long_saddles


def calculate(r, obj, heat, blob):
    count = r.read(blob+0x4d, '<B')[0]
    if count > 12:
        raise ValueError('Peak list exceeds bounded storage')
    peaks = [r.read(blob+0x50+i*6, '<2HB') for i in range(count)]
    if any(x >= 288 or y >= 288 for x, y, _ in peaks):
        raise ValueError('Peak outside bounded heatmap')
    cfg = r.read(obj+0x16608, '<Q')[0]
    def signal(x, y):
        sample = r.read(heat+y*288+x, '<B')[0]
        return r.read(obj+0xc590+sample*4, '<f')[0]
    return peaks, suppress_long_saddles(peaks, signal, r.read(cfg+0xdc, '<i')[0],
                                      r.read(cfg+0xe0, '<f')[0])


def install_reference_touch_long_saddle(r):
    stats = {'calls': 0, 'cleared': 0}

    def replace(uc, address, size, unused):
        obj, heat, blob = [uc.reg_read(reg) for reg in
                          (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1, arm.UC_ARM64_REG_X2)]
        before, after = calculate(r, obj, heat, blob)
        for i, (_, _, flag) in enumerate(after):
            r.write(blob+0x54+i*6, '<B', flag)
            stats['cleared'] += int(before[i][2] != 0 and flag == 0)
        stats['calls'] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5e3a18, end=0x5e3a18)
    return stats
