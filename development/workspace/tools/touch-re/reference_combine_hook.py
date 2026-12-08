"""Private bounded coarse/fine bridge, including independent border classification."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_position_combine import combine_position
from reference_border_hook import classify_border


def install_reference_combine(runtime):
    stats = {'calls': 0, 'models': {}, 'border_calls': 0, 'stitched_lookup': 0}

    def replace(uc, address, size, unused):
        obj, x, y, rows, aux, model, method = (
            uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1,
                arm.UC_ARM64_REG_X2, arm.UC_ARM64_REG_X3, arm.UC_ARM64_REG_X4,
                arm.UC_ARM64_REG_X5, arm.UC_ARM64_REG_X6))
        model &= 0xffffffff
        method &= 0xffffffff
        if method > 9:
            raise ValueError('Unverified position-method row')
        row = rows + method*16
        spans = [(x, x+8), (y, y+8), (row, row+16)]
        if any(max(a, c) < min(b, d) for i, (a, b) in enumerate(spans) for c, d in spans[i+1:]):
            raise ValueError('Unsupported aliased combination outputs')
        flags = runtime.read(obj + 0xb6e, '<3B')
        near = [(False, None), (False, None)]
        if model == 4:
            for axis in (int(bool(flags[2])), int(not flags[2])):
                antenna = (runtime.read(aux + 0xe54 + axis, '<B')[0] +
                           runtime.read(aux + 0xe60 + axis, '<B')[0] - 4) & 255
                near[axis] = classify_border(runtime, obj, axis, antenna, 1, stats)
                stats['border_calls'] += 1
        output, updated = combine_position(model,
            (runtime.read(x, '<d')[0], runtime.read(y, '<d')[0]),
            runtime.read(row, '<2d'), runtime.read(aux + 0xdf0, '<2d'),
            runtime.read(aux + 0xe10, '<2d'), runtime.read(aux + 0xe6c, '<I')[0],
            flags[:2], flags[2], near)
        runtime.write(row, '<2d', *updated)
        runtime.write(x, '<d', output[0])
        runtime.write(y, '<d', output[1])
        stats['calls'] += 1
        key = str(model)
        stats['models'][key] = stats['models'].get(key, 0) + 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=0x66fa8c, end=0x66fa8c)
    return stats
