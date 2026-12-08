"""Whole postprocessing orchestration over reconstructed stage implementations."""

from unicorn import UC_HOOK_CODE, arm64_const as arm
from reference_direct_interpolation import make_direct_interpolation
from reference_direct_smoothing import make_direct_smoothing, integer, i32
from reference_pen_digital_post_hook import run_digital_post
from reference_pen_zero_force_hook import run_zero_force
from pen_zero_force_input import prepare_zero_force
from reference_pen_track_input_hook import run_track_input
from pen_track_manager import TrackManager
from reference_pen_speed_hook import run_speed
from reference_pen_border_flow_hook import run_border
from reference_pen_suspension_hook import run_suspension
from reference_pen_report_manager_hook import run_report_manager
from reference_pen_post_resets_hook import run_post_reset
from reference_pen_smoothing_reset_hook import run_smoothing_reset
from pen_pressure import f32


def make_outer_post(r):
    interpolation, interpolation_stats = make_direct_interpolation(r)
    smoothing, smoothing_stats = make_direct_smoothing(r)
    stats = dict(
        calls=0, resets=0, interpolation=interpolation_stats, smoothing=smoothing_stats
    )
    track, current, pending, track_input, zero_input, speed_input = [
        r.alloc(n) for n in (16, 0xC8, 8, 0xB8, 0x28, 0xC0)
    ]
    get = lambda a, fmt="I": r.read(a, "<" + fmt)[0]
    put = lambda a, v, fmt="I": r.write(a, "<" + fmt, v)

    def copy(target, source, count):
        r.uc.mem_write(target, bytes(r.uc.mem_read(source, count)))

    def reset(obj):
        for offset, count in (
            (0x167D, 1),
            (0x16B8, 1),
            (0x16D2, 2),
            (0x1700, 1),
            (0x16CC, 4),
            (0x1658, 16),
            (0x1680, 21),
            (0x16C6, 4),
            (0x16EB, 21),
        ):
            r.uc.mem_write(obj + offset, bytes(count))
        put(obj + 0x16D0, 255, "B")
        track_obj = obj + 0x1048
        state = TrackManager(
            bytes(r.uc.mem_read(track_obj, 0x48)),
            bytes(r.uc.mem_read(get(track_obj + 8, "Q"), 0x30)),
        )
        state.reset()
        r.uc.mem_write(track_obj, bytes(state.data))
        run_post_reset(r, 0x5F724C, obj + 0x1090)
        interpolation(0x5EACA4, obj + 0x11A0, statistics=obj + 0x16EB)
        run_smoothing_reset(r, obj + 0x12C0)
        run_post_reset(r, 0x5F6FB4, obj + 0x1510)
        # Report-manager reset has no effects.
        for address, offset in (
            (0x687AE8, 0x1588),
            (0x64BAF8, 0xCB8),
            (0x65E884, 0xFB0),
        ):
            run_post_reset(r, address, obj + offset)
        stats["resets"] += 1

    def run(obj, output, source):
        for address, size in (
            (track, 16),
            (current, 0xC8),
            (pending, 8),
            (speed_input, 0xC0),
        ):
            r.uc.mem_write(address, bytes(size))
        cycle = get(source + 0x18)
        mode = get(source + 0xB0, "B")
        if get(obj + 0x16D8) != cycle:
            put(obj + 0x16D4, 1, "B")
            put(obj + 0x16D8, cycle)
        put(output + 0x123, 0, "H")
        prior = get(obj + 0x1678)
        if get(obj + 0x167C, "B") and cycle not in (prior, (prior + 1) & 0xFFFFFFFF):
            put(obj + 0x167C, 0, "B")
        if get(source + 0xEB, "B") or mode == 6:
            put(obj + 0x167C, 1, "B")
            put(obj + 0x1678, cycle)
        elif mode in (3, 4):
            if get(obj + 0x1658):
                run_digital_post(r, obj, source)
            copy(output + 0x12B, obj + 0x16EB, 21)
        else:
            delta = i32(get(source + 0xA4) - get(obj + 0x1670))
            if delta < 0:
                delta = i32(
                    delta + (0x1000000 if get(obj + 0x16EA, "B") == 1 else 0x10000)
                )
            elapsed = (get(obj + 0x1674) + delta) & 0xFFFFFFFF
            interval = integer(f32(get(source + 0x70, "f") * f32(6.5536e6)), 32, False)
            if interval < elapsed:
                elapsed = (elapsed - interval) & 0xFFFFFFFF
            put(obj + 0x1674, elapsed)
            copy(obj + 0x1670, source + 0xA4, 4)
            for axis in range(2):
                incoming = source + 8 + axis * 8
                prior = obj + 0x1698 + axis * 8
                chosen = (
                    prior
                    if get(obj + 0x1658) and get(prior, "Q") != get(incoming, "Q")
                    else incoming
                )
                copy(obj + 0x16A8 + axis * 8, chosen, 8)
                copy(prior, incoming, 8)
            r.uc.mem_write(
                zero_input,
                bytes(
                    prepare_zero_force(
                        bytes(r.uc.mem_read(source, 0x14C)),
                        get(r.symbol("g_IsPenPressureEnabled"), "B"),
                    )
                ),
            )
            run_zero_force(r, obj + 0xCB8, zero_input, output + 0x140)
            status = run_track_input(
                r, obj, source, output + 0x140, track, current, track_input
            )
            if status:
                reset(obj)
            else:
                for target, origin, count in (
                    (0, 0x18, 4),
                    (4, 0xB0, 1),
                    (8, 0xB4, 4),
                    (12, 0xA0, 4),
                    (16, 0xC4, 8),
                    (24, 0xD8, 4),
                    (28, 0x74, 2),
                    (44, 0x134, 1),
                    (48, 0x138, 4),
                    (52, 0x178, 1),
                    (56, 0xD0, 8),
                    (64, 0x168, 8),
                    (72, 0x170, 4),
                    (76, 0xE3, 1),
                    (80, 0xA4, 4),
                    (84, 0x20, 80),
                    (164, 0x78, 24),
                    (188, 0x70, 4),
                ):
                    copy(speed_input + target, source + origin, count)
                copy(speed_input + 32, output + 0x140, 6)
                copy(speed_input + 40, track, 4)
                run_speed(r, obj + 0xFB0, speed_input, output + 0x1CA)
                copy(obj + 0x1374, source + 0x124, 4)
                head = interpolation(
                    0x5EAE74,
                    obj + 0x11A0,
                    get(track + 8, "Q"),
                    get(source + 0x12C),
                    obj + 0x16A8,
                    obj + 0x16EB,
                )
                head = smoothing(obj + 0x12C0, head, output + 0x190)
                head = run_border(
                    r, obj + 0x1090, head, get(source + 0x130), obj + 0x16A8
                )
                head = run_suspension(r, obj + 0x1510, head, pending)
                run_report_manager(
                    r,
                    obj + 0x1528,
                    output,
                    head,
                    get(pending, "Q"),
                    current,
                    get(obj + 0x16B8, "B"),
                )
                if get(output + 0x123, "B") and get(obj + 0x16C0, "i") > 0:
                    copy(obj + 0x16C9, obj + 0x16C8, 1)
                    copy(obj + 0x16C8, output + 0x125, 1)
                copy(output + 0x12B, obj + 0x16EB, 21)
                category = get(track)
                if category == 0 and get(obj + 0x1658):
                    put(obj + 0x16EB, 1, "B")
                    put(output + 0x12B, 1, "B")
                    reset(obj)
                put(obj + 0x1658, category)
                if get(output + 0x190, "B"):
                    copy(obj + 0x1680, output + 0x191, 8)
        injected = get(r.symbol("g_dbgInjectedPenId"))
        if injected:
            put(obj + 0x1664, injected)
        copy(output + 0x118, obj + 0x1664, 8)
        put(output + 0x126, int(get(obj + 0x1664) != 0), "B")
        for target, origin, count in (
            (0x120, 0x16D0, 2),
            (0x127, 0x16CC, 4),
            (0x18E, 0x16D2, 2),
        ):
            copy(output + target, obj + origin, count)
        category = get(obj + 0x1658)
        put(output + 0x122, (2 if category == 5 else category) & 255, "B")
        stats["calls"] += 1

    return run, reset, stats


def install_reference_pen_outer_post(r):
    run, reset, stats = make_outer_post(r)

    def replace(uc, address, size, unused):
        obj = uc.reg_read(arm.UC_ARM64_REG_X0)
        if address == 0x5EEFB8:
            reset(obj)
        else:
            run(obj, uc.reg_read(arm.UC_ARM64_REG_X1), uc.reg_read(arm.UC_ARM64_REG_X2))
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in (0x5EF868, 0x5EEFB8):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats
