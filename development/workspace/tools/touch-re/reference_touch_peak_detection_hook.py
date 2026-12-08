"""Private ABI adapter for independent peak selection."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_peak_detection import is_peak


def calculate(r, obj, heat, packed):
    x, y = packed & 65535, (packed >> 16) & 65535
    height, width = r.read(obj+0x16524, '<2H')
    if not (0 <= x < width <= 288 and 0 <= y < height <= 288):
        raise ValueError('Unsupported peak geometry')
    cfg = r.read(obj+0x16608, '<Q')[0]
    def signal(u, v):
        sample = r.read(heat+v*288+u, '<B')[0]
        return r.read(obj+0xc590+4*sample, '<f')[0]
    return is_peak(x, y, signal, width, height, r.read(cfg+0xcc, '<f')[0])


def install_reference_touch_peak_detection(r):
    stats = {'calls': 0, 'accepted': 0, 'capacity_rejected': 0}
    def replace(uc, address, size, unused):
        obj, heat, blob, packed = [uc.reg_read(reg) for reg in
            (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1,
             arm.UC_ARM64_REG_X2, arm.UC_ARM64_REG_X3)]
        if calculate(r, obj, heat, packed):
            count = r.read(blob+0x4d, '<B')[0]
            if count < 10:
                r.write(blob+0x50+count*6, '<2HB', packed & 65535, (packed >> 16) & 65535, 1)
                r.write(blob+0x4d, '<B', count+1)
                stats['accepted'] += 1
            else:
                stats['capacity_rejected'] += 1
        stats['calls'] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5dbf58, end=0x5dbf58)
    return stats
