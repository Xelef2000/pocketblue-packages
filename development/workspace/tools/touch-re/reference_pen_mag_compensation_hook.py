"""Magnitude threshold selection and retained-noise compensation."""

import math
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_pressure import f32
from pen_pressure_curve import signed_conversion
from reference_pen_mag_helpers_hook import run_mag_helper


def unsigned_conversion(value):
    if math.isnan(value) or value <= 0:
        return 0
    if value >= 0xFFFFFFFF:
        return 0xFFFFFFFF
    return int(value)


def threshold(r, obj, source, window, axis):
    get = lambda p, fmt: r.read(p, fmt)[0]
    cfg = get(obj + 8, "<Q")
    topology = get(obj, "<Q")
    count = get(topology + 0x20, "<I")
    gain = 1.0
    if count > 3 or axis not in (0, 1) or window & 255 >= 16:
        raise ValueError("unbounded magnitude threshold topology")
    if count:
        regions = get(topology + 8, "<Q")
        raw = get(source, "<Q") + (window & 255) * 0x30
        x, y = get(raw + 0x32E, "<b"), get(raw + 0x2E, "<b")
        bounds = r.read(regions + 4, "<4B")
        if x in bounds[:2] or y in bounds[2:]:
            gain = get(cfg + 600, "<f")
        selected = get(topology + 0x44, "<I")
        for region in range(1, count):
            if selected in (0, 1) and (x if selected == 0 else y) in r.read(
                regions + region * 8 + 4 + selected * 2, "<2B"
            ):
                gain = get(cfg + 600, "<f")
    value = f32(
        gain * f32(get(cfg + get(source + 0x48, "<B") * 8 + axis * 4 + 0x240, "<I"))
    )
    return unsigned_conversion(value)


def compensation(r, obj, source, out, axis, antenna, which, ring, local):
    get = lambda p, fmt: r.read(p, fmt)[0]
    axis &= 255
    antenna &= 255
    which &= 255
    if axis >= 2 or which >= 2:
        raise ValueError("invalid magnitude compensation axis/bin")
    mode = get(source + 0x41, "<B")
    if mode < 3 and get(obj + 0xE0, "<B") != mode:
        shift = get(0x2A3A01 + mode, "<B")
        first = [0, 0]
        second = [0, 0]
        for a in range(2):
            item = get(source + 0x50, "<Q") + a * 24
            if get(item + 0x14, "<b") < 0 or get(item + 8, "<b") < 0:
                return 8
            r.uc.mem_write(obj + 0xE4 + a * 24, bytes(r.uc.mem_read(item, 24)))
            mode = get(source + 0x41, "<B")
            cfg = get(obj + 0x10, "<Q") + mode * 0x58
            targets = (
                (get(obj + 0xEC + a * 24, "<B") + shift) & 255,
                (get(obj + 0xF8 + a * 24, "<B") + shift) & 255,
            )
            found = [False, False]
            for count_offset, entry_offset in ((0x48, 0x4C), (0x50, 0x54)):
                if all(found):
                    break
                count = get(cfg + count_offset, "<I")
                if count > 255:
                    raise ValueError("nonterminating native data-selection loop")
                for i in range(count):
                    key, value = r.read(cfg + entry_offset + i * 2, "<2B")
                    for j, target in enumerate(targets):
                        if key == target:
                            (first if j == 0 else second)[a] = value
                            found[j] = True
            if not all(found):
                return 9
        r.write(obj + 0xE0, "<B", mode)
        raw = get(source, "<Q")
        for local_set, indices in enumerate((first, second)):
            for a, index in enumerate(indices):
                if index >= 16:
                    raise ValueError("compensation DFT outside recorded window")
                r.uc.mem_write(
                    obj + 0x20 + local_set * 0x60 + a * 0x30,
                    bytes(
                        r.uc.mem_read(
                            raw + index * 0x30 + (0x300 if a == 0 else 0), 0x30
                        )
                    ),
                )
        r.write(obj + 0x5AC, "<B", 1)
    if not get(obj + 0x5AC, "<B"):
        return 10
    sigma = run_mag_helper(r, 0x690AC0, [obj, source, ring, which, axis])
    cfg = get(obj + 8, "<Q")
    base = obj + axis * 0x30 + (0x60 if local & 1 else 0)
    low, high = r.read(base + 0x4C, "<2b")
    if not low <= antenna <= high:
        return 5
    if antenna - low >= 9:
        raise ValueError("compensation antenna outside nine-bin window")

    def power(pointer):
        real, imag = get(pointer, "<h"), get(pointer + 0x12, "<h")
        return (real * real + imag * imag) & 0xFFFFFFFF

    if not local & 1:
        signal = power(base + 0x28 + (antenna - low) * 2)
        multiplier = get(obj + 0x5B1, "<B")
        if multiplier * sigma < signal:
            real, imag = r.read(obj + axis * 24 + 0xE8, "<2h")
            denom = (real * real + imag * imag) & 0xFFFFFFFF
            from pen_analog_zero_features import divide

            ratio = divide(f32(signal), f32(denom))
            r.write(obj + axis * 4 + 0x114, "<f", ratio)
            r.write(out, "<I", unsigned_conversion(f32(ratio * f32(get(out, "<I")))))
            return 0
        free = not get(get(source + 0x28 + axis * 8, "<Q") + antenna + 6, "<B")
        r.write(out, "<I", sigma * (1 if free else multiplier) * 2)
        return 1 if free else 7
    powers = get(source + 0x18, "<Q") + axis * 0x40
    indices = r.read(0x2A36E0 + which * 2, "<2B")
    a, b = [get(powers + i * 4, "<I") for i in indices]
    jnr = (
        get(obj + 0x18, "<Q")
        + get(source + 0x48, "<B") * 0x30
        + ((ring ^ 1) & 1) * 0x18
        + (4 if mode == 0 else 0x14)
        + (0xA8 if axis == 1 else 0xC)
    )
    if get(jnr, "<I") < max(a, b):
        real, imag = r.read(obj + axis * 24 + 0xF4, "<2h")
        denom = (real * real + imag * imag) & 0xFFFFFFFF
        from pen_analog_zero_features import divide

        ratio = divide(f32(power(base + 0x28 + (antenna - low) * 2)), f32(denom))
        r.write(obj + axis * 4 + 0x11C, "<f", ratio)
        value = f32(f32(ratio + 1.0) * f32(get(cfg + 0x260, "<B")))
        value = f32(f32(value + value) * f32(sigma))
        r.write(out, "<I", signed_conversion(value) & 0xFFFFFFFF)
        return 2
    multiplier = get(obj + 0x5B0, "<B")
    if multiplier * sigma <= a:
        return 4
    free = not get(get(source + 0x28 + axis * 8, "<Q") + antenna + 6, "<B")
    r.write(out, "<I", sigma * (1 if free else multiplier) * 2)
    return 3 if free else 6


def install_reference_pen_mag_compensation(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        args = [uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(8)]
        value = (
            threshold(r, *args[:4]) if address == 0x690B7C else compensation(r, *args)
        )
        uc.reg_write(arm.UC_ARM64_REG_X0, value)
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in (0x690B7C, 0x690C94):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats
