"""Whole model feature preparation, composed from owned scalar stages."""

import math
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_pressure import f32
from pen_tip_normalizer import tip_normalizer
from pen_ring_features import alternate_ring, normalize_ring
from pen_cross_features import cross_features
from pen_model_features import model_features_samples
from pen_coarse_angles import coarse_angles
from reference_pen_edge_feature_flow_hook import run_edge_feature_flow


def run_feature_flow(r, obj, source, aux, distance, area, near, border, history):
    get = lambda p, fmt: r.read(p, fmt)[0]
    near, border, history = bool(near & 1), bool(border & 1), bool(history & 1)
    amplitudes = [
        math.pow(f32(get(aux + 0x7D0 + axis * 0x24 + i * 4, "<I")), 0.125)
        for axis in range(2)
        for i in range(2, 7)
    ]
    r.write(aux + 0x860, "<10d", *amplitudes)
    identity = get(source + 0x2B0, "<B")
    if identity > 2:
        raise ValueError("feature normalizer identity outside verified state")
    ptr = aux + 0x940 + identity * 16
    flag = aux + 0xDB0 + identity
    value, updated, active, methods = tip_normalizer(
        amplitudes,
        r.read(aux + 0xE44, "<2I"),
        r.read(ptr, "<2d"),
        get(flag, "<B"),
        get(source + 0x2B8, "<B"),
    )
    r.write(aux + 0xDE0, "<d", value)
    r.write(ptr, "<2d", *updated)
    r.write(flag, "<B", active)
    r.write(aux + 0xE44, "<2I", *methods)

    def border_categories():
        for axis in range(2):
            category = get(aux + 0xE4C + axis * 4, "<I")
            if category != 4:
                r.write(aux + 0xE4C + axis * 4, "<I", 1)
            elif get(aux + 0xE44 + axis * 4, "<I") == 2 and border:
                r.write(aux + 0xE4C + axis * 4, "<I", 7)

    if value == -1 or (area == 1 and not near) or (area == 2 and not border):
        if area == 2:
            border_categories()
        else:
            r.write(aux + 0xE4C, "<2I", 5, 5)
        r.write(aux + 0xE44, "<2I", 1, 1)
        return
    if area == 1 and near:
        category = 6 if r.read(aux + 0xE44, "<2I") == (2, 2) else 5
        r.write(aux + 0xE4C, "<2I", category, category)
    elif area == 2 and border:
        border_categories()
    for axis in range(2):
        if get(obj + 0xE8 + axis * 4, "<I") != 4:
            a, b, c, d, e = [v * value for v in amplitudes[axis * 5 : axis * 5 + 5]]
            r.write(aux + 0x860 + axis * 40, "<5d", a, b, c, d, e)
            r.write(
                aux + 0x9A0 + axis * 0x48,
                "<6d",
                b - d,
                a - e,
                b * b - d * d,
                b * c - c * d,
                a * b - d * e,
                a * c - c * e,
            )
    for axis in range(2):
        if get(aux + 0xE44 + axis * 4, "<I") in (1, 2):
            a, b, c, d, e = r.read(aux + 0x860 + axis * 40, "<5d")
            r.write(
                aux + 0x9D0 + axis * 0x48,
                "<3d",
                b * (b * b) - d * (d * d),
                (b * b) * c - (d * d) * c,
                (b * b) * a - (d * d) * e,
            )
            r.write(
                aux + 0xB58 + axis * 0x70,
                "<d",
                ((c - b) * (c - b) + (d - c) * (d - c)) * 0.5,
            )
            angle = (
                get(aux + 0xDF0 + axis * 8, "<d")
                - (get(aux + 0xE54 + axis, "<b") + get(aux + 0xE60 + axis, "<B") - 4)
            ) * get(0x280F68, "<d")
            r.write(aux + 0xB70 + axis * 0x70, "<2d", math.sin(angle), math.cos(angle))
    if r.read(aux + 0xE44, "<2I") != (2, 2) and not history:
        return
    invalidate = False
    if not near:
        table = get(obj + 0x248, "<Q")
        for axis in range(2):
            antenna = get(aux + 0xE64 + axis, "<B")
            low, high = r.read(table + 4 + axis * 2, "<2B")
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
                    break
                if region >= get(obj + 0x240, "<I"):
                    raise ValueError("feature region outside table")
                low, high = r.read(table + region * 8 + 6, "<2B")
            if low <= antenna <= low + 1 or high - 1 <= antenna <= high:
                invalidate = True
                break
    elif area == 1 and not get(obj + 0xD2F, "<B"):
        r.uc.mem_write(aux + 0xE44, bytes(r.uc.mem_read(0x5FBD0, 16)))
        return
    if any(abs(v) > 2 for v in r.read(aux + 0xE62, "<2b")):
        invalidate = True
    if invalidate and (area == 1 or any(v == 3.0 for v in r.read(aux + 0x600, "<2d"))):
        r.uc.mem_write(aux + 0xE44, bytes(r.uc.mem_read(0x5FBD0, 16)))
        return
    if get(obj + 0xD2F, "<B") and any(
        abs(v) > get(obj + 0x1C, "<B") for v in r.read(aux + 0xE68, "<2b")
    ):
        r.write(aux + 0xE58, "<Q", 0)
        r.write(aux + 0xE44, "<2I", 5, 5)
        return
    samples = r.read(
        aux + (0x818 if alternate_ring(r.read(aux + 0xE4C, "<2I")) else 0x788), "<19I"
    )
    r.write(aux + 0x8B0, "<19d", *normalize_ring(samples))
    for axis in range(2):
        tip = r.read(aux + 0x860 + axis * 40, "<5d")
        ring = r.read(aux + 0x8B0 + axis * 72, "<9d")
        r.write(aux + 0xA30 + axis * 0x90, "<18d", *cross_features(tip, ring))
    for axis in range(2):
        shift = get(aux + 0xE62 + axis, "<b")
        center = ((shift + 4 + 128) % 256) - 128
        slope = aux + 0x8B0 + axis * 72 + (shift + 3) * 8
        moment = aux + 0x8B0 + axis * 72 + (center - 2) * 8
        if not (aux <= slope <= aux + 0xF00 - 24 and aux <= moment <= aux + 0xF00 - 40):
            raise ValueError("feature samples escape auxiliary storage")
        values = model_features_samples(
            r.read(aux + 0x860 + axis * 40, "<5d"),
            r.read(slope, "<3d"),
            r.read(moment, "<5d"),
            get(aux + 0xDF0 + axis * 8, "<d"),
            get(aux + 0xE00 + axis * 8, "<d"),
            get(aux + 0xE64 + axis, "<b"),
            get(aux + 0xE54 + axis, "<b"),
            get(aux + 0xE60 + axis, "<B"),
            get(distance + axis * 8, "<d"),
        )
        for index, result in values.items():
            r.write(aux + 0xB50 + axis * 0x70 + index * 8, "<d", result)
    result = coarse_angles(
        get(aux + 0xBB8, "<d"),
        get(aux + 0xC28, "<d"),
        r.read(get(obj + 0x108, "<Q") + 0x58, "<2f"),
        get(obj + 0x18, "<f"),
    )
    r.write(aux + 0xC30, "<2d", *result)
    if area in (1, 2):
        run_edge_feature_flow(r, obj, source, aux)


def install_reference_pen_feature_flow(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        run_feature_flow(
            r, *(uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(8))
        )
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x671D38, end=0x671D38)
    return stats
