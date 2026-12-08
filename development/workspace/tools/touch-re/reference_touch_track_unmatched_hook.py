"""Unmatched candidate routing and array-add wrapper; native traversal/calls retained."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from reference_touch_velocity_hook import get_float, put_float
from touch_track_unmatched import needs_match, candidate_distance


def install_reference_touch_track_unmatched(r):
    stats = dict(visited=0, skipped=0, candidates=0, selected=0, closed=0, add=0, replace=0)
    def bridge(uc,address,size,unused):
        def get(n):
            return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(n)))
        def jump(pc):
            uc.reg_write(arm.UC_ARM64_REG_PC,pc)
        def increment(off,delta):
            ptr=get(19)+off
            r.write(ptr,'<B',(r.read(ptr,'<B')[0]+delta)&255)
        if address == 0x5c618c:
            track = get(21)
            stats['visited'] += 1
            if not needs_match(r.read(track+0x108,'<B')[0],r.read(track+0xd4,'<I')[0]):
                stats['skipped'] += 1
                jump(0x5c6184)
            else:
                enabled=r.read(r.read(get(19)+8,'<Q')[0]+0x2d,'<B')[0]
                jump(0x5c61b8 if enabled else 0x5c6238)
        elif address == 0x5c6200:
            report=get(0)
            stats['candidates'] += 1
            value=candidate_distance(r.read(report,'<2f'),r.read(get(21)+0x20,'<2f'),
                *r.read(report+0x2c,'<2B'),get_float(uc,arm.UC_ARM64_REG_S8))
            if value is not None:
                stats['selected'] += 1
                uc.reg_write(arm.UC_ARM64_REG_X22,report)
                put_float(uc,arm.UC_ARM64_REG_S8,value)
            jump(0x5c61e0)
        elif address == 0x5c6fc4:
            track=get(1)
            add=bool(r.read(track+0x155,'<B')[0] or r.read(get(20)+0x29,'<B')[0])
            stats['add' if add else 'replace'] += 1
            if add:
                r.write(track+0x155,'<B',1)
            jump(0x5c6fd8 if add else 0x5c7004)
        elif address == 0x5c6ff0:
            increment(0x11,1)
            jump(0x5c6ff8)
        else:
            if get(0)&255 == 1:
                increment(0x10,-1)
                stats['closed'] += 1
            jump(0x5c6184 if address == 0x5c6248 else 0x5c702c)
    for address in (0x5c618c,0x5c6200,0x5c6248,0x5c6fc4,0x5c6ff0,0x5c7014):
        r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
