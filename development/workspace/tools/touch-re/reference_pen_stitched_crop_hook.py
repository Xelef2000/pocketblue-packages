"""Zero antenna powers outside the selected stitched region."""

from unicorn import UC_HOOK_CODE, arm64_const as arm


def run_stitched_crop(r, obj, source, peaks, transmitter):
    get = lambda p, fmt: r.read(p, fmt)[0]
    if not get(source + 0x2BC, "<B"):
        return
    axis = get(obj + 0x254, "<I")
    if axis not in (0, 1) or transmitter not in (0, 1):
        raise ValueError("invalid stitched axis or transmitter")
    table = get(obj + 0x248, "<Q")
    low, high = r.read(table + axis * 2 + 4, "<2B")
    if axis == 1 and high < get(peaks + 1, "<B") and get(obj + 0x240, "<I") > 1:
        antenna = get(peaks + 1, "<B")
        count = get(get(0xC2E258, "<Q") + 2, "<H")
        if antenna >= count:
            return
        pointer = get(get(0xC2E970, "<Q") + 8, "<Q")
        region = get(pointer + antenna, "<B")
        if region == 255:
            return
        if region >= get(obj + 0x240, "<I"):
            raise ValueError("stitched lookup outside region table")
        low, high = r.read(table + region * 8 + 6, "<2B")
    selector = get(source + 0x2B1 + transmitter * 2 + axis, "<B")
    if selector >= 16:
        raise ValueError("stitched DFT selector outside bounded bank")
    window = get(source + 0x290, "<Q") + selector * 0x30 + (0x300 if axis == 0 else 0)
    start, end = r.read(window + 0x2C, "<2b")
    roi_low, roi_high = r.read(get(source + 0x298, "<Q") + axis * 2, "<2B")
    if roi_low > start or end > roi_high:
        return
    begin, count = 0, 0
    if start <= high <= end:
        begin = ((high - start + 1 + 128) & 255) - 128
        if begin < 9:
            count = ((start - high + 7) & 255) + 1
    elif low <= end <= high:
        count = max(0, low - end + 8)
    if begin < 0 or count > 9 or begin + count > 9:
        raise ValueError("stitched crop outside nine-power window")
    if count:
        destination = obj + axis * 0x24 + (0x1F8 if transmitter == 0 else 0x1B0)
        r.uc.mem_write(destination + begin * 4, bytes(count * 4))


def install_reference_pen_stitched_crop(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        run_stitched_crop(
            r,
            *(
                uc.reg_read(reg)
                for reg in (
                    arm.UC_ARM64_REG_X0,
                    arm.UC_ARM64_REG_X1,
                    arm.UC_ARM64_REG_X2,
                    arm.UC_ARM64_REG_X3,
                )
            ),
        )
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x66C860, end=0x66C860)
    return stats
