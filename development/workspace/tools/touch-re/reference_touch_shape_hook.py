"""Private interior-block bridge; not a standalone Android function ABI."""
import math
import struct
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_shape import shape_features


def calculate(r):
    uc = r.uc
    def scalar(index):
        return struct.unpack('<f', struct.pack('<I', uc.reg_read(getattr(arm, f'UC_ARM64_REG_S{index}'))))[0]
    blob = uc.reg_read(arm.UC_ARM64_REG_X21)
    context = r.read(uc.reg_read(arm.UC_ARM64_REG_X29)-8, '<Q')[0]
    count = r.read(blob+0x38, '<H')[0]
    result = shape_features(scalar(13), scalar(14), scalar(12),
                            r.read(blob+0x10, '<f')[0], count,
                            r.read(context+0xbc, '<B')[0], math.atan)
    r.write(blob+0x3e, '<h', result[0])
    r.write(blob+0x8c, '<2f', *result[1:])
    r.write(blob+0x9e, '<H', count)
    return result


def install_reference_touch_shape(r):
    stats = dict(calls=0)
    def replace(uc, address, size, unused):
        calculate(r)
        sp = uc.reg_read(arm.UC_ARM64_REG_SP)
        for index, offset, fmt in ((25, 8, '<I'), (22, 12, '<I'), (26, 4, '<I'), (28, 16, '<Q')):
            uc.reg_write(getattr(arm, f'UC_ARM64_REG_X{index}'), r.read(sp+offset, fmt)[0])
        stats['calls'] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, 0x5da150)
    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5da4f8, end=0x5da4f8)
    return stats
