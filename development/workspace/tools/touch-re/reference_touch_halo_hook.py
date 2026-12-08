"""Private native-layout bridge for independent halo extraction."""
import struct
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_halo import halo_feature


def calculate(r, obj, heat, blob):
    cfg = r.read(obj+0x16608, '<Q')[0]
    signals = r.read(obj+0xc590, '<256f')
    height, width = r.read(obj+0x16524, '<2H')
    labels = bytes(r.uc.mem_read(obj, height*288))
    samples = bytes(r.uc.mem_read(heat, height*288))
    scale, first, second = r.read(cfg+0xf8, '<3f')
    total, feature = halo_feature(
        r.read(blob+0x30, '<4H'), width, height, r.read(blob+0x41, '<B')[0],
        lambda x, y: labels[y*288+x], lambda x, y: signals[samples[y*288+x]],
        signals[r.read(blob+0x4c, '<B')[0]], scale,
        r.read(obj+0xc578, '<f')[0], (first, second),
        struct.unpack('<f', struct.pack('<f', .0001))[0],
        r.read(blob+0x48, '<B')[0] == 1)
    r.write(blob+0x20, '<f', total)
    r.write(blob+0x94, '<f', feature)
    return total


def install_reference_touch_halo(r):
    stats = dict(calls=0, nonzero=0)
    def replace(uc, address, size, unused):
        total = calculate(r, uc.reg_read(arm.UC_ARM64_REG_X0),
                          uc.reg_read(arm.UC_ARM64_REG_X1),
                          uc.reg_read(arm.UC_ARM64_REG_X2))
        stats['calls'] += 1
        stats['nonzero'] += int(total != 0)
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5dc264, end=0x5dc264)
    return stats
