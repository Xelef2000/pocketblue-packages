"""Bounded auxiliary and corner signal subtraction."""

from unicorn import UC_HOOK_CODE, arm64_const as arm


def run_signal_clean(
    r, address, obj, source, aux, axis, transmitter, center, radius, background=0
):
    get = lambda p, fmt: r.read(p, fmt)[0]
    if axis not in (0, 1) or transmitter not in (0, 1):
        raise ValueError("invalid cleaning axis/transmitter")
    center &= 255
    radius &= 255
    selector = get(source + 0x2B1 + transmitter * 2 + axis, "<B")
    if selector >= 16:
        raise ValueError("cleaning selector outside bounded bank")
    window = aux + selector * 0x30 + (0x300 if axis == 0 else 0)
    power = aux + axis * 0x24 + (0x740 if transmitter == 0 else 0x788)
    other_power = aux + axis * 0x24 + (0x7D0 if transmitter == 0 else 0x818)
    first, last = center - radius + 1, center + radius - 1
    if address == 0x67DCE4:
        table = get(obj + 0x248, "<Q")
        low, high = r.read(table + axis * 2 + 4, "<2B")
        antenna = (center + get(window + 0x2E, "<B") - 4) & 255
        valid = True
        if (
            axis == 1
            and get(obj + 0x254, "<I") == 1
            and high < antenna
            and get(obj + 0x240, "<I") > 1
        ):
            count = get(get(0xC2E258, "<Q") + 2, "<H")
            region = (
                255
                if antenna >= count
                else get(get(get(0xC2E970, "<Q") + 8, "<Q") + antenna, "<B")
            )
            valid = region != 255
            if valid:
                if region >= get(obj + 0x240, "<I"):
                    raise ValueError("cleaning region outside table")
                low, high = r.read(table + region * 8 + 6, "<2B")
        reach = (radius - 1) & 255
        if (
            center >= 9
            or valid
            and (low <= antenna <= low + reach or high - reach <= antenna <= high)
        ):
            return 0
        if first > last:
            return 1
        if not 0 <= center - radius <= center + radius < 9:
            raise ValueError("auxiliary interpolation endpoints outside nine bins")
        left, right = center - radius, center + radius
        baseline = [float(get(window + off + left * 2, "<h")) for off in (8, 0x1A)]
        increments = [
            (get(window + off + right * 2, "<h") - baseline[i]) / (radius * 2)
            for i, off in enumerate((8, 0x1A))
        ]
        vector_count = 0
    else:
        if first > last:
            return None
        if not 0 <= first <= last < 9 or not 0 <= background < 9:
            raise ValueError("corner subtraction outside nine bins")
        baseline = [
            float(get(window + off + background * 2, "<h")) for off in (8, 0x1A)
        ]
        increments = [0.0, 0.0]
        vector_count = ((last - first + 1) // 4) * 4 if radius > 4 else 0
    for index in range(first, last + 1):
        values = []
        for part, offset in enumerate((8, 0x1A)):
            baseline[part] += increments[part]
            difference = get(window + offset + index * 2, "<h") - baseline[part]
            value = int(difference + (0.5 if difference > 0 else -0.5))
            r.write(window + offset + index * 2, "<H", value & 65535)
            # Native vector corner path narrows before squaring; scalar path does not.
            values.append(
                ((value + 32768) & 65535) - 32768
                if index - first < vector_count
                else value
            )
        squared = sum(value * value for value in values) & 0xFFFFFFFF
        r.write(power + index * 4, "<I", squared)
        if address == 0x67DF18:
            r.write(other_power + index * 4, "<I", squared)
    return 1 if address == 0x67DCE4 else None


def install_reference_pen_signal_clean(r):
    stats = dict(calls=0, auxiliary=0, corner=0)

    def replace(uc, address, size, unused):
        args = [uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(8)]
        result = run_signal_clean(r, address, *args)
        if result is not None:
            uc.reg_write(arm.UC_ARM64_REG_X0, result)
        stats["calls"] += 1
        stats["auxiliary" if address == 0x67DCE4 else "corner"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in (0x67DCE4, 0x67DF18):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats
