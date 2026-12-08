"""Working antenna selection and bit decisions when both axes are blocked."""

from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_pressure import f32
from pen_analog_zero_features import divide
from reference_pen_mag_free_hook import bit_data, sigma_pair
from reference_pen_mag_compensation_hook import threshold, compensation
from reference_pen_mag_helpers_hook import slice_offset


def search_blocked(
    r, scratch, obj, source, out, bit, state, lookup, noise_enabled, ring
):
    get = lambda p, fmt: r.read(p, fmt)[0]
    mode = get(source + 0x41, "<B")
    indices = r.read(lookup + (bit & 255) * 12 + 4, "<2B")
    if 255 in indices:
        return 0
    if max(indices) >= 16:
        raise ValueError("blocked candidate outside DFT window")
    shifted = [(i + slice_offset(mode)) & 255 for i in indices]
    if max(shifted) >= 16:
        raise ValueError("blocked candidate outside correlation table")
    masks = r.read(get(source + 0x50, "<Q") + 0x34, "<2I")
    local = [
        [
            int(bool(noise_enabled & 1 and (mask >> (index & 31)) & 1))
            for index in shifted
        ]
        for mask in masks
    ]
    candidates = []
    for axis in range(2):
        if get(obj + 0x5A4, "<I") == axis:
            continue
        sigmas = sigma_pair(r, obj, source, axis, ring)
        for which, index in enumerate(indices):
            power = get(
                get(source + 0x18, "<Q") + axis * 0x40 + shifted[which] * 4, "<I"
            )
            if sigmas[which] * get(obj + 0x5AE, "<B") * 2 >= power:
                continue
            raw = get(source, "<Q") + index * 0x30 + (0x300 if axis == 0 else 0)
            peak = get(raw + 0x2E, "<B")
            offset = (peak - get(raw + 0x2C, "<B")) & 255
            noise = get(
                get(source + 0x38, "<Q") + axis * 0x20 + shifted[which] * 2, "<H"
            )
            value = ((noise * noise * 2) & 0xFFFFFFFF) // 9
            r.write(scratch, "<I", value)
            code = compensation(
                r, obj, source, scratch, axis, peak, which, ring & 1, local[axis][which]
            )
            candidates.append((axis, which, offset, get(scratch, "<I"), code))
    if not candidates:
        return 0
    best = 0.0
    for axis, which, offset, value, code in candidates:
        power = get(get(source + 0x18, "<Q") + axis * 0x40 + shifted[which] * 4, "<I")
        score = divide(f32(power), f32((value + 1) & 0xFFFFFFFF))
        if not best < score:
            continue
        r.write(out + 8, "<B", shifted[which])
        r.write(out + 4, "<I", axis)
        r.write(out + 9, "<B", which)
        r.write(out + 0xC + which * 4, "<I", value)
        r.write(out + 0x14 + which, "<B", code & 255)
        raw = get(source, "<Q") + indices[which] * 0x30 + (0x300 if axis == 0 else 0)
        peak = (get(raw + 0x2C, "<B") + offset) & 255
        r.write(out, "<2B", peak, offset)
        other = 1 - which
        noise = get(get(source + 0x38, "<Q") + axis * 0x20 + shifted[other] * 2, "<H")
        r.write(out + 0xC + other * 4, "<I", ((noise * noise * 2) & 0xFFFFFFFF) // 9)
        code = compensation(
            r,
            obj,
            source,
            out + 0xC + other * 4,
            axis,
            peak,
            other,
            ring & 1,
            local[axis][other],
        )
        r.write(out + 0x14 + other, "<B", code & 255)
        r.write(state, "<I", 2)
        best = score
    return 1


def process_blocked(r, obj, source, work, bit, lookup, ring):
    get = lambda p, fmt: r.read(p, fmt)[0]
    axis = get(work + 4, "<I") & 255
    if axis >= 2:
        raise ValueError("invalid blocked axis")
    data = bit_data(r, obj, source, lookup, bit, axis)
    if not any(raw for raw, _ in data):
        return 0
    both = all(raw for raw, _ in data)
    chosen = get(work + 9, "<B") if both else int(not data[0][0])
    if chosen >= 2:
        raise ValueError("invalid blocked working bin")
    offset = (get(work, "<B") - get(data[chosen][0] + 0x2C, "<B")) & 255
    if offset >= 9:
        return 0
    denominators = r.read(work + 0xC, "<2I")
    if not both:
        power = get(data[chosen][1] + offset * 4, "<I")
        sign = 0xBEEF if chosen else -0xBEEF
        return (
            sign
            if (denominators[chosen] * get(obj + 0x5B3, "<B")) & 0xFFFFFFFF < power
            else -sign
        ) & 0xFFFFFFFF
    sigmas = sigma_pair(r, obj, source, axis, ring)
    powers = [get(p + offset * 4, "<I") for raw, p in data]
    if all(p < get(obj + 0x5AE, "<B") * 2 * s for p, s in zip(powers, sigmas)):
        return 0
    mode = get(source + 0x41, "<B")
    cfg = get(obj + 8, "<Q")
    if get(work + 9, "<B") == 1 and mode in (1, 2) and ring & 1:
        minimum = threshold(r, obj, source, get(work + 8, "<B"), axis)
        if (minimum * get(cfg + 0x25C, "<B")) & 0xFFFFFFFF > powers[1]:
            return (
                -(powers[0] // denominators[0] if denominators[0] else 0)
            ) & 0xFFFFFFFF
    if not all(denominators):
        return 0
    return (powers[1] // denominators[1] - powers[0] // denominators[0]) & 0xFFFFFFFF


def install_reference_pen_mag_blocked(r):
    stats = dict(calls=0)
    scratch = r.alloc(8)

    def replace(uc, address, size, unused):
        args = [uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(8)]
        value = (
            search_blocked(r, scratch, *args)
            if address == 0x68FEF8
            else process_blocked(r, *args[:6])
        )
        uc.reg_write(arm.UC_ARM64_REG_X0, value)
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in (0x68FEF8, 0x6905B8):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats
