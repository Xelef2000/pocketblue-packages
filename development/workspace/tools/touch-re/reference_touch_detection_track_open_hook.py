"""Detection opening decisions/initialization; status callback and logging retained."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_detection_track_open import free_slot, eligible, initialize


def install_reference_touch_detection_track_open(r):
    stats = dict(calls=0, full=0, rejected=0, opened=0, slots={})
    def bridge(uc, address, size, unused):
        def get(i):
            return uc.reg_read(getattr(arm, 'UC_ARM64_REG_X'+str(i)))
        def jump(pc):
            uc.reg_write(arm.UC_ARM64_REG_PC, pc)
        obj, blob = get(20), get(19)
        if address == 0x5e7248:
            stats['calls'] += 1
            slot = free_slot([r.read(obj+0xf41c+i*0x25c, '<I')[0] for i in range(48)])
            if slot is None:
                stats['full'] += 1
                jump(0x5e7268)
            else:
                uc.reg_write(arm.UC_ARM64_REG_X24, slot*0x25c)
                stats['slots'][slot] = stats['slots'].get(slot, 0)+1
                jump(0x5e74f0)
        elif address == 0x5e74f0:
            cfg = r.read(obj+0x16608, '<Q')[0]
            index = r.read(blob+0x4c, '<B')[0]
            valid = eligible(r.read(obj+0xc590+index*4, '<f')[0], r.read(cfg+12, '<f')[0],
                             r.read(blob+0x40, '<B')[0])
            stats['rejected'] += int(not valid)
            jump(0x5e751c if valid else 0x5e7858)
        else:
            track = get(21)
            result = initialize(bytes(uc.mem_read(track, 0x25c)), bytes(uc.mem_read(blob, 0xb0)),
                                r.read(obj+0xf3de, '<B')[0],
                                r.read(r.read(obj+0x16538, '<Q')[0]+8, '<B')[0])
            uc.mem_write(track, result)
            stats['opened'] += 1
            jump(0x5e7858)
    for address in (0x5e7248, 0x5e74f0, 0x5e7544):
        r.uc.hook_add(UC_HOOK_CODE, bridge, begin=address, end=address)
    return stats
