"""Whole per-track force-OTFC policy replacement."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_detection_otfc import update_policy


def install_reference_touch_detection_otfc(r):
    stats = dict(calls=0, paths={})
    def bridge(uc, address, size, unused):
        obj, track = (uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1))
        cfg = r.read(obj+0x16610, '<Q')[0]
        stats['calls'] += 1
        if not r.read(cfg+10, '<H')[0]:
            path = 'disabled'
        else:
            state, streak, aggregate, allowed, path = update_policy(
                True, r.read(cfg, '<f')[0], r.read(cfg+13, '<B')[0], r.read(cfg+14, '<2B'),
                r.read(track+0x1c, '<2f'), r.read(track+0x48, '<I')[0], r.read(track+0x4c, '<B')[0],
                r.read(track+0x36, '<B')[0], r.read(obj+0x1662d, '<B')[0],
                r.read(track+0x24, '<4H'), r.read(obj+0x16620, '<4H'), r.read(obj+0x1662a, '<3B'))
            r.write(track+0x48, '<I', state)
            r.write(track+0x4c, '<B', streak)
            r.write(obj+0x16620, '<4H', *aggregate)
            r.write(obj+0x1662a, '<3B', *allowed)
        stats['paths'][path] = stats['paths'].get(path, 0)+1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
    r.uc.hook_add(UC_HOOK_CODE, bridge, begin=0x5e4ee4, end=0x5e4ee4)
    return stats
