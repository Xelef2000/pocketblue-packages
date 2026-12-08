"""Private ABI bridge: read tuning in memory; independent scoring arithmetic."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_likelihood import quadratic_score


def calculate(runtime, obj, blob, features, masks):
    cfg = runtime.read(obj+0x16608, '<Q')[0]
    mode = runtime.read(obj+0x16580, '<B')[0]
    count = runtime.read(blob+0x38, '<H')[0]
    bias = runtime.read(obj+0x19634, '<f')[0]
    values, ignored = runtime.read(features, '<10f'), runtime.read(masks, '<10B')
    scores = []
    for index in range(4):
        base = cfg+index*0x1d0
        rows = [runtime.read(base+0x134+i*0x2c, '<'+str(10-i)+'f') for i in range(10)]
        scores.append(quadratic_score(
            values, ignored, runtime.read(base+0x2cc, '<10f'), rows,
            runtime.read(base+0x2c4, '<f')[0],
            runtime.read(base+0x2f4+(4 if mode == 1 else 0), '<f')[0], bias,
            count, runtime.read(cfg+0x870+4*index, '<I')[0]))
    return scores


def install_reference_touch_likelihood(runtime):
    stats = {'calls': 0}

    def replace(uc, address, size, unused):
        args = [uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1,
                                             arm.UC_ARM64_REG_X2, arm.UC_ARM64_REG_X3)]
        scores = calculate(runtime, *args)
        runtime.write(args[1]+0xa0, '<4f', *scores)
        stats['calls'] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5dc604, end=0x5dc604)
    return stats
