"""Independent tap gates/history; native palm-map and status callbacks retained."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_detection_tap import evaluate
from touch_classifier_tree import inside_virtual_area


def install_reference_touch_detection_tap(r):
    stats = dict(calls=0, reasons={}, modes={}, zero_age_native=0, applied=0)
    def bridge(uc, address, size, unused):
        if address == 0x5e60a8:
            def get(i):
                return uc.reg_read(getattr(arm, 'UC_ARM64_REG_X'+str(i)))
            track = get(19)
            index = r.read(track+0x259, '<B')[0]
            r.write(track+0x78+index*0x30, '<I', 0)
            r.write(get(21), '<B', get(22)^1)
            r.write(track+0x41, '<B', min(get(24), r.read(get(23)+19, '<B')[0]))
            stats['applied'] += 1
            uc.reg_write(arm.UC_ARM64_REG_PC, 0x5e5ce0)
            return
        obj, track = (uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1))
        if not r.read(track+0x2c, '<H')[0]:
            stats['zero_age_native'] += 1
            return
        cfg = r.read(obj+0x16608, '<Q')[0]
        mode = int(not (r.read(cfg+0x8d8, '<B')[0] and r.read(obj+0x16520, '<B')[0] <= 1
                       and r.read(track+0x42, '<B')[0] and r.read(obj+0xf3de, '<B')[0] == 0))
        selected = cfg+(0xe44 if mode else 0xe30)
        region = r.read(obj+0xc588, '<Q')[0]
        inside = inside_virtual_area(r.read(track, '<2f'), r.read(region, '<5B') if region else None)
        accepted, count, reason = evaluate(bytes(uc.mem_read(track, 0x25c)), bytes(uc.mem_read(selected, 20)),
            mode=mode, posture=dict(base=r.read(cfg+0xe60, '<B')[0], value=r.read(obj+0x16580, '<B')[0]),
            frame_flag=r.read(r.read(obj+0x16538, '<Q')[0]+8, '<B')[0],
            strength=r.read(obj+0xc590+r.read(track+0x36, '<B')[0]*4, '<f')[0], inside=inside)
        r.write(obj+0x19638, '<B', 0)
        stats['calls'] += 1
        stats['reasons'][reason] = stats['reasons'].get(reason, 0)+1
        stats['modes'][mode] = stats['modes'].get(mode, 0)+1
        for reg, value in ((19, track), (20, obj), (21, obj+0x19638), (22, mode), (23, selected), (24, count)):
            uc.reg_write(getattr(arm, 'UC_ARM64_REG_X'+str(reg)), value)
        uc.reg_write(arm.UC_ARM64_REG_PC, 0x5e6084 if accepted else 0x5e5ce0)
    r.uc.hook_add(UC_HOOK_CODE, bridge, begin=0x5e5b9c, end=0x5e5b9c)
    r.uc.hook_add(UC_HOOK_CODE, bridge, begin=0x5e60a8, end=0x5e60a8)
    return stats
