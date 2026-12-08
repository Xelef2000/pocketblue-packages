"""Detector unmatched decisions, preserving native callback and traversal order."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_detection_unmatched import action


def install_reference_touch_detection_unmatched(r):
    stats = dict(calls=0, actions={}, after_analysis=0, exhausted=0)
    def bridge(uc, address, size, unused):
        def get(i):
            return uc.reg_read(getattr(arm, 'UC_ARM64_REG_X'+str(i)))
        def put(i, value):
            uc.reg_write(getattr(arm, 'UC_ARM64_REG_X'+str(i)), value)
        if address == 0x5de25c:
            stats['after_analysis'] += 1
            pc = 0x5de1dc if r.read(get(28), '<I')[0] == 4 else 0x5de1cc
        else:
            stats['calls'] += 1
            index = (get(23)-1)&255
            track = get(19)+0xf3e0+index*0x25c
            status = r.read(track+0x3c, '<I')[0]
            decision = action(status, r.read(track+0x47, '<B')[0], r.read(track+0x41, '<B')[0])
            stats['actions'][decision] = stats['actions'].get(decision, 0)+1
            if decision == 'free':
                if index > 46:
                    stats['exhausted'] += 1
                    pc = 0x5de28c
                else:
                    put(22, (get(22)+1)&0xffffffff)
                    pc = 0x5de1dc
            elif decision == 'keep':
                pc = 0x5de1dc
            else:
                put(20, track)
                put(28, track+0x3c)
                pc = 0x5de250 if decision == 'analyze' else 0x5de1cc
        uc.reg_write(arm.UC_ARM64_REG_PC, pc)
    for address in (0x5de1ec, 0x5de25c):
        r.uc.hook_add(UC_HOOK_CODE, bridge, begin=address, end=address)
    return stats
