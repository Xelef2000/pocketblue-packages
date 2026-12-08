"""Explicit independent position, correction, angle and interpolation stages.

The surrounding flow (including inline pressure, triangle logic and report-list
management) still runs stock. Interpolation math and mode transitions are replaced.
Private oracle-only state bridge, not a deployable Android or Linux driver.
"""

from collections import deque
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_position_correction import OffsetCorrection, JitterRestrictor
from pen_angle_smoothing import AngleSmoother
from reference_position_hook import install_reference_position
from pen_interpolation import interpolate
from pen_interpolation_state import InterpolationState


def make_reference_postprocess(runtime):
    state = {
        "calls": 0,
        "offset_calls": 0,
        "jitter_calls": 0,
        "angle_calls": 0,
        "interpolation_calls": 0,
        "interpolation_state_calls": 0,
    }

    def run(address, smoother, report, *, memory=0, track_state=0, threshold=0,
            noisy_mode=0, current=0):
        uc = runtime.uc
        if address == 0x5EBA8C:
            previous, mode, stamp = runtime.read(smoother + 0x100, '<iiq')
            stage = InterpolationState(mode, previous, stamp)
            clear = stage.update(
                valid=bool(runtime.read(report + 0xb6, '<B')[0]),
                pair=runtime.read(report + 0x84, '<hh'),
                category=runtime.read(report + 0xa8, '<I')[0],
                report_state=runtime.read(report + 0xa0, '<I')[0],
                prior_category=runtime.read(smoother + 0xa0, '<I')[0],
                noisy_mode=noisy_mode,
                report_mode=runtime.read(report + 0x94, '<I')[0],
                hold=bool(runtime.read(report + 0xbc, '<B')[0]),
                clock=runtime.callbacks['_ZNSt3__16chrono12steady_clock3nowEv'])
            runtime.write(smoother + 0x100, '<iiq', stage.previous_mode, stage.mode, stage.timestamp_ns)
            if clear:
                for offset in (0xb2, 0xba):
                    uc.mem_write(smoother + offset, b'\xff' * 6)
            state['interpolation_state_calls'] += 1
        elif address == 0x5EC75C:
            previous = (*runtime.read(smoother + 0x20, '<ii'),
                        runtime.read(smoother + 0x2c, '<f')[0])
            origin = (*runtime.read(smoother + 0x34, '<ii'),
                      runtime.read(smoother + 0x40, '<f')[0])
            new = (*runtime.read(current, '<ii'), runtime.read(current + 0xc, '<f')[0])
            counters = tuple(runtime.read(p, '<B')[0] for p in
                             (smoother + 0x3c, smoother + 0x28, current + 8, report + 8))
            x, y, pressure = interpolate(previous, origin, new, counters)
            runtime.write(report, '<ii', x, y)
            runtime.write(report + 0xc, '<fB', pressure, 1)
            runtime.write(report + 0xad, '<B', runtime.read(report + 0xad, '<B')[0] | 1)
            for offset, length in ((0x8c, 8), (0xb4, 2), (0xac, 1)):
                uc.mem_write(report + offset, bytes(uc.mem_read(current + offset, length)))
            state['interpolation_calls'] += 1
        elif address == 0x64A6EC:
            stage = AngleSmoother()
            stage.remaining = runtime.read(memory, "<H")[0]
            stage.previous_unwrapped = runtime.read(memory + 8, "<d")[0]
            stage.previous_output = runtime.read(memory + 0x28, "<H")[0]
            begin, end, capacity = runtime.read(memory + 0x10, "<QQQ")
            if (
                not begin <= end <= capacity
                or (end - begin) % 16
                or end - begin > 79 * 16
            ):
                raise ValueError("Invalid angle history layout")
            entries = [runtime.read(p, "<di") for p in range(begin, end, 16)]
            if sorted(age for _, age in entries) != list(range(len(entries))):
                raise ValueError("Unmodeled angle-history ages")
            stage.history = deque(
                (v for v, age in sorted(entries, key=lambda pair: -pair[1])), maxlen=79
            )
            result = stage.update(
                runtime.read(report, "<H")[0],
                track_state,
                threshold & 65535,
            )
            if capacity - begin < len(stage.history) * 16:
                begin = runtime.alloc(79 * 16)
                capacity = begin + 79 * 16
            entries = sorted(
                ((v, len(stage.history) - 1 - i) for i, v in enumerate(stage.history)),
                key=lambda pair: pair[0],
            )
            for i, (v, age) in enumerate(entries):
                runtime.write(begin + 16 * i, "<di4x", v, age)
            runtime.write(
                memory + 0x10, "<QQQ", begin, begin + len(entries) * 16, capacity
            )
            runtime.write(memory, "<H", stage.remaining)
            runtime.write(memory + 8, "<d", stage.previous_unwrapped)
            runtime.write(memory + 0x28, "<H", stage.previous_output)
            runtime.write(report, "<H", result)
            state["angle_calls"] += 1
        else:
            cfg = runtime.read(smoother, "<Q")[0]
            if address == 0x64A600:
                stage = OffsetCorrection(runtime.read(cfg + 0x2CC, "<f")[0])
                stage.offset = runtime.read(smoother + 0x24, "<ff")
                stage.valid = bool(runtime.read(smoother + 0x2C, "<B")[0])
                stage.pending_reset = bool(runtime.read(smoother + 0xB8, "<B")[0])
                enabled, hold, b8 = runtime.read(report + 0xB6, "<BBB")
                result = stage.update(
                    runtime.read(report, "<ii"),
                    runtime.read(report + 0x24, "<ii"),
                    runtime.read(report + 0xA8, "<I")[0],
                    enabled=bool(enabled),
                    hold=bool(hold),
                    flag_b8=bool(b8),
                    field_b0=runtime.read(report + 0xB0, "<I")[0],
                )
                runtime.write(smoother + 0x24, "<ffB", *stage.offset, stage.valid)
                runtime.write(smoother + 0xB8, "<B", stage.pending_reset)
                state["offset_calls"] += 1
            else:
                limit = runtime.symbol(
                    "_ZN28HastaPostProcessingSmoothing29mJitterRestrictorCounterLimitE"
                )
                stage = JitterRestrictor(
                    tuple(
                        runtime.read(cfg + 0x294 + i * 12, "<I")[0] for i in range(4)
                    ),
                    runtime.read(limit, "<I")[0],
                )
                x, y, cx, cy, stage.count, active = runtime.read(
                    smoother + 0x238, "<iiiiIB"
                )
                stage.anchor, stage.candidate, stage.active = (
                    (x, y),
                    (cx, cy),
                    bool(active),
                )
                result, remaining = stage.update(
                    runtime.read(report, "<ii"),
                    runtime.read(smoother + 0xA4, "<I")[0],
                    runtime.read(report + 0xA8, "<I")[0],
                    runtime.read(report + 0xAC, "<B")[0],
                    runtime.read(smoother + 0xB0, "<B")[0],
                )
                runtime.write(
                    smoother + 0x238,
                    "<iiiiIB",
                    *stage.anchor,
                    *stage.candidate,
                    stage.count,
                    stage.active,
                )
                runtime.write(smoother + 0xB0, "<B", remaining)
                runtime.write(report + 0xBD, "<B", stage.active)
                state["jitter_calls"] += 1
            runtime.write(report, "<ii", *result)
        state["calls"] += 1

    return run, state


def install_reference_postprocess(runtime, *, include_interpolation=True):
    run, state = make_reference_postprocess(runtime)
    state['position'] = install_reference_position(runtime)
    def substitute(uc, address, size, unused):
        run(address, uc.reg_read(arm.UC_ARM64_REG_X0), uc.reg_read(arm.UC_ARM64_REG_X1),
            memory=uc.reg_read(arm.UC_ARM64_REG_X2), current=uc.reg_read(arm.UC_ARM64_REG_X2),
            noisy_mode=uc.reg_read(arm.UC_ARM64_REG_W2), track_state=uc.reg_read(arm.UC_ARM64_REG_W4),
            threshold=uc.reg_read(arm.UC_ARM64_REG_W5))
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
    addresses = (0x64A600, 0x64A090, 0x64A6EC)
    if include_interpolation:addresses += (0x5EC75C, 0x5EBA8C)
    for address in addresses:
        runtime.uc.hook_add(UC_HOOK_CODE, substitute, begin=address, end=address)
    return state
