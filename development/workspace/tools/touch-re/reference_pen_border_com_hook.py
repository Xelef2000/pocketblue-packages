"""Whole physical-border centroid and signal-strength gate."""

import math
import struct
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_pressure import f32


def run_border_com(r, obj, source, peak, other, axis):
    get = lambda p, fmt: r.read(p, fmt)[0]
    axis &= 0xFFFFFFFF
    if axis not in (0, 1):
        raise ValueError("border centroid axis outside object")
    peak = ((peak + 128) & 255) - 128
    other = ((other + 128) & 255) - 128
    if peak < 0:
        return -1.0
    stitched = bool(get(source + 0x2BC, "<B")) and get(obj + 0x254, "<I") == axis
    seams = r.read(obj + 0xB74, "<2B")
    seam = stitched and peak in seams
    low, high = r.read(obj + 0xD4 + axis * 2, "<2B")
    bounds = r.read(get(obj + 0x248, "<Q") + 4 + axis * 2, "<2B")
    high_edge = peak == high or (stitched and peak == seams[0])
    if high_edge:
        neighbor_offset, slot = 0x174, 3 if peak == bounds[1] else 9
    elif peak == low or (stitched and peak == seams[1]):
        neighbor_offset, slot = 0x17C, 0 if peak == bounds[0] else 6
    else:
        return -1.0
    mapping = get(obj + 0x838 + axis * 8, "<Q") + slot
    if get(mapping + 2, "<B") < other:
        mapping += 1
    index = get(mapping, "<B")
    vendor = get(obj + 8, "<I")
    if index >= 6 or vendor >= 4:
        raise ValueError("border centroid coefficient outside verified table")
    generic = bool(get(source + 0x2B9, "<B"))
    coefficient = get(
        obj + (0x908 if generic else 0x848 + vendor * 48) + index * 8, "<Q"
    )
    slope, intercept = r.read(coefficient, "<2f")
    center = math.sqrt(float(get(obj + axis * 0x24 + 0x178, "<I")))
    neighbor = math.sqrt(float(get(obj + axis * 0x24 + neighbor_offset, "<I")))
    inverse = 1.0 / neighbor if neighbor else float("inf")
    delta = math.sqrt(center * inverse) * slope + intercept
    limit = get(0x25EC58, "<d")
    clipped = False
    if math.isnan(delta):
        delta = float("nan")
    elif not abs(delta) <= limit:
        if high_edge:
            clipped = not delta <= 0
            delta = limit if clipped else get(0x280F70, "<d")
        else:
            delta = get(0x5DF30 + (8 if delta > 0 else 0), "<d")
            clipped = not delta >= 0
    result = peak - delta if high_edge else peak + delta
    if generic or seam:
        if clipped and seam:
            r.write(obj + 0xD31, "<B", 1)
    else:
        opposite = obj + (axis ^ 1) * 0x24
        total = neighbor + center
        for offset in (0x178, 0x174, 0x17C):
            total += math.sqrt(float(get(opposite + offset, "<I")))
        total = min(0xFFFFFFFF, max(0, int(total)))
        if get(source + 0x2B0, "<B") not in (1, 2):
            total = (total << 2) & 0xFFFFFFFF
        threshold = f32(
            get(get(obj + 0x10, "<Q") + 0xC + axis * 4, "<f") * get(obj + 0x100, "<f")
        )
        if f32(total) < threshold:
            r.write(obj + 0xD2E, "<B", 1)
            return -1.0
    return result


def install_reference_pen_border_com(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        value = run_border_com(
            r, *(uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(5))
        )
        uc.reg_write(
            arm.UC_ARM64_REG_D0, struct.unpack("<Q", struct.pack("<d", value))[0]
        )
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x670DD0, end=0x670DD0)
    return stats
