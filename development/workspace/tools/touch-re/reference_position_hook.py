"""Offline replacement of RunPositionFilter with independent bounded stages.

State belongs to this experiment. Do not combine with stock Kalman calls after
installing this hook; its native matrix objects intentionally remain unused.
"""

from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_filter_selector import FilterSelector
from pen_position_kalman import PositionKalman
from reference_iir_hook import run_reference_iir


def make_reference_position(runtime):
    state = {"calls": 0, "iir_calls": 0, "kalman_calls": 0, "kalman_resets": 0}
    filters = {}

    def run(smoother, report, auxiliary):
        selector = FilterSelector()
        selector.mode, selector.remaining = runtime.read(smoother + 0x204, "<II")
        speed = runtime.read(smoother + 0x10, "<Q")[0]

        def initialize():
            filters[smoother] = PositionKalman()
            state["kalman_resets"] += 1

        def iir():
            state["iir_calls"] += 1
            return run_reference_iir(runtime, smoother, report)

        def kalman():
            if smoother not in filters:
                raise ValueError(
                    "Reference Kalman entered without observed initialization"
                )
            state["kalman_calls"] += 1
            result, instantaneous = filters[smoother].update(
                runtime.read(report, "<ii"),
                runtime.read(report + 8, "<B")[0],
                runtime.read(report + 12, "<f")[0],
            )
            if instantaneous is not None:
                runtime.write(auxiliary + 0x19, "<dB", instantaneous, 1)
            return result

        result = selector.update(
            runtime.read(smoother + 0xA4, "<I")[0],
            runtime.read(report + 0xA8, "<I")[0],
            runtime.read(report + 0x8C, "<ii"),
            runtime.read(speed + 0x50, "<ff"),
            runtime.read(report + 0xC0, "<I")[0],
            iir=iir,
            kalman=kalman,
            initialize_kalman=initialize,
        )
        runtime.write(smoother + 0x204, "<II", selector.mode, selector.remaining)
        state['calls'] += 1
        return result

    return run, state


def install_reference_position(runtime):
    run, state = make_reference_position(runtime)
    def substitute(uc, address, size, unused):
        result = run(*(uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_X0,
            arm.UC_ARM64_REG_X1, arm.UC_ARM64_REG_X2)))
        runtime.write(uc.reg_read(arm.UC_ARM64_REG_X8), '<2d', *result)
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
    runtime.uc.hook_add(UC_HOOK_CODE, substitute, begin=0x64B1A4, end=0x64B1A4)
    return state
