"""Complete per-axis tip/ring auxiliary cleaning flow."""

from unicorn import UC_HOOK_CODE, arm64_const as arm
from reference_pen_signal_clean_hook import run_signal_clean
from reference_border_hook import classify_border


def run_clean_flow(r, obj, source, aux, peaks, enabled):
    get = lambda p, fmt: r.read(p, fmt)[0]

    def edge(axis, antenna):
        antenna &= 255
        table = get(obj + 0x248, "<Q")
        low, high = r.read(table + axis * 2 + 4, "<2B")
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
            if region == 255:
                return False
            if region >= get(obj + 0x240, "<I"):
                raise ValueError("clean-flow region outside table")
            low, high = r.read(table + region * 8 + 6, "<2B")
        return antenna in (low, high)

    def subtract(axis, transmitter, background, indices, both):
        selector = get(source + 0x2B1 + transmitter * 2 + axis, "<B")
        if selector >= 16 or not 0 <= background < 9:
            raise ValueError("clean-flow window outside bounded bank")
        window = aux + selector * 0x30 + (0x300 if axis == 0 else 0)
        baseline = [get(window + off + background * 2, "<h") for off in (8, 0x1A)]
        cleaned = aux + axis * 0x24 + (0x7D0 if transmitter == 0 else 0x818)
        original = aux + axis * 0x24 + (0x740 if transmitter == 0 else 0x788)
        for index in indices:
            if not both and not get(cleaned + index * 4, "<I"):
                continue
            values = []
            for offset, value in zip((8, 0x1A), baseline):
                difference = get(window + offset + index * 2, "<h") - value
                # Inputs are integers; native +/-0.5 followed by truncation keeps the difference.
                r.write(window + offset + index * 2, "<H", difference & 65535)
                values.append(difference)
            power = sum(v * v for v in values) & 0xFFFFFFFF
            r.write(cleaned + index * 4, "<I", power)
            if both:
                r.write(original + index * 4, "<I", power)

    changed = 0
    for axis in range(2):
        if (
            get(source + axis + 0x41, "<B")
            and not get(source + axis + 0x45, "<B")
            or get(obj + 0xD68, "<B")
        ):
            changed = 1
            center = get(aux + axis + 0xE60, "<B")
            cleaned = run_signal_clean(
                r, 0x67DCE4, obj, source, aux, axis, 0, center, 3
            )
            if not cleaned:
                r.write(enabled + axis, "<B", 0)
                peak = get(peaks + axis, "<B")
                if edge(axis, peak - 2):
                    run_signal_clean(
                        r, 0x67DF18, obj, source, aux, axis, 0, center, 3, center + 3
                    )
                elif edge(axis, peak + 2):
                    run_signal_clean(
                        r, 0x67DF18, obj, source, aux, axis, 0, center, 3, center - 3
                    )
                else:
                    near, border = classify_border(r, obj, axis, peak, 1)
                    if near:
                        subtract(axis, 0, 7 if border <= 1 else 1, range(9), False)
        if (
            get(obj + 0xD2F, "<B")
            and get(source + axis + 0x43, "<B")
            and not get(source + axis + 0x47, "<B")
        ):
            changed = 1
            cleaned = run_signal_clean(r, 0x67DCE4, obj, source, aux, axis, 1, 4, 4)
            if not cleaned:
                peak = get(aux + axis + 0xE56, "<B")
                if edge(axis, peak - 3):
                    subtract(axis, 1, 8, range(1, 8), True)
                elif edge(axis, peak + 3):
                    subtract(axis, 1, 0, range(1, 8), True)
                else:
                    near, border = classify_border(r, obj, axis, peak, 1)
                    if near:
                        subtract(axis, 1, 7 if border <= 1 else 1, range(9), False)
    return changed


def install_reference_pen_clean_flow(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        result = run_clean_flow(
            r, *(uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(5))
        )
        uc.reg_write(arm.UC_ARM64_REG_X0, result)
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x66E254, end=0x66E254)
    return stats
