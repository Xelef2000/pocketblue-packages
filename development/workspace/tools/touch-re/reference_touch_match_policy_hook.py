"""Match-policy bridge; native add, closure and opening callbacks are retained."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from reference_touch_velocity_hook import get_float
from touch_match_policy import match_policy


def read_policy(r, obj, track, report, frame, source, squared_distance):
    def read(ptr, off, fmt):
        return r.read(ptr+off, '<'+fmt)[0]
    config = read(obj, 0x26f8, 'Q') if source == 1 else 0
    full, half = r.read(obj+0x18, '<2B')
    extra = 0.
    mode = read(frame, 0, 'B')
    if (source == 1 or mode == 0) and (full == 1 or half == 1):
        extra = read(read(obj, 0x2700, 'Q'), 0, 'f')
    return dict(source=source, squared_distance=squared_distance,
        base_limit=read(config, 0x14, 'f') if config else 0.,
        status_allowance=read(config, 0x18, 'f') if config else 0.,
        radius=read(track, 0xf8, 'f'), status=read(track, 0xd4, 'I'),
        frame_mode=mode, report_age=read(report, 0x2a, 'B'), track_age=read(track, 0x143, 'B'),
        speed=read(track, 0x4c, 'f'), interval=read(frame, 0x24, 'f'),
        full_allowance=full, half_allowance=half, extra_limit=extra,
        secondary_limit=read(obj, 0x26f4, 'f'), streak=read(track, 0xdb, 'B'),
        report_position=r.read(report, '<2f'), reported_position=r.read(track+0x18, '<2f'),
        track_enabled=read(track, 0x155, 'B'), report_enabled=read(report, 0x29, 'B'))


def install_reference_touch_match_policy(r):
    stats = dict(calls=0, sources={}, gates={}, actions={}, closed=0, added=0)
    def bridge(uc, address, size, unused):
        def get(n):
            return uc.reg_read(getattr(arm, 'UC_ARM64_REG_X'+str(n)))
        def jump(pc):
            uc.reg_write(arm.UC_ARM64_REG_PC, pc)
        def increment(ptr, delta):
            r.write(ptr, '<B', (r.read(ptr, '<B')[0]+delta)&255)
        obj, track, report, frame = get(19), get(22), get(20), get(21)
        if address == 0x5c62f8:
            source = get(23)
            action, gate = match_policy(read_policy(r, obj, track, report, frame, source,
                get_float(uc, arm.UC_ARM64_REG_S0)))
            stats['calls'] += 1
            for key, value in (('sources', source), ('gates', gate), ('actions', action)):
                stats[key][value] = stats[key].get(value, 0)+1
            if action == 'account':
                index = r.read(report+0x2b, '<B')[0]
                increment(r.read(obj+8, '<Q')[0]+3*index+2, 1)
                r.write(track+0x105, '<B', r.read(report+0x2b, '<B')[0])
                jump(0x5c64f4)
            elif action == 'add':
                r.write(track+0x155, '<B', 1)
                for reg, value in ((0, track), (1, report), (2, frame)):
                    uc.reg_write(getattr(arm, 'UC_ARM64_REG_X'+str(reg)), value)
                jump(0x5c64b8)
            else:
                jump({'close-open':0x5c63f8, 'close':0x5c64cc,
                      'open':0x5c6470, 'none':0x5c64f4}[action])
        elif address == 0x5c64bc:
            increment(obj+0x11, 1)
            stats['added'] += 1
            jump(0x5c64f4)
        else:
            if get(0)&255 == 1:
                increment(obj+0x10, -1)
                stats['closed'] += 1
            jump(0x5c6470 if address == 0x5c6408 else 0x5c64f4)
    for address in (0x5c62f8, 0x5c6408, 0x5c64dc, 0x5c64bc):
        r.uc.hook_add(UC_HOOK_CODE, bridge, begin=address, end=address)
    return stats
