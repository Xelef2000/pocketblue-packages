"""Group assignment routing; getters and match/open/close actions stay native."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_assignment_apply import first_assignment


def install_reference_touch_group_assignment(r):
    stats = dict(rows=0, unassigned=0, open=0, close=0, match=0)
    def route(uc, address, size, unused):
        def get(n):
            return uc.reg_read(getattr(arm, 'UC_ARM64_REG_X'+str(n)))
        def put(n, value):
            uc.reg_write(getattr(arm, 'UC_ARM64_REG_X'+str(n)), value)
        row, solver, obj, fp = get(20), get(21), get(27), get(29)
        stride = r.read(solver+2, '<B')[0]
        marks = r.read(solver+8, '<Q')[0]
        col = first_assignment(uc.mem_read(marks+row*stride, get(28)))
        stats['rows'] += 1
        if col is None:
            kind, target = 'unassigned', 0x5c00a8
        else:
            put(26, col)
            if row >= get(25):
                kind, target = 'open', 0x5c0080
            else:
                indices = r.read(fp-16, '<Q')[0]
                index = r.read(indices+row, '<B')[0]
                tracks = r.read(obj+0x38, '<Q')[0]
                put(25, tracks)
                put(23, index)
                put(24, tracks+index*0x1f0+0x20)
                count = r.read(fp-20, '<I')[0]
                kind, target = ('match', 0x5c0160) if col < count else ('close', 0x5c01a8)
        stats[kind] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, target)
    r.uc.hook_add(UC_HOOK_CODE, route, begin=0x5c00b4, end=0x5c00b4)
    return stats
