"""Signal preparation and border extrapolation for analog zero-force processing."""

import math
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_pressure import f32


def regression(values, coefficients):
    total = 0.0
    for a, b in zip(values, coefficients):
        total = f32(total + f32(a * b))
    return 0.0 if math.isnan(total) or total <= 0.0 else total


def run_zero_borders(r, obj, source, vendor, enabled):
    get = lambda p, fmt: r.read(p, fmt)[0]
    cfg = get(obj, "<Q") + (vendor & 65535) * 0x1658
    for axis in range(2):
        count = get(obj + 0x10 + axis * 2, "<H")
        center = get(source + 0x92 + axis, "<B")
        if min(center, count - center - 1) < 2:
            r.write(enabled, "<B", 0)
        for ring in range(2):
            if ring and not get(enabled, "<B"):
                break
            center = get(source + 0x90 + axis + ring * 2, "<B")
            if center >= 4 and count >= center + 4:
                continue
            pointer = obj + 0x14 + axis * 0x24 + ring * 0x48
            values = list(r.read(pointer, "<9f"))
            if center >= 4:
                values.reverse()
            other = obj + 0x14 + (1 - axis) * 0x24 + ring * 0x48
            features = list(r.read(other + 0xC, "<3f")) + values[8:3:-1]
            for index in range(3, -1, -1):
                distance = 4 - index
                if center < distance or count <= center + distance:
                    coefficients = r.read(
                        cfg
                        + axis * 0xB0
                        + (0x14FC if ring else 0x1390)
                        + (3 - index) * 0x2C,
                        "<" + str(len(features)) + "f",
                    )
                    values[index] = regression(features, coefficients)
                features.append(values[index])
            if center >= 4:
                values.reverse()
            r.write(pointer, "<9f", *values)


def run_zero_signals(r, address, args):
    get = lambda p, fmt: r.read(p, fmt)[0]
    obj = args[0]
    if address == 0x6963E4:
        vendor, out = args[1:3]
        vendor &= 255
        if vendor >= 62:
            return 0
        cfg = get(obj, "<Q")
        index = get(cfg + 0x6FC0 + vendor * 2, "<H")
        if index == 65535 or index >= get(cfg, "<I"):
            return 0
        r.write(out, "<H", index)
        return 1
    if address == 0x697AE0:
        out, source, count, reverse = args[1:5]
        if count > 64 or (reverse & 1 and count > 9):
            raise ValueError("unbounded zero-force antenna copy")
        for i in range(count):
            r.write(
                out + i * 4, "<I", get(source + (8 - i if reverse & 1 else i) * 4, "<I")
            )
    elif address == 0x697BFC:
        out, ring, axis, count, vendor = args[1:6]
        if count > 11 or axis not in (0, 1):
            raise ValueError("unbounded zero-force regression")
        cfg = (
            get(obj, "<Q")
            + (vendor & 65535) * 0x1658
            + axis * 0xB0
            + (count - 8) * 0x2C
            + (0x14FC if ring == 1 else 0x1390)
        )
        r.write(
            out + count * 4,
            "<f",
            regression(
                r.read(out, "<" + str(count) + "f"), r.read(cfg, "<" + str(count) + "f")
            ),
        )
    elif address == 0x697C78:
        run_zero_borders(r, *args[:4])
    elif address == 0x697408:
        source, vendor, enabled = args[1:4]
        level = get(source + 0x94, "<B")
        if level >= 3:
            return 0
        gain = get(get(0xC2E238, "<Q") + 0x148 + level * 8, "<f")
        gain = f32(gain * gain)
        for axis in range(2):
            r.write(
                obj + 0xA4 + axis * 4,
                "<I",
                (get(source + 0x92 + axis, "<B") - get(source + 0x90 + axis, "<B"))
                & 0xFFFFFFFF,
            )
            for ring in range(2):
                offset = axis * 0x24 + ring * 0x48
                values = [f32(gain * f32(x)) for x in r.read(source + offset, "<9I")]
                r.write(obj + 0x14 + offset, "<9f", *values)
        run_zero_borders(r, obj, source, vendor, enabled)
        return 1
    else:
        raise ValueError("unknown analog zero signal entry")


def install_reference_pen_analog_zero_signals(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        result = run_zero_signals(
            r,
            address,
            [uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(6)],
        )
        if result is not None:
            uc.reg_write(arm.UC_ARM64_REG_X0, result)
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in (0x6963E4, 0x697AE0, 0x697BFC, 0x697C78, 0x697408):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats
