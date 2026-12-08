"""Whole edge feature construction from bounded nine-bin signal windows."""

import math
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_pressure import f32
from pen_voltage_normalization import normalize
from pen_edge_gate import should_refresh
from pen_edge_samples import select_samples
from pen_edge_ratios import edge_ratios
from pen_edge_position import edge_position, select_edge_mapping
from pen_tip_normalizer import tip_normalizer


def run_edge_feature_flow(r, obj, source, aux):
    get = lambda p, fmt: r.read(p, fmt)[0]
    dfts = get(source + 0x290, "<Q")
    selectors = r.read(source + 0x2B1, "<4B")
    if any(v >= 16 for v in selectors):
        raise ValueError("edge feature selector outside bounded bank")
    centers = [
        [
            get(
                dfts
                + (0x300 if axis == 0 else 0)
                + selectors[tx * 2 + axis] * 0x30
                + 0x2E,
                "<B",
            )
            for axis in range(2)
        ]
        for tx in range(2)
    ]
    current = [
        (centers[0][axis] + get(aux + 0xE60 + axis, "<B") - 4) & 255
        for axis in range(2)
    ]
    tipraw = r.read(aux + 0x7D0, "<18I")
    ringraw = r.read(aux + 0x818, "<18I")
    tip, ring = normalize(
        get(source + 0x3F4, "<f"),
        get(get(obj + 0x10, "<Q") + 0x128, "<f"),
        (tipraw[:9], tipraw[9:]),
        (ringraw[:9], ringraw[9:]),
    )
    table = get(obj + 0x248, "<Q")
    shifts = [0, 0]
    for axis in range(2):
        lower, upper = r.read(table + 4 + axis * 2, "<2B")
        if (
            axis == 1
            and get(obj + 0x254, "<I") == 1
            and upper < current[axis]
            and get(obj + 0x240, "<I") > 1
        ):
            count = get(get(0xC2E258, "<Q") + 2, "<H")
            region = (
                255
                if current[axis] >= count
                else get(get(get(0xC2E970, "<Q") + 8, "<Q") + current[axis], "<B")
            )
            if region == 255:
                break
            if region >= get(obj + 0x240, "<I"):
                raise ValueError("edge feature region outside table")
            lower, upper = r.read(table + region * 8 + 6, "<2B")
        if not should_refresh(
            current[axis], lower, upper, get(aux + 0xE4C + axis * 4, "<I")
        ):
            continue
        selected = select_samples(
            current[axis], lower, upper, centers[0][axis], centers[1][axis]
        )
        indices = (
            selected.tip + selected.cross_tip + selected.ring + (selected.far_ring,)
        )
        if any(not 0 <= v < 9 for v in indices):
            raise ValueError("edge feature sample outside nine-bin window")
        shifts[axis] = (
            selected.offset - 256 if selected.offset >= 128 else selected.offset
        )
        vendor = get(source + 0x2B7, "<B")
        gain = (
            get(get(0xC2E238, "<Q") + 0x148 + vendor * 8, "<f") if vendor <= 2 else 1.0
        )
        features = edge_ratios(
            [tip[axis][i] for i in selected.tip],
            [tip[axis ^ 1][i] for i in selected.cross_tip],
            [ring[axis][i] for i in selected.ring],
            ring[axis][selected.far_ring],
            gain,
        )
        index = get(0x2A399A + axis, "<B")
        r.write(aux + 0x9A0 + index * 8, "<17d", *features)
        if selected.offset:
            antenna = (current[axis] + shifts[axis]) & 255
            mapping = select_edge_mapping(
                selected.low,
                selected.high,
                antenna,
                r.read(table + 4 + axis * 2, "<2B"),
            )
            value = 0.0
            if mapping is not None:
                slot, direction = mapping
                coefficient = get(get(obj + 0x838 + axis * 8, "<Q") + slot, "<B")
                vendor = get(obj + 8, "<I")
                if coefficient >= 6 or vendor >= 4:
                    raise ValueError("edge feature coefficient outside verified table")
                offset = 0x908 if get(source + 0x2B9, "<B") else 0x848 + vendor * 48
                coefficients = r.read(get(obj + offset + coefficient * 8, "<Q"), "<2f")
                value = edge_position(antenna, direction, features[0], coefficients)
            r.write(aux + 0xE10 + axis * 8, "<d", value)
    amplitudes = []
    for axis in range(2):
        start = shifts[axis] + 2
        if not 0 <= start <= 4:
            raise ValueError("edge feature shifted five-bin window invalid")
        amplitudes.extend(math.pow(f32(v), 0.125) for v in tip[axis][start : start + 5])
    r.write(aux + 0x860, "<10d", *amplitudes)
    identity = get(source + 0x2B0, "<B")
    if identity > 2:
        raise ValueError("edge normalizer identity outside verified state")
    history = aux + 0x940 + identity * 16
    flag = aux + 0xDB0 + identity
    value, updated, active, methods = tip_normalizer(
        amplitudes,
        r.read(aux + 0xE44, "<2I"),
        r.read(history, "<2d"),
        get(flag, "<B"),
        get(source + 0x2B8, "<B"),
    )
    r.write(aux + 0xDE0, "<d", value)
    r.write(history, "<2d", *updated)
    r.write(flag, "<B", active)
    r.write(aux + 0xE44, "<2I", *methods)
    for axis in range(2):
        a, b, c, d, e = [v * value for v in amplitudes[axis * 5 : axis * 5 + 5]]
        r.write(aux + 0x860 + axis * 40, "<5d", a, b, c, d, e)
        index = get(0x2A399C + axis, "<B")
        angle = (
            get(aux + 0xDF0 + axis * 8, "<d")
            - (
                shifts[axis]
                + get(aux + 0xE54 + axis, "<b")
                + get(aux + 0xE60 + axis, "<B")
                - 4
            )
        ) * get(0x280F68, "<d")
        features = (
            b * c - c * d,
            (b * b) * b - (d * d) * d,
            (b * b) * a - (d * d) * e,
            ((c - b) * (c - b) + (d - c) * (d - c)) * 0.5,
            math.sin(angle),
            math.cos(angle),
        )
        r.write(aux + 0x9A0 + index * 8, "<6d", *features)


def install_reference_pen_edge_feature_flow(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        run_edge_feature_flow(
            r, *(uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(3))
        )
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x672D00, end=0x672D00)
    return stats
