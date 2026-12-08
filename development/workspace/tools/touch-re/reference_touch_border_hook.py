"""Private ABI bridge for independent geometric border flags."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_border import border_flags


def calculate(runtime, obj, blob):
    cfg = runtime.read(obj+0x16618, '<Q')[0]
    height, width = runtime.read(obj+0x16524, '<2H')
    return border_flags(
        runtime.read(blob+0x30, '<4H'), runtime.read(blob+0x24, '<2f'),
        (width, height), runtime.read(cfg+4, '<f')[0],
        runtime.read(obj+0x16580, '<B')[0], runtime.read(obj+0x16640, '<I')[0],
        runtime.read(obj+0x16605, '<B')[0], runtime.read(obj+0x165ea, '<H')[0],
        runtime.read(blob+0x48, '<4B'))


def install_reference_touch_border(runtime):
    stats = {'calls': 0, 'codes': {}, 'seam_corner': 0}

    def replace(uc, address, size, unused):
        obj, blob = (uc.reg_read(reg) for reg in
                     (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1))
        code, flags = calculate(runtime, obj, blob)
        runtime.write(blob+0x44, '<I4B', code, *flags)
        stats['calls'] += 1
        stats['codes'][code] = stats['codes'].get(code, 0)+1
        stats['seam_corner'] += int(flags[3] == 1)
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5dbb4c, end=0x5dbb4c)
    return stats
