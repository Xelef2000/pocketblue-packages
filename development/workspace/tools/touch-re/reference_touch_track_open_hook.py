"""Track-array opening/closing bookkeeping; initializer and closure callbacks retained."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_track_open import select_slot, next_id


def install_reference_touch_track_open(r):
    stats = dict(calls=0, reasons={}, slots={}, opened=0, close_calls=0, closed=0)
    def bridge(uc, address, size, unused):
        def get(n):
            return uc.reg_read(getattr(arm, 'UC_ARM64_REG_X'+str(n)))
        def put(n, value):
            uc.reg_write(getattr(arm, 'UC_ARM64_REG_X'+str(n)), value)
        def jump(pc):
            uc.reg_write(arm.UC_ARM64_REG_PC, pc)
        def increment(ptr, delta):
            r.write(ptr, '<B', (r.read(ptr, '<B')[0]+delta)&255)
        if address == 0x5c5edc:
            obj, report = get(0), get(1)
            r.write(report+0x2c, '<B', 1)
            count = r.read(obj+0x10, '<B')[0]
            enabled = r.read(report+0x29, '<B')[0]
            margin = r.read(obj+0x26f0, '<f')[0]
            bounds = (0., 0.)
            if count < 20 and not enabled and margin > 0:
                bounds = r.read(r.read(obj+0x26e8, '<Q')[0]+0x18, '<2f')
            slot, reason = select_slot(count, enabled, r.read(report, '<2f'), margin, bounds,
                r.read(obj+0x2708, '<2B'), [r.read(obj+0xf4+i*0x1f0, '<I')[0] for i in range(20)])
            stats['calls'] += 1
            stats['reasons'][reason] = stats['reasons'].get(reason, 0)+1
            if slot is None:
                jump(0x5c610c)
            else:
                stats['slots'][slot] = stats['slots'].get(slot, 0)+1
                put(19, obj)
                put(8, obj+0x2708)
                put(9, slot)
                jump(0x5c609c)
        elif address == 0x5c60bc:
            obj, track = get(19), get(20)
            increment(obj+0x11, 1)
            r.write(obj+0x1a, '<H', next_id(r.read(obj+0x1a, '<H')[0]))
            increment(obj+0x10, 1)
            node = r.read(obj, '<Q')[0]
            if not node:
                r.write(obj, '<Q', track)
            else:
                seen = set()
                while True:
                    if node in seen or len(seen) >= 20:
                        raise ValueError('Invalid track list: cyclic or longer than capacity')
                    seen.add(node)
                    following = r.read(node+0x190, '<Q')[0]
                    if not following:
                        r.write(node+0x190, '<Q', track)
                        break
                    node = following
            stats['opened'] += 1
            jump(0x5c610c)
        else:
            obj = get(19)
            stats['close_calls'] += 1
            if get(0)&255 == 1:
                increment(obj+0x10, -1)
                stats['closed'] += 1
            jump(0x5c62c0)
    for address in (0x5c5edc, 0x5c60bc, 0x5c62a8):
        r.uc.hook_add(UC_HOOK_CODE, bridge, begin=address, end=address)
    return stats
