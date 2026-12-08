"""Seam centroid processing; pow/powf use the replay harness's host-math contract."""

import math
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_acos import f32


def trunc(value):
    return 0 if math.isnan(value) else int(max(-(2**31), min(2**31 - 1, value)))


def divide(a, b):
    return f32(a / b) if b else (math.nan if not a else math.copysign(math.inf, a * b))


def run_seam_com(r, obj, output, source):
    get = lambda p, fmt: r.read(p, fmt)[0]
    if not get(source + 0x2BC, "<B") or get(source + 0x2B9, "<B"):
        return
    axis = get(obj + 0x254, "<I")
    if axis not in (0, 1):
        raise ValueError("invalid seam axis")
    raw = get(source + 0x290, "<Q")
    selectors = r.read(source + 0x2B1, "<2B")
    if max(selectors) >= 16:
        raise ValueError("seam DFT selector outside bounded bank")
    windows = [raw + 0x300 + selectors[0] * 0x30, raw + selectors[1] * 0x30]
    peaks = [get(window + 0x2E, "<b") for window in windows]
    if axis == 0:
        r.write(output + 0x54, "<I", get(output + 0x50, "<I"))
    peak, other = peaks[axis], peaks[1 - axis]
    edge = r.read(obj + 0xB74, "<2B")
    if peak not in edge:
        r.write(obj + 0xB72, "<B", 0)
        return
    window = windows[axis]

    def magnitude(offset):
        real, imag = get(window + offset, "<h"), get(window + offset + 0x12, "<h")
        # Native converts the wrapped sum as signed.
        power = ((real * real + imag * imag + 2**31) & 0xFFFFFFFF) - 2**31
        return f32(math.sqrt(f32(power))) if power >= 0 else math.nan

    center = magnitude(0x10)
    if peak == edge[0]:
        region, first, second = 1, center, magnitude(0x12)
    else:
        region, first, second = 2, magnitude(0xE), center
    cfg = get(obj + 0x118, "<Q")
    table = get(obj + 0x838 + axis * 8, "<Q")
    upper = get(table + region * 3 + 2, "<B") < other
    previous = bool(get(obj + 0xB72, "<B"))
    limit = get(cfg + 8 + int(upper) * 4 + int(previous) * 8, "<f")
    inverse = divide(1.0, f32(second + first))
    maximum = second if first <= second else first
    if not f32(maximum * inverse) < limit and not get(output + 0x82, "<B"):
        r.write(obj + 0xB72, "<B", 0)
        return
    r.write(output + 0x82, "<B", 1)
    first_ratio = f32(first * inverse)
    choose_first = not first_ratio < 0.5
    ratio = first_ratio if choose_first else f32(second * inverse)
    coefficient = get(cfg + (0x20 if choose_first else 0x28), "<f")
    intercept = get(cfg + (0x24 if choose_first else 0x2C), "<f")
    exponent = get(cfg + 0x30, "<f")
    if not math.isfinite(ratio) or not math.isfinite(exponent):
        raise ValueError("non-finite seam pow input outside replay math contract")
    power = f32(math.pow(ratio, exponent))
    value = trunc(f32(intercept + f32(coefficient * f32(f32(ratio * ratio) * power))))
    low, high = r.read(obj + 0xB76, "<2H")
    value = low if value < low else high if high < value else value
    r.write(output + 0x54, "<i", value)
    opposite = 1 - axis
    scale = get(get(obj + 0x108, "<Q") + opposite * 4 + 0x60, "<f")
    if other in r.read(obj + 0xD4 + opposite * 2, "<2B"):
        r.write(output + 0x50, "<i", trunc(f32(scale * f32(other))))
    elif get(obj + 0xE8 + opposite * 4, "<i") != 4:
        mode = get(obj + 0xF0, "<I")
        if mode > 255:
            raise ValueError("unbounded seam centroid mode")
        exponent = f32(
            get(get(obj + 0x10, "<Q") + mode * 8 + opposite * 4 + 0x118, "<f") * 0.5
        )
        powers = r.read(obj + 0x174 + opposite * 0x24, "<3I")
        left, middle, right = [math.pow(v, exponent) for v in powers]
        floor = right if right <= left else left
        if middle <= floor:
            floor = middle
        denominator = (right - floor) + ((left - floor) + (middle - floor))
        center = (
            -1.0
            if denominator == 0
            else (
                (right - floor) * (other + 1)
                + ((left - floor) * (other - 1) + (middle - floor) * other)
            )
            / denominator
        )
        r.write(output + 0x50, "<i", trunc(center * scale))
    r.write(obj + 0xB72, "<B", 1)


def install_reference_pen_seam_com(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        run_seam_com(
            r,
            *(
                uc.reg_read(reg)
                for reg in (
                    arm.UC_ARM64_REG_X0,
                    arm.UC_ARM64_REG_X1,
                    arm.UC_ARM64_REG_X2,
                )
            ),
        )
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x66B260, end=0x66B260)
    return stats
