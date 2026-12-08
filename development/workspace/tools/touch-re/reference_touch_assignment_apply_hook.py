"""Detection assignment bridge; native update/open callbacks remain in place."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_assignment_apply import first_assignment, squared_limit, needs_new_track
from reference_touch_velocity_hook import get_float, put_float


def install_reference_touch_assignment_apply(r):
    stats = dict(calls=0, update=0, open=0, replace=0, deactivate=0)
    def bridge(uc, address, size, unused):
        def get(n):
            return uc.reg_read(getattr(arm, 'UC_ARM64_REG_X'+str(n)))
        def put(n, value):
            uc.reg_write(getattr(arm, 'UC_ARM64_REG_X'+str(n)), value)
        def jump(pc):
            uc.reg_write(arm.UC_ARM64_REG_PC, pc)
        obj = get(20)
        def clear(indices, row):
            index = r.read(indices+row, '<B')[0]
            r.write(obj+0xf427+index*0x25c, '<B', 0)
            stats['deactivate'] += 1
        if address == 0x5e5924:
            stats['calls'] += 1
            rows, _, stride = r.read(0xd2e278, '<3B')
            count = r.read(get(1)+0x61, '<B')[0]
            put(19, r.read(get(1)+0x18, '<Q')[0])
            put(22, rows)
            put(23, stride)
            put(24, count)
            put(26, count)
            if not rows or not count:
                if not count:
                    for row in range(rows):
                        clear(get(2), row)
                jump(0x5e5b28)
                return
            cfg = r.read(obj+0x16608, '<Q')[0]
            flags = (r.read(obj+0x16521, '<B')[0], r.read(obj+0xf3df, '<B')[0])
            put_float(uc, arm.UC_ARM64_REG_S8, squared_limit(rows, count, flags,
                r.read(cfg+0x8dc, '<f')[0], r.read(cfg+0x8e0, '<f')[0]))
            jump(0x5e59a8)
        elif address == 0x5e59e8:
            col = first_assignment(r.uc.mem_read(get(19)+get(27), get(26)))
            if col is None:
                clear(get(2), get(28))
                jump(0x5e59d8)
                return
            put(21, col)
            put(25, get(2))
            index = r.read(get(2)+get(28), '<B')[0]
            if index == 255:
                stats['open'] += 1
                jump(0x5e5a84)
                return
            blobs = r.read(get(29)+8, '<Q')[0]
            put(22, blobs)
            put(23, col)
            blob = r.read(blobs+col, '<B')[0]
            replace = needs_new_track(r.read(obj+0xf3e0+index*0x25c, '<2f'),
                r.read(obj+0xca7c+blob*0xb0, '<2f'), get_float(uc, arm.UC_ARM64_REG_S8))
            stats['replace' if replace else 'update'] += 1
            jump(0x5e5ab0 if replace else 0x5e5a4c)
        else:
            clear(get(25), get(28))
            put(2, get(25))
            jump(0x5e5ae4)
    for address in (0x5e5924, 0x5e59e8, 0x5e5acc):
        r.uc.hook_add(UC_HOOK_CODE, bridge, begin=address, end=address)
    return stats
