"""Private ABI bridge for threshold-based thumb score overrides."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_thumb import thumb_scores


def calculate(r, obj, blob, tuning):
    cfg = r.read(obj+0x16608, '<Q')[0]
    bounds = r.read(tuning, '<5f')
    return thumb_scores(
        (r.read(blob+0x9e, '<H')[0], r.read(blob+0x90, '<f')[0], r.read(blob+0x8c, '<f')[0]),
        (r.read(tuning+20, '<2B'), bounds[:2], bounds[2:4]),
        r.read(obj+0xc590+4*r.read(blob+0x4c, '<B')[0], '<f')[0], bounds[4],
        r.read(blob+0x4e, '<B')[0], r.read(blob+0x48, '<B')[0],
        r.read(cfg+0xc86, '<B')[0], r.read(cfg+0xc60, '<4i'))


def install_reference_touch_thumb(runtime):
    stats = {'calls': 0, 'matched': 0}

    def replace(uc, address, size, unused):
        args = [uc.reg_read(reg) for reg in
                (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1, arm.UC_ARM64_REG_X2)]
        scores = calculate(runtime, *args)
        stats['calls'] += 1
        if scores is not None:
            runtime.write(args[1]+0xa0, '<4f', *scores)
            stats['matched'] += 1
        uc.reg_write(arm.UC_ARM64_REG_X0, int(scores is not None))
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5e4924, end=0x5e4924)
    return stats
