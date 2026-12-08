"""Whole ring square-root, sliding-window and centroid-selection flow."""

import math
from unicorn import UC_HOOK_CODE, arm64_const as arm


def run_ring_centroids_flow(
    r,
    obj,
    primary,
    raw,
    alternate,
    cleaned,
    out,
    tip_delta,
    peak_delta,
    peaks,
    shifts,
    tip_centers,
    ring_centers,
    near,
    border,
):
    for axis in range(2):
        for dest, source in ((primary, raw), (alternate, cleaned)):
            powers = r.read(source + axis * 0x24, "<9I")
            r.write(dest + axis * 0x48, "<9d", *(math.sqrt(float(v)) for v in powers))
    for axis in range(2):
        signals = r.read(primary + axis * 0x48, "<9d")
        total = (signals[0] + signals[1]) + signals[2]
        maximum, shift = total, -3
        for index in range(1, 7):
            total = (signals[index + 2] + total) - signals[index - 1]
            if total > maximum:
                maximum, shift = total, index - 3
        ring = r.read(ring_centers + axis, "<b")[0]
        tip = r.read(tip_centers + axis, "<b")[0]
        peak = (shift + ring) & 255
        r.write(shifts + axis, "<b", shift)
        r.write(peaks + axis, "<B", peak)
        r.write(tip_delta + axis, "<B", (tip - ring) & 255)
        r.write(peak_delta + axis, "<B", (tip - peak) & 255)
        signed_peak = peak - 256 if peak >= 128 else peak
        low, high = r.read(obj + 0xD4 + axis * 2, "<2B")
        outside = signed_peak < low + 2 or signed_peak > high - 2
        if outside:
            if not (near | border) & 1:
                continue
            r.write(obj + 0xD30, "<B", 1)
            offset = 0xAA0
        else:
            offset = 0xA10
        value = -1.0
        if abs(shift) < 3:
            samples = r.read(obj + offset + axis * 0x48, "<9d")
            powers = [v * v for v in samples]
            baseline = min(powers[shift + 2], powers[shift + 6])
            numerator = denominator = 0.0
            for index in range(-2, 3):
                power = powers[shift + index + 4] - baseline
                numerator += power * index
                denominator += power
            if denominator != 0:
                value = numerator / denominator + peak
        r.write(out + axis * 8, "<d", value)


def install_reference_pen_ring_centroids_flow(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        args = [uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(8)]
        sp = uc.reg_read(arm.UC_ARM64_REG_SP)
        args.extend(r.read(sp, "<4Q"))
        args.extend(r.read(sp + off, "<B")[0] for off in (32, 40))
        run_ring_centroids_flow(r, *args)
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x66D0CC, end=0x66D0CC)
    return stats
