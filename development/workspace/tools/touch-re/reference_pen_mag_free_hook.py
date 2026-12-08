"""Working-antenna search and bit decisions on a free axis."""

from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_pressure import f32
from pen_pressure_curve import signed_conversion
from pen_analog_zero_features import divide
from reference_pen_mag_compensation_hook import threshold
from reference_pen_mag_helpers_hook import run_mag_helper


def bit_data(r, obj, source, lookup, bit, axis):
    data = []
    raw = r.read(source, "<Q")[0]
    for index in r.read(lookup + (bit & 255) * 12 + 4, "<2B"):
        if index == 255:
            data.append((0, 0))
            continue
        if index >= 16:
            raise ValueError("magnitude DFT outside recorded window")
        data.append(
            (
                raw + index * 0x30 + (0x300 if axis == 0 else 0),
                obj + index * 0x48 + (0x124 if axis == 0 else 0x148),
            )
        )
    return data


def sigma_pair(r, obj, source, axis, ring):
    return [run_mag_helper(r, 0x690AC0, [obj, source, ring, i, axis]) for i in range(2)]


def search_free(r, obj, source, out, bit, state, lookup, axis, ring):
    axis &= 255
    if axis >= 2:
        return 0
    get = lambda p, fmt: r.read(p, fmt)[0]
    retried = False
    any_allowed = False
    while True:
        sigmas = sigma_pair(r, obj, source, axis, ring)
        data = bit_data(r, obj, source, lookup, bit, axis)
        if not all(raw for raw, powers in data):
            return 0
        low, high = r.read(get(source + 8, "<Q") + axis * 2, "<2B")
        candidates = []
        for raw, powers in data:
            start = get(raw + 0x2C, "<b")
            best = [0, 0, 0, 1]
            for center in range(9):
                absolute = center + start
                if not low <= absolute & 255 <= high:
                    continue
                if center == 0 or absolute == low:
                    first, last = center, center + 1
                else:
                    first, last = (
                        center - 1,
                        center + int(center != 8 and absolute != high),
                    )
                real = imag = maximum = peak = count = 0
                for i in range(first, last + 1):
                    if not get(
                        get(source + 0x28 + axis * 8, "<Q") + start + i + 6, "<B"
                    ) or get(obj + 0x5AD, "<B"):
                        real += get(raw + 8 + i * 2, "<h")
                        imag += get(raw + 0x1A + i * 2, "<h")
                        count += 1
                        any_allowed = True
                        power = get(powers + i * 4, "<I")
                        if maximum < power:
                            maximum = power
                            peak = (start + i) & 255
                power = (real * real + imag * imag) & 0xFFFFFFFF
                if count and best[0] // (best[3] * best[3]) < power // (count * count):
                    best = [power, maximum, peak, count]
            candidates.append(best)
        if not any_allowed:
            return 0
        chosen = int(candidates[0][0] <= candidates[1][0])
        other = 1 - chosen
        power, maximum, peak, count = candidates[chosen]
        sigma = sigmas[chosen]
        if (
            get(obj + 0x5AE, "<B") * sigma * 2 < maximum
            and sigma * get(obj + 0x5AF, "<B") * count * 2 < power
        ):
            start = get(data[chosen][0] + 0x2C, "<b")
            offset = peak - start
            if not 0 <= offset < 9:
                raise ValueError("selected magnitude antenna outside window")
            other_power = get(data[other][1] + offset * 4, "<I")
            independent = other_power < sigmas[other] * get(obj + 0x5B2, "<B")
            previous = get(obj + 0x5A4, "<I")
            if independent or previous != 2 or axis == 0:
                r.write(state, "<I", 0 if independent or previous == 2 else 2)
                r.write(out, "<2B", peak, offset)
                r.write(out + 4, "<I", axis)
                r.write(
                    out + 8,
                    "<3B",
                    get(lookup + (bit & 255) * 12 + 4 + chosen, "<B"),
                    chosen,
                    other,
                )
                if independent:
                    return 1
                if previous != 2:
                    return 0
                axis = 1
                retried = True
                continue
            r.write(state, "<I", 1)
            return 1
        if retried:
            r.write(state, "<I", 1)
            return 1
        return 0


def process_free(r, obj, source, work, bit, lookup, axis, primary, ring, retain):
    get = lambda p, fmt: r.read(p, fmt)[0]
    axis &= 255
    if axis >= 2:
        raise ValueError("invalid free-axis decision")
    sigmas = sigma_pair(r, obj, source, axis, ring)
    data = bit_data(r, obj, source, lookup, bit, axis)
    if not any(raw for raw, powers in data):
        return 0
    chosen = (
        get(work + 9, "<B") if all(raw for raw, powers in data) else int(not data[0][0])
    )
    if chosen >= 2 or not data[chosen][0]:
        raise ValueError("invalid selected working bin")
    offset = (get(work, "<B") - get(data[chosen][0] + 0x2C, "<B")) & 255
    if offset >= 9:
        return 0
    if not all(raw for raw, powers in data):
        sign = 0xBEEF if not data[0][0] else -0xBEEF
        return (
            sign
            if get(obj + 0x5B3, "<B") * sigmas[chosen] * 2
            < get(data[chosen][1] + offset * 4, "<I")
            else -sign
        ) & 0xFFFFFFFF
    powers = [get(p + offset * 4, "<I") for raw, p in data]
    if not primary & 1 and all(
        p < get(obj + 0x5B4, "<B") * 2 * s for p, s in zip(powers, sigmas)
    ):
        return 0
    cfg = get(obj + 8, "<Q")
    mode = get(source + 0x41, "<B")
    if mode in (1, 2) and ring & 1 and get(work + 9, "<B") == 1:
        minimum = threshold(r, obj, source, get(work + 8, "<B"), axis)
        if powers[1] < (minimum * get(cfg + 0x25C, "<B")) & 0xFFFFFFFF:
            divisor = (
                sigmas[0] * 2 * (get(obj + 0x5B5, "<B") if primary & 1 else 1)
            ) & 0xFFFFFFFF
            return (-(powers[0] // divisor if divisor else 0)) & 0xFFFFFFFF
    if not retain & 1:
        chosen = int(powers[0] <= powers[1])
    if not primary & 1:
        radius = get(cfg + (0x25E if ring & 1 else 0x25F), "<B")
        first = max(0, offset - radius) & 255
        last = min(9, offset + radius) & 255
        sums = [[0, 0], [0, 0]]
        count = 0
        raw, power_pointer = data[chosen]
        start = get(raw + 0x2C, "<b")
        for i in range(first, last + 1):
            if (
                not get(get(source + 0x28 + axis * 8, "<Q") + start + i + 6, "<B")
                or get(obj + 0x5AD, "<B")
            ) and (
                i == offset
                or get(power_pointer + offset * 4, "<I") >> 2
                < get(power_pointer + i * 4, "<I")
            ):
                count += 1
                for j, (raw, _) in enumerate(data):
                    sums[j][0] += get(raw + 8 + i * 2, "<h")
                    sums[j][1] += get(raw + 0x1A + i * 2, "<h")
        values = [
            ((a * a + b * b) & 0xFFFFFFFF) // ((sigma * (count & 255) * 2) | 1)
            for (a, b), sigma in zip(sums, sigmas)
        ]
        return (values[1] - values[0]) & 0xFFFFFFFF
    values = [p // (s * 2) if s else 0 for p, s in zip(powers, sigmas)]
    difference = (values[1] - values[0]) & 0xFFFFFFFF
    signed = difference if difference < 0x80000000 else difference - 0x100000000
    chosen = int(signed < 1)
    denominator = divide(
        f32(powers[chosen]), f32(sigmas[chosen] * get(obj + 0x5B2, "<B"))
    )
    return signed_conversion(divide(f32(signed), denominator)) & 0xFFFFFFFF


def install_reference_pen_mag_free(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        args = [uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(8)]
        if address == 0x68F0A0:
            result = search_free(r, *args)
        else:
            result = process_free(
                r, *args, r.read(uc.reg_read(arm.UC_ARM64_REG_SP), "<Q")[0]
            )
        uc.reg_write(arm.UC_ARM64_REG_X0, result)
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in (0x68F0A0, 0x68F910):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats
