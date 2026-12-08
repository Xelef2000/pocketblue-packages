"""Private adapter for pressure exit, including exact report-list mutations."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_pressure_interpolation import PressureReport, PressureInterpolation
from pen_pressure_exit import exit_pressure


def apply(r, obj, output_slot, boundaries):
    stage = PressureInterpolation(*r.read(obj+0x98, '<HHh'), *r.read(obj+0xa4, '<2B'))
    # The native early return does not dereference report storage or boundaries.
    if not stage.recovery:
        return output_slot
    ptr = r.read(obj+0x10, '<Q')[0]
    history, pointers, seen = [], {}, set()
    while ptr:
        if ptr in seen or len(seen) >= 4096:
            raise ValueError('Unsupported pressure exit list')
        seen.add(ptr)
        item = PressureReport(r.read(ptr+0x88, '<H')[0],r.read(ptr+0xad, '<B')[0],
            r.read(ptr+0xa8, '<I')[0],r.read(ptr, '<2i'),r.read(ptr+0x98, '<I')[0])
        history.append(item);pointers[id(item)] = ptr
        ptr = r.read(ptr+0x18, '<Q')[0]
    pending, actions, count = exit_pressure(stage, history,
        missing_count=r.read(obj+0xa6, '<B')[0], bounds=r.read(boundaries, '<4i'))
    for item in history:
        ptr = pointers[id(item)]
        r.write(ptr+0x88, '<H', item.pressure)
        r.write(ptr+0xad, '<B', item.flags)
    free_head = r.read(obj+8, '<Q')[0]+0xc80
    for action, item in actions:
        ptr = pointers[id(item)]
        if action == 'free':
            r.write(ptr+0x18, '<Q', r.read(free_head, '<Q')[0])
            r.write(free_head, '<Q', ptr)
        else:
            r.write(output_slot, '<Q', ptr)
            output_slot = ptr+0x18
    r.write(obj+0x10, '<Q', pointers[id(pending[0])] if pending else 0)
    r.write(obj+0x98, '<HHh', stage.current, stage.target, stage.step)
    r.write(obj+0xa5, '<2B', stage.recovery, count)
    return output_slot


def install_reference_pressure_exit(r):
    stats = dict(calls=0)
    def replace(uc, address, size, unused):
        args = [uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_X0,arm.UC_ARM64_REG_X1,arm.UC_ARM64_REG_X2)]
        result = apply(r,*args)
        uc.reg_write(arm.UC_ARM64_REG_X0,result)
        stats['calls'] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
    r.uc.hook_add(UC_HOOK_CODE,replace,begin=0x5ebc20,end=0x5ebc20)
    return stats
