"""Private pinned adapter for complete triangle selection/history/correction."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_triangle_state import TriangleState


def apply(runtime, obj, report, stats, *, selection_only=False):
    state = TriangleState(runtime.read(obj+0xe8, '<2I'),
        tuple(runtime.read(obj+0x48+i*8, '<2i') for i in range(10)),
        runtime.read(obj+0xf4, '<2i'), runtime.read(obj+0xf0, '<B')[0])
    cfg = runtime.read(obj, '<Q')[0]
    arguments = dict(enabled=runtime.read(cfg+0x8b, '<B')[0],
        methods=runtime.read(report+0x8c, '<2I'),
        candidates=tuple(runtime.read(report+0x34+i*8, '<2i') for i in range(10)),
        statistics=runtime.read(stats+5, '<4I'))
    if selection_only:
        result, counters = state.select(**arguments)
    else:
        result, counters = state.update(runtime.read(report, '<2i'),
            report_state=runtime.read(report+0xa0, '<I')[0],
            previous_xy=runtime.read(obj+0xd0, '<2i'), current_xy=runtime.read(obj+0xc8, '<2i'),
            weight=runtime.read(cfg+0x30, '<f')[0], **arguments)
        runtime.write(report, '<2i', *result)
    runtime.write(obj+0xe8, '<2I', *state.methods)
    for i, point in enumerate(state.candidates):
        runtime.write(obj+0x48+i*8, '<2i', *point)
    runtime.write(obj+0xf4, '<2i', *state.delta)
    runtime.write(obj+0xf0, '<B', state.active)
    runtime.write(stats+5, '<4I', *counters)
    return result


def install_reference_triangle(runtime):
    stats = dict(calls=0)
    def replace(uc, address, size, unused):
        args = [uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1, arm.UC_ARM64_REG_X2)]
        apply(runtime, *args)
        stats['calls'] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
    runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5ec640, end=0x5ec640)
    return stats
