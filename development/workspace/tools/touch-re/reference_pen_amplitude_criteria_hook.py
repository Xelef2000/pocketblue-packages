from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_amplitude_criteria import amplitude_criteria


def run_amplitude_criteria(r, obj, axis, bins, flags, source, stitched):
    if axis not in (0, 1) or any(not 0 <= index < 9 for index in bins):
        raise ValueError("amplitude inputs outside two axes and nine bins")
    data = bytearray(r.uc.mem_read(obj, 0xD70))
    mode = r.read(obj + 0xF0, "<I")[0]
    vendor = r.read(source + 0x2B7, "<B")[0]
    if mode > 255:
        raise ValueError("unbounded amplitude profile mode")
    index = mode * 6 + vendor * 2
    profile = bytes(r.uc.mem_read(r.read(obj + 0x10, "<Q")[0], 0x106 + index))
    config = bytes(r.uc.mem_read(r.read(obj + 0x110, "<Q")[0], 0x972 + index))
    result = amplitude_criteria(
        data, profile, config, axis, bins, flags, vendor, stitched
    )
    r.uc.mem_write(obj, bytes(data))
    return result


def install_reference_pen_amplitude_criteria(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        args = [uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(8)]
        sp = uc.reg_read(arm.UC_ARM64_REG_SP)
        flags = args[6:8] + [r.read(sp, "<B")[0], r.read(sp + 8, "<B")[0]]
        source = r.read(sp + 16, "<Q")[0]
        stitched = r.read(sp + 24, "<B")[0]
        result = run_amplitude_criteria(
            r,
            args[0],
            args[1] & 0xFFFFFFFF,
            [x & 255 for x in args[2:6]],
            flags,
            source,
            stitched,
        )
        uc.reg_write(arm.UC_ARM64_REG_X0, result)
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x6750D8, end=0x6750D8)
    return stats
