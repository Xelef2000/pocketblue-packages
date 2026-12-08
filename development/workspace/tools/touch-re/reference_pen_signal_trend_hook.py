"""Pre-solver signal trend checks with bounded antenna topology."""

import math
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_acos import f32


def run_signal_trend(r, obj, axis, powers, peak, stitched, puc):
    get = lambda p, fmt: r.read(p, fmt)[0]
    if axis not in (0, 1):
        raise ValueError("invalid signal-trend axis")
    peak &= 255
    table = get(obj + 0x248, "<Q")
    low, high = r.read(table + axis * 2 + 4, "<2B")
    valid_region = True
    if (
        axis == 1
        and get(obj + 0x254, "<I") == 1
        and high < peak
        and get(obj + 0x240, "<I") > 1
    ):
        count = get(get(0xC2E258, "<Q") + 2, "<H")
        region = (
            255
            if peak >= count
            else get(get(get(0xC2E970, "<Q") + 8, "<Q") + peak, "<B")
        )
        valid_region = region != 255
        if valid_region:
            if region >= get(obj + 0x240, "<I"):
                raise ValueError("signal-trend region outside table")
            low, high = r.read(table + region * 8 + 6, "<2B")
    if (
        valid_region
        and not stitched & 1
        and (low <= peak <= low + 2 or high - 2 <= peak <= high)
    ):
        return 2
    offset = (
        0x18
        if get(obj + axis * 0x24 + 0x174, "<I") < get(obj + axis * 0x24 + 0x17C, "<I")
        else 8
    )
    threshold = get(get(obj + 0x110, "<Q") + 0x97C, "<I")
    first, second = [
        int(f32(math.sqrt(f32(get(powers + i, "<I"))))) for i in (offset, 0x18)
    ]
    result = 2
    if first > threshold or second > threshold:
        r.write(obj + 0xA4, "<I", (get(obj + 0xA4, "<I") + 1) & 0xFFFFFFFF)
        r.write(obj + 0xE8, "<2I", 6, 6)
        result = 0
    if (
        get(obj + axis * 4 + 0xE8, "<I") == 4
        or puc & 1
        or (
            get(powers + 8, "<I") <= get(powers + 12, "<I")
            and get(powers + 0x18, "<I") <= get(powers + 0x14, "<I")
        )
    ):
        return result
    r.write(obj + 0xE8, "<2I", 5, 5)
    return 0


def install_reference_pen_signal_trend(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        result = run_signal_trend(
            r, *(uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(6))
        )
        uc.reg_write(arm.UC_ARM64_REG_X0, result)
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x66E910, end=0x66E910)
    return stats
