"""Whole ink-position flow, using owned subflows and private model inputs."""

import math
import struct
from unicorn import UC_HOOK_CODE, arm64_const as arm
from extract_pen_decision_program import ALL_SUPPORTED, extract_program
from pen_dft_peak import find_peak
from pen_active_centroid import active_centroids
from pen_position_combine import combine_position
from reference_border_hook import classify_border
from reference_pen_near_model_presence_hook import run_near_model_presence
from reference_pen_model_presence_hook import run_model_presence
from reference_pen_border_com_hook import run_border_com
from reference_pen_ring_centroids_flow_hook import run_ring_centroids_flow
from reference_pen_prels_hook import run_prels, ring_validation
from reference_pen_signal_trend_hook import run_signal_trend
from reference_pen_highfreq_hover_hook import run_highfreq_hover
from reference_pen_stitched_crop_hook import run_stitched_crop
from reference_pen_ls_transfer_hook import run_ls_transfer
from reference_pen_clean_flow_hook import run_clean_flow
from reference_pen_border_history_hook import run_border_history
from reference_pen_xgboost_flow_hook import run_xgboost_flow
from reference_pen_tilt_flow_hook import run_tilt_flow


def run_ink_flow(r, programs, scratch, obj, source, xptr, yptr, out, raw, ringx, ringy):
    get = lambda p, fmt: r.read(p, fmt)[0]
    aux, rows = scratch, scratch + 0xE80
    centers, ringcenters, peaks, enabled, stored = (
        scratch + 0xF30 + i * 8 for i in range(5)
    )
    work = scratch + 0xF60
    selected = [get(xptr, "<d"), get(yptr, "<d")]
    selectors = r.read(source + 0x2B1, "<2B")
    if any(v >= 16 for v in selectors):
        raise ValueError("ink DFT selector outside bounded bank")
    center = [
        get(raw + selectors[a] * 0x30 + (0x300 if a == 0 else 0) + 0x2E, "<B")
        for a in range(2)
    ]
    r.write(centers, "<2B", *center)
    r.write(ringcenters, "<2B", ringx & 255, ringy & 255)
    near = run_near_model_presence(r, obj, source)
    border = run_model_presence(r, 0x66AF80, obj, source)
    r.write(rows, "<20d", *([-1.0] * 20))
    for axis in range(2):
        dft = (
            get(source + 0x290, "<Q")
            + selectors[axis] * 0x30
            + (0x300 if axis == 0 else 0)
        )
        index, _ = find_peak(r.read(dft + 8, "<9h"), r.read(dft + 0x1A, "<9h"), 0, 9)
        r.write(obj + 0xD2C + axis, "<B", index)
        r.write(peaks + axis, "<B", (center[axis] + index - 4) & 255)
    if near or border:
        for tx in range(2):
            run_stitched_crop(r, obj, source, peaks, tx)
    r.write(obj + 0xD2E, "<B", 0)
    r.write(obj + 0xD31, "<B", 0)
    for axis in range(2):
        value = run_border_com(
            r, obj, source, get(peaks + axis, "<B"), get(peaks + (axis ^ 1), "<B"), axis
        )
        r.write(rows + 4 * 16 + axis * 8, "<d", value)
    r.write(out + 0x86, "<B", get(obj + 0xD2E, "<B"))
    r.write(out + 0x118, "<B", 0)
    table = get(obj + 0x248, "<Q")
    for axis in range(2):
        peak = get(peaks + axis, "<B")
        low, high = r.read(table + 4 + axis * 2, "<2B")
        if (
            axis == 1
            and get(obj + 0x254, "<I") == 1
            and high < peak
            and get(obj + 0x240, "<I") > 1
        ):
            length = get(get(0xC2E258, "<Q") + 2, "<H")
            region = (
                255
                if peak >= length
                else get(get(get(0xC2E970, "<Q") + 8, "<Q") + peak, "<B")
            )
            if region == 255:
                continue
            if region >= get(obj + 0x240, "<I"):
                raise ValueError("ink region outside table")
            low, high = r.read(table + region * 8 + 6, "<2B")
        if peak in (low, high):
            value = get(rows + 64 + axis * 8, "<d")
            if value == -1.0:
                r.write(obj + 0xE8 + axis * 4, "<I", 5)
            else:
                r.write((xptr, yptr)[axis], "<d", value)
                r.write(out + 0x6C + axis * 4, "<I", 4)
            if get(source + 0x2B8, "<B") == 2 and border:
                r.write(out + 0x118, "<B", 1)
    if 5 in r.read(obj + 0xE8, "<2I"):
        r.write(obj + 0xE8, "<2I", 5, 5)
        if get(obj + 0xD2E, "<B"):
            run_border_history(r, 0x69CE60, [obj + 0xD38], [])
        return
    profile = get(obj + 0x10, "<Q") + get(obj + 0xF0, "<I") * 8
    vendor = get(source + 0x400, "<Q")
    tail = bool(
        vendor
        and get(vendor + 6, "<B")
        and get(source + 0x2B9, "<B")
        and get(source + 0x2B0, "<B") in (0, 5)
    )
    powerbase = obj + (0x1F8 if near or border else 0x168)
    values = active_centroids(
        (r.read(powerbase, "<9I"), r.read(powerbase + 0x24, "<9I")),
        r.read(centers, "<2b"),
        r.read(obj + 0xD2C, "<2B"),
        r.read(profile + 0x118, "<2f") if not tail else (0.0, 0.0),
        tail,
    )
    r.write(rows + 16, "<2d", *values)
    r.write(rows + 80, "<2d", *values)
    cfg = get(obj + 0x110, "<Q")
    if get(source + 0x2B0, "<B") in (1, 2) and get(obj + 0xD2F, "<B"):
        run_ring_centroids_flow(
            r,
            obj,
            obj + 0xA10,
            obj + 0x120,
            obj + 0xAA0,
            obj + 0x1B0,
            obj + 0x9E0,
            obj + 0x26E,
            obj + 0x26A,
            obj + 0x268,
            obj + 0x26C,
            centers,
            ringcenters,
            near,
            border,
        )
        invalid = -1.0 in r.read(obj + 0x9E0, "<2d")
        if not invalid and get(cfg + 0xB18, "<B"):
            invalid = bool(
                ring_validation(
                    r, obj, source, rows + 16, obj + 0x9E0, obj + 0x268, obj + 0x26C
                )
            )
        if invalid:
            r.write(obj + 0xD2F, "<B", 0)
            r.write(obj + 0xE8, "<2I", 1, 1)
        elif get(obj + 0xD2F, "<B") and any(
            abs(v) > get(obj + 0x1C, "<B") for v in r.read(obj + 0x26A, "<2b")
        ):
            r.write(obj + 0xE8, "<2I", 5, 5)
            return
    puc = [
        bool(get(source + 0x41 + a, "<B") and not get(source + 0x45 + a, "<B"))
        for a in range(2)
    ]
    criterion = 2
    if get(cfg + 0xB1D, "<B") and get(source + 0x2B0, "<B") in (1, 2):
        criterion = run_prels(r, obj, source, centers, near | border)
        if criterion != 2 and get(source + 0x2B8, "<B") == 2:
            r.write(out + 0x85, "<B", 1)
    states = r.read(obj + 0xE8, "<2I")
    if states[1] == 2 and states[0] != 2:
        r.write(obj + 0xEC, "<I", 1)
    elif states[0] == 2 and states[1] != 2:
        r.write(obj + 0xE8, "<I", 1)
    run_highfreq_hover(r, obj, source, *center)
    selected = [get(xptr, "<d"), get(yptr, "<d")]
    r.write(stored, "<2B", 0, 0)
    r.uc.mem_write(aux, bytes(0xE78))
    r.write(aux + 0x600, "<2d2IB", 3.0, 3.0, 0, 0, 0)
    prediction = (
        get(source + 0x3F9, "<B")
        and not get(get(obj + 0x260, "<Q"), "<B")
        and get(source + 0x2B0, "<B") in (1, 2)
        and get(cfg + 0x4E1, "<B")
    )
    if not prediction:
        for axis in range(2):
            if get(out + 0x6C + axis * 4, "<I") != 4:
                r.write(out + 0x6C + axis * 4, "<I", 1)
                r.write(obj + 0xE8, "<I", 4)  # Native writes X scenario for both axes.
    else:
        run_ls_transfer(
            r, 0x66DF58, [obj, rows, aux, source, out, centers, ringcenters, 0]
        )
        r.write(enabled, "<2B", 1, 1)
        changed = run_clean_flow(r, obj, source, aux, peaks, enabled)
        r.write(aux + 0xE6B, "<B", changed & 1)
        if get(cfg + 0xB1D, "<B") and get(obj + 0xD68, "<B"):
            checks = [
                run_signal_trend(
                    r,
                    obj,
                    a,
                    aux + (0x740 if get(enabled + a, "<B") else 0x7D0) + a * 0x24,
                    center[a],
                    near | border,
                    puc[a],
                )
                for a in range(2)
            ]
            if 0 in checks and get(source + 0x2B8, "<B") == 2:
                r.write(out + 0x85, "<B", 1)
        kind, _ = run_border_history(
            r,
            0x69CE7C,
            [obj + 0xD38, source, out, criterion, get(obj + 0xD2F, "<B"), border],
            [],
        )
        if not kind:
            if get(obj + 0xE8, "<I") in (5, 6):
                return
            if changed:
                values = active_centroids(
                    (r.read(aux + 0x7D0, "<9I"), r.read(aux + 0x7F4, "<9I")),
                    r.read(centers, "<2b"),
                    r.read(aux + 0xE60, "<2B"),
                    r.read(profile + 0x118, "<2f"),
                )
                r.write(aux + 0xDF0, "<2d", *values)
                if get(obj + 0xD2F, "<B"):
                    run_ring_centroids_flow(
                        r,
                        obj,
                        aux + 0x620,
                        aux + 0x788,
                        aux + 0x6B0,
                        aux + 0x818,
                        aux + 0xE00,
                        aux + 0xE66,
                        aux + 0xE68,
                        aux + 0xE64,
                        aux + 0xE62,
                        centers,
                        ringcenters,
                        near,
                        border,
                    )
                    if get(obj + 0xD2F, "<B") and any(
                        abs(v) > get(obj + 0x1C, "<B")
                        for v in r.read(aux + 0xE68, "<2b")
                    ):
                        r.write(obj + 0xE8, "<2I", 5, 5)
                        return
            run_xgboost_flow(r, programs, work, obj, source, aux, rows, near, border)
            if border:
                run_border_history(r, 0x69CFD0, [obj + 0xD38, aux, 0], [])
        else:
            run_border_history(
                r, 0x69CF1C, [obj + 0xD38, out, aux, obj + 0xE8, kind], []
            )
            _, bits = run_border_history(r, 0x69D264, [obj + 0xD38, kind], [])
            hist = struct.unpack("<4d", struct.pack("<4Q", *bits))
            categories = r.read(out + 0x6C, "<2I")
            method = 10
            for axis in range(2):
                if 7 <= categories[axis] <= 9:
                    if kind == 2:
                        r.write(aux + 0xE10 + axis * 8, "<d", hist[axis])
                    r.write(
                        rows + categories[axis] * 16 + axis * 8, "<d", hist[axis + 2]
                    )
                    method = categories[axis]
            if kind == 1:
                run_border_history(r, 0x69CFD0, [obj + 0xD38, aux, 1], [])
            if not 7 <= method <= 9:
                r.write(obj + 0xE8, "<2I", 5, 5)
                return
            flags = r.read(obj + 0xB6E, "<3B")
            near_borders = [
                classify_border(
                    r,
                    obj,
                    a,
                    (get(aux + 0xE54 + a, "<B") + get(aux + 0xE60 + a, "<B") - 4) & 255,
                    1,
                )
                for a in range(2)
            ]
            result, updated = combine_position(
                4,
                r.read(0x56110, "<2d"),
                r.read(rows + method * 16, "<2d"),
                r.read(aux + 0xDF0, "<2d"),
                r.read(aux + 0xE10, "<2d"),
                get(aux + 0xE6C, "<I"),
                flags[:2],
                flags[2],
                near_borders,
            )
            r.write(rows + method * 16, "<2d", *updated)
            chosen = []
            for axis in range(2):
                category = categories[axis]
                if category > 9:
                    raise ValueError("ink history category outside rows")
                if 7 <= category <= 9:
                    r.write(rows + category * 16 + axis * 8, "<d", result[axis])
                chosen.append(get(rows + category * 16 + axis * 8, "<d"))
            r.write(aux + 0xDC0, "<4d", *chosen, *chosen)
        for axis in range(2):
            category = get(aux + 0xE4C + axis * 4, "<I")
            if get(obj + 0xE8 + axis * 4, "<I") == 4:
                result = 1
            elif not get(obj + 0x938 + axis, "<B"):
                result = 3 if category == 10 else category
                r.write(
                    obj + 0xC0 + axis * 4,
                    "<I",
                    (get(obj + 0xC0 + axis * 4, "<I") + 1) & 0xFFFFFFFF,
                )
                r.write(stored + axis, "<B", 1)
            elif not get(source + 0x2BA + axis, "<B"):
                r.write(obj + 0xE8 + axis * 4, "<I", 1)
                r.write(
                    obj + 0xC8 + axis * 4,
                    "<I",
                    (get(obj + 0xC8 + axis * 4, "<I") + 1) & 0xFFFFFFFF,
                )
                result = 3 if category == 10 else category
                if category == 5:
                    r.write(
                        rows + 80 + axis * 8, "<Q", get(aux + 0xDF0 + axis * 8, "<Q")
                    )
            elif category < 10 and (1 << category) & 0x390:
                result = category
            else:
                r.write(obj + 0xE8 + axis * 4, "<I", 4)
                r.write(
                    obj + 0xB0 + axis * 4,
                    "<I",
                    (get(obj + 0xB0 + axis * 4, "<I") + 1) & 0xFFFFFFFF,
                )
                result = 1
            r.write(out + 0x6C + axis * 4, "<I", result)
    for axis in range(2):
        category = get(out + 0x6C + axis * 4, "<I")
        if category in (1, 3, 4, 5, 6, 7, 8, 9):
            selected[axis] = get(rows + category * 16 + axis * 8, "<d")
    scales = r.read(get(obj + 0x108, "<Q") + 0x60, "<2f")
    for row in range(10):
        for axis in range(2):
            value = get(rows + row * 16 + axis * 8, "<d") * scales[axis] + 0.5
            number = (
                0
                if math.isnan(value)
                else max(-(1 << 63), min((1 << 63) - 1, int(value)))
                if math.isfinite(value)
                else (-(1 << 63) if value < 0 else (1 << 63) - 1)
            )
            r.write(out + row * 8 + axis * 4, "<I", number & 0xFFFFFFFF)
    if get(cfg + 0x4E1, "<B"):
        run_ls_transfer(r, 0x66FFD8, [obj, aux, source, out, stored])
    r.write(xptr, "<d", selected[0])
    r.write(yptr, "<d", selected[1])
    if -1.0 in selected:
        r.write(obj + 0xE8, "<2I", 5, 5)
    run_tilt_flow(r, programs, work, obj, source, aux, out, ringcenters, *selected)


def make_ink_flow(r):
    programs = {a: extract_program(r, a)[0] for a in ALL_SUPPORTED}
    scratch = r.alloc(0x1000)
    return lambda *args: run_ink_flow(r, programs, scratch, *args)


def install_reference_pen_ink_flow(r):
    run = make_ink_flow(r)
    stats = dict(calls=0, model_data="private vendor-derived compiled predictor data")

    def replace(uc, address, size, unused):
        run(*(uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(8)))
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x668290, end=0x668290)
    return stats
