"""Whole position orchestration over reconstructed ink and hover flows."""

from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_pressure import f32
from pen_tip_offset import TipOffset
from reference_pen_ink_flow_hook import make_ink_flow
from reference_pen_model_presence_hook import run_model_presence
from reference_pen_border_history_hook import run_border_history
from reference_pen_hover_com_hook import run_hover_com
from reference_pen_ant_convert_hook import run_ant_convert
from reference_pen_puc_hook import run_puc
from reference_pen_seam_com_hook import run_seam_com


def make_position_flow(r):
    ink = make_ink_flow(r)
    scratch = r.alloc(40)

    def run(obj, out, source):
        get = lambda p, fmt: r.read(p, fmt)[0]
        raw = get(source + 0x290, "<Q")
        r.write(scratch, "<5Q", 0, 0, 0, 0, 0)
        x, y, hx, hy, flag = (
            scratch,
            scratch + 8,
            scratch + 16,
            scratch + 20,
            scratch + 24,
        )
        r.write(obj + 0xE8, "<2I", 5, 5)
        r.write(obj + 0x9E0, "<2d", -1.0, -1.0)
        r.write(obj + 0xD30, "<B", 0)
        r.write(obj + 0xD2F, "<B", get(source + 0x2B5, "<B"))
        run_model_presence(r, 0x666BA4, obj, source)
        vendor = get(source + 0x2C8, "<B")
        index = (
            1
            if vendor in (8, 9, 0x29)
            else 2
            if vendor == 0x10
            else 3
            if vendor == 0x13
            else 0
        )
        r.write(obj + 8, "<I", index)
        r.write(obj + 0x1C, "<B", get(0x2A36E8 + index, "<B"))
        r.write(obj + 0x18, "<I", get(0x59530 + index * 4, "<I"))
        r.write(obj + 0x20, "<I", get(0x59D20 + index * 4, "<I"))
        r.write(obj + 0x10, "<Q", get(obj, "<Q") + index * 300 + 4)
        r.write(out + 0x50, "<2Q", 0xFFFFFFFFFFFFFFFF, 0xFFFFFFFFFFFFFFFF)
        r.write(out + 0x60, "<3I", 0xFFFFFFFF, 0, 0)
        r.write(out + 0x80, "<H", 0)
        r.write(out + 0x85, "<B", 0)
        r.write(out + 0x87, "<B", 0)
        r.write(out + 0x6C, "<2I", 10, 10)
        for target, start in (
            (0x168, 0x2CC),
            (0x120, 0x314),
            (0x1F8, 0x35C),
            (0x1B0, 0x3A4),
        ):
            r.uc.mem_write(obj + target, bytes(r.uc.mem_read(source + start, 0x48)))
        mode, phase = get(source + 0x2B0, "<B"), get(source + 0x2B8, "<B")
        if mode == 0:
            thresholds = (
                get(obj + 0x58, "<Q")
                + get(source + 0x2B7, "<B") * 8
                + (0x6C if get(obj + 0xDC, "<I") else 0x84)
            )
            first, second = r.read(thresholds, "<2I")
            active = int(
                phase == 2
                or (
                    first < get(source + 0x2C0, "<I")
                    and second < get(source + 0x2C4, "<I")
                )
            )
            r.write(obj + 0xD8, "<2I", active, active)
        if phase != 2:
            r.write(obj + 0x93C, "<B", 50)
        recontact = False
        if mode in (1, 2):
            if phase in (2, 3):
                recontact = bool(get(obj + 0xD20, "<B"))
                r.write(obj + 0xD20, "<B", 0)
            elif phase == 1:
                r.write(obj + 0xD20, "<B", 1)
            if (phase == 0 and get(obj + 0xB73, "<B")) or get(obj + 0xD20, "<B"):
                run_border_history(r, 0x69CE60, [obj + 0xD38], [])
            if recontact:
                r.write(obj + 0x938, "<H", 0)
                r.write(obj + 0x93C, "<B", 50)
                run_border_history(r, 0x69CE60, [obj + 0xD38], [])
        r.write(obj + 0xD4, "<I", get(get(source + 0x298, "<Q"), "<I"))
        run_puc(r, obj, source)
        cfg = get(obj + 0x110, "<Q")
        if mode in (1, 2):
            scenario = 1
            if get(obj + 0xD2F, "<B") and (
                get(cfg + 0x4E1, "<B")
                or not any(
                    get(source + 0x41 + a, "<B") and not get(source + 0x45 + a, "<B")
                    for a in range(2)
                )
            ):
                scenario = 2
            process = 1
        elif mode in (0, 5):
            scenario, process = 4, 0
        else:
            scenario, process = 5, 3
        r.write(obj + 0xE8, "<2I", scenario, scenario)
        r.write(obj + 0xF0, "<I", process)
        if not get(source + 0x3F0, "<B"):
            r.write(obj + 0xE8, "<2I", 5, 5)
            r.write(out + 0x74, "<2I", 6, 6)
            return
        if scenario == 5:
            r.write(out + 0x74, "<2I", 6, 6)
            return
        run_hover_com(r, obj, source, hx, hy, raw)
        hover = r.read(hx, "<2f")
        r.write(obj + 0x9F0, "<2d", *hover)
        if get(obj + 0xE8, "<I") == 6:
            r.write(out + 0x74, "<2I", 6, 6)
            return
        r.write(flag, "<B", 0)
        for axis in range(2):
            r.write(
                out + 0x58 + axis * 4,
                "<I",
                run_ant_convert(
                    r, obj, axis, 0, flag, get(source + 0x3EC + axis, "<B"), hover[axis]
                ),
            )
        r.write(out + 0x83, "<B", get(flag, "<B"))
        ink(
            obj,
            source,
            x,
            y,
            out,
            raw,
            get(source + 0x3EE, "<B"),
            get(source + 0x3EF, "<B"),
        )
        contact = get(obj + 0xE0, "<I")
        if (get(obj + 0xE4, "<I") != 1 and contact == 1 and get(obj + 0xD20, "<B")) or (
            recontact and (contact != 1 or get(obj + 0xE4, "<I") != 1)
        ):
            r.write(out + 0x84, "<B", 1)
            r.write(obj + 0xB30, "<5d", *([65535.0] * 5))
        r.write(obj + 0xE4, "<I", contact)
        r.write(obj + 0xB73, "<B", phase)
        if (
            (get(obj + 0xD8, "<I") == 1 and mode not in (1, 2))
            or (contact == 1 and mode in (1, 2))
            or phase in (2, 3)
        ):
            r.uc.mem_write(obj + 0x9F0, bytes(r.uc.mem_read(x, 16)))
        if get(obj + 0xE8, "<I") in (5, 6):
            r.write(out + 0x50, "<Q", 0xFFFFFFFFFFFFFFFF)
            if get(obj + 0xE8, "<I") == 6:
                r.write(out + 0x58, "<Q", 0xFFFFFFFFFFFFFFFF)
        else:
            r.write(
                out + 0x7C,
                "<I",
                contact if get(obj + 0xF0, "<I") == 1 else get(obj + 0xD8, "<I"),
            )
            if get(get(obj + 0x50, "<Q") + 0xCD, "<B"):
                ink_boundary = (phase in (2, 3) or contact == 1) and get(
                    obj + 0xE8, "<I"
                ) != 5
                if ink_boundary:
                    r.write(out + 0x80, "<B", 0)
                if not ink_boundary or not run_model_presence(r, 0x66AF80, obj, source):
                    offsets = r.read(
                        get(0xC2E398, "<Q") + (16 if ink_boundary else 0), "<4f"
                    )
                    bounds = r.read(obj + 0xD4, "<4B")
                    outside = any(
                        hover[a] < f32(bounds[a * 2] - offsets[a * 2])
                        or f32(bounds[a * 2 + 1] + offsets[a * 2 + 1]) < hover[a]
                        for a in range(2)
                    )
                    r.write(out + 0x80, "<B", int(outside))
            if get(obj + 0xE8, "<I") == 5:
                r.write(out + 0x50, "<Q", 0xFFFFFFFFFFFFFFFF)
            else:
                r.write(flag, "<B", get(obj + 0xD31, "<B"))
                for axis in range(2):
                    r.write(
                        out + 0x50 + axis * 4,
                        "<I",
                        run_ant_convert(
                            r,
                            obj,
                            axis,
                            0,
                            flag,
                            get(source + 0x3EC + axis, "<B"),
                            get(x + axis * 8, "<d"),
                        ),
                    )
                r.write(out + 0x82, "<B", get(flag, "<B"))
                if get(get(obj + 0x118, "<Q") + 0x34, "<B"):
                    run_seam_com(r, obj, out, source)
                if get(out + 0x81, "<B") and get(out + 0x7C, "<I") == 1:
                    r.write(obj + 0xB71, "<B", 1)
                    r.write(obj + 0x93A, "<B", 0)
                    r.write(obj + 0x93C, "<B", min(50, get(obj + 0x93C, "<B") + 1))
                counter = get(obj + 0x93A, "<B")
                correction = (
                    counter >= 100
                    or not get(obj + 0xB71, "<B")
                    or get(cfg + 0x4E0, "<B")
                    or get(obj + 0x93C, "<B") < 50
                    or (not get(out + 0x81, "<B") and (recontact or phase == 1))
                )
                if correction:
                    ring, tip = r.read(obj + 0x9E0, "<2d"), r.read(obj + 0x9F0, "<2d")
                    if (
                        mode in (1, 2)
                        and get(obj + 0xD2F, "<B")
                        and -1.0 not in ring + tip
                        and (not get(out + 0x81, "<B") or get(cfg + 0x4E0, "<B"))
                        and get(out + 0x60, "<h") != -1
                        and not get(out + 0x82, "<B")
                    ):
                        coefficients = get(obj + 0x10, "<Q")
                        geometry = get(obj + 0x108, "<Q")
                        old = r.read(obj + 0xB30, "<5dI")
                        stage = TipOffset(list(old[:5]), old[5], get(obj + 0x93C, "<B"))
                        result = stage.update(
                            ring,
                            tip,
                            *r.read(out + 0x60, "<2H"),
                            get(source, "<I"),
                            bool(get(out + 0x81, "<B")),
                            (
                                *r.read(coefficients + 0x50, "<3f"),
                                *r.read(coefficients + 0x60, "<2f"),
                            ),
                            *r.read(cfg + 0x4D4, "<3f"),
                            r.read(geometry + 0x60, "<2f"),
                        )
                        r.write(
                            obj + 0xB30, "<5dI", *stage.history, stage.previous_counter
                        )
                        r.write(obj + 0x93C, "<B", stage.entry_field)
                        r.write(out + 0x64, "<2i", *result[:2])
                        r.write(out + 0x81, "<B", result[2])
                elif mode in (1, 2) and get(obj + 0xD2F, "<B"):
                    r.write(obj + 0x93A, "<B", (counter + 1) & 255)
        states = r.read(obj + 0xE8, "<2I")
        r.write(out + 0x74, "<2I", *states)
        for axis, state in enumerate(states):
            if state > 6:
                raise ValueError("position scenario outside diagnostic counters")
            pointer = obj + (0x68 if axis == 0 else 0x84) + state * 4
            r.write(pointer, "<I", (get(pointer, "<I") + 1) & 0xFFFFFFFF)

    return run


def install_reference_pen_position_flow(r):
    run = make_position_flow(r)
    stats = dict(calls=0, model_data="private vendor-derived compiled predictor data")

    def replace(uc, address, size, unused):
        run(*(uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(3)))
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x663F50, end=0x663F50)
    return stats
