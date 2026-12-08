"""Magnitude-to-bits lookup, signal access and noise-state helpers."""

import math
from unicorn import UC_HOOK_CODE, arm64_const as arm

ENTRIES = (
    0x68EA14,
    0x6909A0,
    0x68ED30,
    0x690AC0,
    0x6909B0,
    0x68E92C,
    0x690B08,
    0x690A20,
    0x68EA4C,
    0x6909D0,
    0x68EBA8,
    0x68D7C8,
)


def slice_offset(mode):
    return 4 if mode & 255 == 2 else 8 if mode & 255 == 0 else 0


def run_mag_helper(r, address, args):
    get = lambda p, fmt: r.read(p, fmt)[0]
    obj = args[0]
    if address == 0x6909A0:
        return int(((args[1] - 1) & 0xFFFFFFFF) < 2)
    if address == 0x6909B0:
        return slice_offset(args[1])
    if address == 0x68ED30:
        state = get(obj + 0x5A4, "<I")
        return get(0x2A3A04 + state * 4, "<I") if state < 3 else 0
    if address == 0x68E92C:
        bit, mode, primary, ring = args[1:5]
        bit &= 255
        mode &= 0xFFFFFFFF
        if mode in (0, 5) and bit > (1 if mode == 0 else 5):
            raise ValueError(
                "bit attributes would read outside initialized native local"
            )
        first = (
            bit < 2
            if mode in (0, 1, 2)
            else (bit & 0xFB) == 0
            if mode == 4
            else bit == 0
            if mode == 5
            else False
        )
        second = bit == 0 if mode in (1, 2) else bit < 4 if mode == 4 else False
        r.write(primary, "<B", int(first))
        r.write(ring, "<B", int(second))
        return
    if address == 0x6909D0:
        mode, out, lookup, bit, sliced = args[1:6]
        item = lookup + (bit & 255) * 12
        a, b = r.read(item + 4, "<2B")
        r.write(out, "<2B", a, b)
        shift = slice_offset(mode)
        r.write(sliced, "<2B", (a + shift) & 255, (b + shift) & 255)
        return
    if address == 0x690B08:
        real, imag, maximum, antenna, data, which, index = args[1:8]
        which &= 255
        index &= 255
        if which >= 2 or index >= 9:
            raise ValueError("invalid bit-data window")
        raw, powers = r.read(data + which * 16, "<2Q")
        r.write(
            real, "<I", (get(real, "<I") + get(raw + 8 + index * 2, "<h")) & 0xFFFFFFFF
        )
        r.write(
            imag,
            "<I",
            (get(imag, "<I") + get(raw + 0x1A + index * 2, "<h")) & 0xFFFFFFFF,
        )
        power = get(powers + index * 4, "<I")
        if get(maximum, "<I") < power:
            r.write(antenna, "<B", (get(raw + 0x2C, "<B") + index) & 255)
            r.write(maximum, "<I", power)
        return
    source = args[1]
    mode = get(source + 0x41, "<B")
    if address == 0x68EA14:
        jnr = get(source + 0x50, "<Q")
        return int(
            mode == 0 and bool((get(jnr + 0x35, "<B") | get(jnr + 0x39, "<B")) & 6)
        )
    if address == 0x68D7C8:
        offsets = {0: 0xEC, 1: 0xB4, 2: 0xD0, 4: 4, 5: 0x68}
        if mode in offsets:
            r.write(args[2], "<Q", get(obj + 8, "<Q") + offsets[mode])
            if mode != 4:
                r.write(obj + 0x5A8, "<I", get(get(source + 0x50, "<Q") + 0x3C, "<B"))
        return
    if address == 0x690AC0:
        ring, which, axis = args[2:5]
        pointer = (
            get(obj + 8, "<Q")
            + get(source + 0x48, "<B") * 0x30
            + mode * 8
            + ((0 if ring & 1 else 2) + (which & 255)) * 2
        )
        return get(pointer + (0x1A0 if axis & 255 == 1 else 0x104), "<H")
    if address == 0x690A20:
        out, axis, lookup, bit = args[2:6]
        for which, index in enumerate(r.read(lookup + (bit & 255) * 12 + 4, "<2B")):
            if index == 255:
                r.write(out + which * 16, "<2Q", 0, 0)
            else:
                r.write(
                    out + which * 16,
                    "<2Q",
                    get(source, "<Q") + index * 0x30 + (0 if axis & 255 else 0x300),
                    obj + index * 0x48 + (0x148 if axis & 255 else 0x124),
                )
        return
    bit, lookup, ring = args[2:5]
    indices = r.read(lookup + (bit & 255) * 12 + 4, "<2B")
    selected = 0 if ring & 1 else 2
    cfg = get(obj + 8, "<Q") + get(source + 0x48, "<B") * 0x30 + mode * 8
    if address == 0x68EA4C:
        indices = [(i + slice_offset(mode)) & 255 for i in indices]
        noise = get(source + 0x38, "<Q")
        gain = get(obj + 0x5B6, "<B")
        clean = []
        for axis in range(2):
            clean.append(
                all(
                    get(noise + axis * 0x20 + i * 2, "<H")
                    < int(
                        math.sqrt(
                            get(
                                cfg + (0x1A0 if axis else 0x104) + (selected + j) * 2,
                                "<H",
                            )
                        )
                        * gain
                    )
                    for j, i in enumerate(indices)
                )
            )
        if not any(clean):
            r.write(obj + 0x5AD, "<B", 0)
            return
        r.write(obj + 0x5A4, "<I", 2 if all(clean) else 0 if clean[0] else 1)
        r.write(obj + 0x5AD, "<B", 1)
    elif address == 0x68EBA8:
        if max(indices) >= 16:
            raise ValueError("local-of-interest DFT outside recorded window")
        first, second = indices
        raw = get(source, "<Q")
        gain = get(obj + 0x5AE, "<B") * 2
        clear = []
        for axis in range(2):
            pointer = (
                get(source + 0x28 + axis * 8, "<Q")
                + get(raw + first * 0x30 + (0x2C if axis else 0x32C), "<b")
                + 10
            )
            a = get(obj + first * 0x48 + (0x158 if axis else 0x134), "<I")
            b = get(obj + second * 0x48 + (0x158 if axis else 0x134), "<I")
            # Native Y first-dominance branch compares the X second-bin power.
            other = get(obj + second * 0x48 + 0x134, "<I") if axis else b
            threshold = cfg + (0x1A0 if axis else 0x104) + selected * 2
            clear.append(
                not get(pointer, "<B")
                and (
                    (gain * get(threshold, "<H") < a and other < a >> 2)
                    or (gain * get(threshold + 2, "<H") < b and a < b >> 2)
                )
            )
        if any(clear):
            r.write(obj + 0x5A4, "<I", 2 if all(clear) else 0 if clear[0] else 1)
    else:
        raise ValueError("unknown magnitude helper")


def install_reference_pen_mag_helpers(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        result = run_mag_helper(
            r,
            address,
            [uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(8)],
        )
        if result is not None:
            uc.reg_write(arm.UC_ARM64_REG_X0, result)
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in ENTRIES:
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats
