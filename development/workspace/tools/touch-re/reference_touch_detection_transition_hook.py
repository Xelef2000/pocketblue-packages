"""Whole direct/history class-transition replacements."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_classifier_tree import inside_virtual_area
from touch_detection_transition import direct, history


def install_reference_touch_detection_transition(r):
    stats = dict(direct=0, history=0, accepted_direct=0, accepted_history=0)
    def bridge(uc, address, size, unused):
        obj, track, blob, target = (uc.reg_read(getattr(arm, 'UC_ARM64_REG_X'+str(i))) for i in range(4))
        target &= 0xffffffff
        index = r.read(track+0x259, '<B')[0]
        current = r.read(track+0x78+index*0x30, '<I')[0]
        kind = 'direct' if address == 0x5e64bc else 'history'
        if kind == 'history' and current == target:
            result = True
        else:
            cfg = r.read(obj+0x16608, '<Q')[0]
            selected = cfg+current*0xc0+target*0x30
            region = r.read(obj+0xc588, '<Q')[0]
            inside = inside_virtual_area(r.read(track, '<2f'), r.read(region, '<5B') if region else None)
            kwargs = dict(posture=r.read(obj+0x16580, '<B')[0], flagged=r.read(blob+0x48, '<B')[0],
                          local_offset=r.read(selected+0x926, '<b')[0],
                          posture_offset=r.read(cfg+0x8f2, '<b')[0], inside=inside)
            minimum = r.read(selected+0x924, '<h')[0]
            if kind == 'direct':
                result = direct(target, current, r.read(track+8, '<4f'), r.read(selected+0x914, '<4i'),
                                minimum, permitted=r.read(selected+0x929, '<B')[0], **kwargs)
            else:
                count = min(r.read(track+0x2c, '<H')[0], 10)
                values = [r.read(track+0x68+((index+10-i)%10)*0x30, '<4f') for i in range(count)]
                result = history(target, current, values, r.read(selected+0x900, '<4i'), minimum,
                                 count=count, depth=r.read(selected+0x927, '<B')[0],
                                 extra_depth=r.read(selected+0x92a, '<B')[0], **kwargs)
        stats[kind] += 1
        stats['accepted_'+kind] += int(result)
        uc.reg_write(arm.UC_ARM64_REG_X0, int(result))
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
    for address in (0x5e64bc, 0x5e674c):
        r.uc.hook_add(UC_HOOK_CODE, bridge, begin=address, end=address)
    return stats
