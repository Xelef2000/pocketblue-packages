"""Owned complete smoothing loop using independent filter/correction stages.

Private scalar ABI adapter; no nested native algorithm execution. Matrix/filter
state remains owned by the reference position stage, not native Eigen objects.
"""

import math
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_pressure import PressureSmoother, f32
from reference_position_hook import make_reference_position
from reference_postprocess_hook import make_reference_postprocess


def integer(value, bits, signed=True):
    if math.isnan(value):
        return 0
    low = -(1 << (bits - 1)) if signed else 0
    high = (1 << (bits - int(signed))) - 1
    return (
        min(high, max(low, int(value)))
        if math.isfinite(value)
        else (low if value < 0 else high)
    )


def i32(value):
    return ((value + 2**31) % 2**32) - 2**31


def divide(a, b):
    if b:
        return a / b
    if a == 0 or math.isnan(a):
        return float("nan")
    return math.copysign(float("inf"), a * math.copysign(1.0, b))


def install_reference_smoothing_flow(r):
    position, position_stats = make_reference_position(r)
    postprocess, postprocess_stats = make_reference_postprocess(r)
    stats = dict(
        calls=0,
        reports=0,
        pressure_calls=0,
        position=position_stats,
        postprocess=postprocess_stats,
    )
    cli = r.symbol("_ZN28HastaPostProcessingSmoothing27mCliPenPositionOffsetConfigE")

    def replace(uc, address, size, unused):
        obj, head, out = [
            uc.reg_read(reg)
            for reg in (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1, arm.UC_ARM64_REG_X2)
        ]
        cfg = r.read(obj, "<Q")[0]
        first_category = r.read(head + 0xA8, "<I")[0] if head else 0
        report = head
        seen = set()
        while report:
            if report in seen or len(seen) >= 4096:
                raise ValueError("Invalid smoothing report chain")
            seen.add(report)
            count = r.read(obj + 0x200, "<i")[0]
            if first_category < 2:
                if count:
                    r.write(out + 0x29, "<iB", count, 1)
                count = 0
            else:
                count = i32(count + 1)
            r.write(obj + 0x200, "<i", count)
            category = r.read(report + 0xA8, "<I")[0]
            if category:
                original = bytes(uc.mem_read(report, 8))
                filtered = position(obj, report, out)
                xy = tuple(
                    i32(integer(v + 0.5, 64, False) & 0xFFFFFFFF) for v in filtered
                )
                r.write(report, "<2i", *xy)
                r.write(obj + 0xA8, "<2i", *r.read(report + 0x8C, "<2i"))
                counter = r.read(report + 8, "<B")[0]
                dt = (counter - r.read(obj + 0xB1, "<B")[0]) & 255
                history_count = r.read(obj + 0x230, "<Q")[0]
                previous = r.read(obj + 0x220, "<2d")
                if history_count >= 2:
                    older = r.read(obj + 0x210, "<2d")
                    a, b = (previous[i] - older[i] for i in range(2))
                    c, d = (filtered[i] - previous[i] for i in range(2))
                    cosine = divide(
                        c * a + d * b, math.sqrt((c * c + d * d) * (a * a + b * b))
                    )
                    r.write(out + 9, "<dB", cosine, 1)
                r.write(obj + 0x210, "<4d", *previous, *filtered)
                r.write(obj + 0x230, "<Q", (history_count + 1) & (2**64 - 1))
                prior = r.read(obj + 0x18, "<2i")
                velocity = tuple(
                    f32(divide(f32(i32(v - p)), f32(dt))) for v, p in zip(xy, prior)
                )
                r.write(obj + 0x30, "<2f", *velocity)
                r.write(obj + 0x18, "<2i", *xy)
                postprocess(0x64A600, obj, report)
                postprocess(0x64A090, obj, report)
                r.write(obj + 0xB1, "<B", counter)
                uc.mem_write(report + 0x2C, original)
                for axis in range(2):
                    postprocess(
                        0x64A6EC,
                        obj,
                        report + 0x84 + axis * 2,
                        memory=obj + 0x38 + axis * 0x30,
                        track_state=category,
                        threshold=r.read(cfg + 0x2DE + axis * 2, "<H")[0],
                    )
                if r.read(report + 0x84, "<H")[0] == 65535:
                    r.write(report + 0x86, "<H", 65535)
                pressure = PressureSmoother(
                    r.read(cfg + 0x2D0, "<f")[0], r.read(cfg + 0x2DC, "<H")[0]
                )
                pressure.previous = r.read(obj + 0x20, "<H")[0]
                value = pressure.update(r.read(report + 0x88, "<H")[0], category)
                r.write(obj + 0x20, "<H", pressure.previous)
                r.write(report + 0x88, "<H", value)
                stats["pressure_calls"] += 1
                r.write(
                    report,
                    "<2i",
                    *(
                        i32(v + p)
                        for v, p in zip(r.read(report, "<2i"), r.read(cli, "<2i"))
                    ),
                )
            r.write(obj + 0xA4, "<I", category)
            stats["reports"] += 1
            report = r.read(report + 0x18, "<Q")[0]
        r.write(
            out + 1,
            "<2i",
            integer(r.read(obj + 0x24, "<f")[0], 32),
            integer(r.read(obj + 0x28, "<f")[0], 32),
        )
        r.write(out, "<B", r.read(obj + 0x2C, "<B")[0])
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_X0, head)
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x64A19C, end=0x64A19C)
    return stats
