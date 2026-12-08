"""Whole three/five-antenna ring centroid with edge-specific windows."""

from unicorn import UC_HOOK_CODE, arm64_const as arm


def run_ring_centroid(r, obj, axis, peak):
    axis &= 0xFFFFFFFF
    if axis not in (0, 1):
        raise ValueError("ring centroid axis outside bounded object")
    delta = r.read(obj + 0x26C + axis, "<b")[0]
    antenna = (delta + peak) & 255
    low, high = r.read(obj + 0xD4 + axis * 2, "<2B")
    result = -1.0
    if antenna == high:
        start, center = (delta + 2) & 255, (antenna - 1) & 255
    elif antenna == low:
        start, center = (delta + 4) & 255, (antenna + 1) & 255
    elif antenna == high - 1 or antenna == low + 1:
        start, center = (delta + 3) & 255, antenna
    else:
        if (delta + 2) & 255 < 5:
            signals = r.read(obj + 0xA10 + axis * 0x48, "<9d")
            powers = [v * v for v in signals]
            first, last = delta + 2, delta + 6
            baseline = powers[last] if powers[last] <= powers[first] else powers[first]
            numerator = denominator = 0.0
            for offset in range(-2, 3):
                value = powers[delta + offset + 4] - baseline
                numerator += value * offset
                denominator += value
            if denominator != 0:
                result = numerator / denominator + antenna
        r.write(obj + 0x9E0 + axis * 8, "<d", result)
        return
    if start <= 6:
        left, middle, right = map(
            float, r.read(obj + 0x120 + axis * 0x24 + start * 4, "<3I")
        )
        baseline = min(left, right, middle)
        left, middle, right = left - baseline, middle - baseline, right - baseline
        denominator = (right + left) + middle
        if denominator != 0:
            center = center - 256 if center >= 128 else center
            result = (
                (right * (center + 1) + left * (center - 1)) + middle * center
            ) / denominator
    r.write(obj + 0x9E0 + axis * 8, "<d", result)


def install_reference_pen_ring_centroid(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        run_ring_centroid(
            r, *(uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(3))
        )
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x674244, end=0x674244)
    return stats
