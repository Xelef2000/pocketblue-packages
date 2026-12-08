"""Complete pre-position heuristics and ring validation."""

from unicorn import UC_HOOK_CODE, arm64_const as arm
from reference_pen_signal_trend_hook import run_signal_trend
from reference_pen_amplitude_criteria_hook import run_amplitude_criteria
from reference_pen_phase_criteria_hook import run_phase_criteria


def per_axis(r, obj, axis, source, peak, stitched):
    get = lambda p, fmt: r.read(p, fmt)[0]
    if axis not in (0, 1):
        raise ValueError("invalid heuristic axis")
    peak &= 255
    table = get(obj + 0x248, "<Q")
    low, high = r.read(table + axis * 2 + 4, "<2B")
    valid = True
    if (
        axis == 1
        and get(obj + 0x254, "<I") == 1
        and high < peak
        and get(obj + 0x240, "<I") > 1
    ):
        count = get(get(0xC2E258, "<Q") + 2, "<H")
        region = (
            255
            if peak >= count
            else get(get(get(0xC2E970, "<Q") + 8, "<Q") + peak, "<B")
        )
        valid = region != 255
        if valid:
            if region >= get(obj + 0x240, "<I"):
                raise ValueError("heuristic region outside table")
            low, high = r.read(table + region * 8 + 6, "<2B")
    if (
        valid
        and not stitched & 1
        and (low <= peak <= low + 2 or high - 2 <= peak <= high)
    ):
        return 2
    if not get(obj + 0xD68, "<B"):
        powers = obj + axis * 0x24 + (0x1F8 if stitched & 1 else 0x168)
        puc = bool(
            get(source + axis + 0x41, "<B") and not get(source + axis + 0x45, "<B")
        )
        result = run_signal_trend(r, obj, axis, powers, peak, stitched, puc)
        if result != 2:
            return result
    right = get(obj + axis * 0x24 + 0x174, "<I") < get(obj + axis * 0x24 + 0x17C, "<I")
    bins = (5, 3, 6, 2) if right else (3, 5, 2, 6)
    offsets = (1, -1, 2, -2) if right else (-1, 1, -2, 2)
    flags = [
        get(source + 0x4D + axis * 0x120 + peak + offset, "<B") for offset in offsets
    ]
    result = run_amplitude_criteria(r, obj, axis, bins, flags, source, stitched)
    if result != 2:
        return result
    cfg = get(obj + 0x110, "<Q")
    return run_phase_criteria(
        r,
        obj,
        source,
        bins,
        axis,
        0,
        peak,
        get(cfg + 0xB08, "<I"),
        get(cfg + 0xB0C, "<f"),
        flags,
    )


def run_prels(r, obj, source, peaks, stitched):
    result = 2
    for axis in range(2):
        current = per_axis(
            r, obj, axis, source, r.read(peaks + axis, "<B")[0], stitched
        )
        if current == 1:
            count = r.read(obj + 0x938 + axis, "<B")[0]
            r.write(obj + 0x938 + axis, "<B", max(count, 10))
            for offset, value in ((0x41, 1), (0x43, 1), (0x45, 0), (0x47, 0)):
                r.write(source + axis + offset, "<B", value)
            cfg = r.read(obj + 0x110, "<Q")[0]
            if (
                not r.read(cfg + 0x4E1, "<B")[0]
                and r.read(obj + 0xE8 + axis * 4, "<I")[0] == 2
            ):
                r.write(obj + 0xE8 + axis * 4, "<I", 1)
        if current != 2:
            result = current
    return result


def ring_validation(r, obj, source, tip, ring, peaks, deltas):
    tolerance = r.read(obj + 0x20, "<f")[0]
    if any(
        tolerance < abs(x - y) for x, y in zip(r.read(tip, "<2d"), r.read(ring, "<2d"))
    ):
        return 1
    cfg = r.read(obj + 0x110, "<Q")[0]
    threshold = r.read(cfg + 0xB10, "<I")[0]
    angle = r.read(cfg + 0xB14, "<f")[0]
    for axis in range(2):
        center = r.read(deltas + axis, "<b")[0] + 4
        bins = (center - 2, center - 1, center + 1, center + 2)
        if min(bins) < 0 or max(bins) > 8:
            raise ValueError("ring phase neighbors outside nine bins")
        flags = [
            r.read(source + 0x4D + axis * 0x120 + index, "<B")[0] for index in bins
        ]
        result = run_phase_criteria(
            r,
            obj,
            source,
            bins,
            axis,
            1,
            r.read(peaks + axis, "<b")[0],
            threshold,
            angle,
            flags,
        )
        if result != 2:
            return axis + 2
    return 0


def install_reference_pen_prels(r):
    stats = dict(calls=0, outer=0, axis=0, ring=0)

    def replace(uc, address, size, unused):
        args = [uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(6)]
        if address == 0x66D5EC:
            result = run_prels(r, *args[:4])
            kind = "outer"
        elif address == 0x67D9EC:
            result = per_axis(r, *args[:5])
            kind = "axis"
        else:
            result = ring_validation(r, *args)
            kind = "ring"
        uc.reg_write(arm.UC_ARM64_REG_X0, result)
        stats["calls"] += 1
        stats[kind] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in (0x66D5EC, 0x67D9EC, 0x66D490):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats
