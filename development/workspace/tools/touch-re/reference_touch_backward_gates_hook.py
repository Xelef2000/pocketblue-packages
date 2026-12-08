"""Pinned memory bridge for backward-history border gates."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_backward_gates import border_threshold, backward_direction
from reference_touch_velocity_hook import put_float


def threshold(r, obj, frame):
    cfg = r.read(0xd2e3f0, '<Q')[0]
    managers = r.read(0xd2e270, '<Q')[0]
    index = r.read(obj+0x198, '<I')[0]
    manager = r.read(managers+index*8, '<Q')[0]
    irregular = r.read(manager+0x488+0x2eaf, '<B')[0]
    result = border_threshold(r.read(cfg+4, '<3f'), r.read(cfg+0x20, '<f')[0],
                              r.read(frame, '<B')[0], r.read(frame+3, '<B')[0],
                              r.read(obj+0x157, '<B')[0], irregular,
                              r.read(obj+0x141, '<B')[0], r.read(obj+0x1c1, '<B')[0],
                              r.read(obj+0x38, '<2f'), r.read(obj+0x28, '<2f'))
    return result, irregular


def direction(r, obj):
    cfg = r.read(0xd2e3f0, '<Q')[0]
    return backward_direction(r.read(obj+0x38, '<2f'), r.read(obj+0x28, '<2f'),
                              r.read(obj+0x30, '<2f'), r.read(obj+0x10e, '<B')[0],
                              r.read(obj+0x142, '<B')[0], *r.read(cfg+0x14, '<2f'))


def install_reference_touch_backward_gates(r):
    stats = dict(threshold_calls=0, irregular_counts={}, direction_calls=0, directions={})
    def replace(uc, address, size, unused):
        obj = uc.reg_read(arm.UC_ARM64_REG_X0)
        if address == 0x5ca0a0:
            value, irregular = threshold(r, obj, uc.reg_read(arm.UC_ARM64_REG_X1))
            put_float(uc, arm.UC_ARM64_REG_S0, value)
            stats['threshold_calls'] += 1
            stats['irregular_counts'][irregular] = stats['irregular_counts'].get(irregular, 0)+1
        else:
            value = direction(r, obj)
            uc.reg_write(arm.UC_ARM64_REG_W0, value)
            stats['direction_calls'] += 1
            stats['directions'][value] = stats['directions'].get(value, 0)+1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
    for address in (0x5ca0a0, 0x5ca194):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats
