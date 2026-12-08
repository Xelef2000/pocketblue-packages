"""Private oracle adapter for retained pressure and linked-report interpolation."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_pressure_interpolation import PressureInterpolation, PressureReport


def apply(r, obj, report, *, leaf=False, force=False):
    stage = PressureInterpolation(*r.read(obj+0x98, '<HHh'), *r.read(obj+0xa4, '<2B'))
    cfg = r.read(obj, '<Q')[0]
    threshold = r.read(cfg+0x6c, '<H')[0]
    objects = {}
    def read(ptr):
        if ptr not in objects:
            objects[ptr] = PressureReport(r.read(ptr+0x88, '<H')[0],
                r.read(ptr+0xad, '<B')[0], r.read(ptr+0xa8, '<I')[0])
        return objects[ptr]
    current = read(report)
    if leaf:
        stage.sample(current, threshold=threshold, force=force)
    else:
        ptr = r.read(obj+0x10, '<Q')[0]
        history, visited = [], set()
        while ptr:
            if ptr in visited or len(visited) >= 4096:
                raise ValueError('Unsupported pressure report list')
            visited.add(ptr)
            history.append(read(ptr))
            ptr = r.read(ptr+0x18, '<Q')[0]
        stage.update(current, history, prior_category=r.read(obj+0xa0, '<I')[0],
            missing_count=r.read(obj+0xa6, '<B')[0], threshold=threshold)
    r.write(obj+0x98, '<HHh', stage.current, stage.target, stage.step)
    r.write(obj+0xa4, '<2B', stage.awaiting, stage.recovery)
    for ptr, item in objects.items():
        r.write(ptr+0x88, '<H', item.pressure)
        r.write(ptr+0xad, '<B', item.flags)


def install_reference_pressure_interpolation(r):
    stats = dict(calls=0)
    def replace(uc, address, size, unused):
        apply(r, uc.reg_read(arm.UC_ARM64_REG_X0), uc.reg_read(arm.UC_ARM64_REG_X1))
        stats['calls'] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5ec268, end=0x5ec268)
    return stats
