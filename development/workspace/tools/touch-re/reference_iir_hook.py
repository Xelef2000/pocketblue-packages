"""Explicit offline replacement of PositionIIR, including its alpha calculation."""

from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_position_alpha import AlphaConfig
from pen_position_iir import IIRConfig, PositionIIR


def run_reference_iir(runtime, smoother, report):
    cfg = runtime.read(smoother, "<Q")[0]
    speed = runtime.read(smoother + 0x10, "<Q")[0]
    stage = PositionIIR(
        IIRConfig(
            AlphaConfig(
                bool(runtime.read(cfg + 0x130, "<B")[0]),
                runtime.read(cfg + 0x170, "<f")[0],
                runtime.read(cfg + 0x128, "<f")[0],
            ),
            tuple(runtime.read(cfg + 0x298 + i * 12, "<ff") for i in range(4)),
            runtime.read(cfg + 0x2BC, "<f")[0],
            runtime.read(cfg + 0x2D4, "<f")[0],
            runtime.read(cfg + 0x2D8, "<f")[0],
            runtime.read(cfg + 0x2E2, "<B")[0],
            runtime.read(cfg + 0x2E4, "<f")[0],
        )
    )
    counter, active = runtime.read(smoother + 0xA0, "<BB")
    if counter > 20 or active > 1:
        raise ValueError("Unmodeled alpha guard state")
    stage.alpha.counter, stage.alpha.guard_active = counter, bool(active)
    stage.alpha.delta = runtime.read(smoother + 0x98, "<ff")
    stage.previous_regions = runtime.read(smoother + 0xA8, "<ii")
    stage.transition_remaining = runtime.read(smoother + 0xB0, "<B")[0]
    override = runtime.symbol("_ZN28HastaPostProcessingSmoothing12mCliIirAlphaE")
    edge, edge_enabled, normal, normal_enabled = runtime.read(override, "<fB3xfB")
    b4, b5 = runtime.read(report + 0xB4, "<BB")
    b9, ba = runtime.read(report + 0xB9, "<BB")
    result = stage.update(
        runtime.read(smoother + 0x18, "<ii"),
        runtime.read(report, "<ii"),
        runtime.read(smoother + 0xA4, "<I")[0],
        runtime.read(report + 0xA8, "<I")[0],
        category=runtime.read(report + 0xAC, "<B")[0],
        previous_mode=runtime.read(smoother + 0xB4, "<I")[0],
        regions=runtime.read(report + 0x8C, "<ii"),
        speeds=runtime.read(speed + 0x50, "<ff"),
        report_mode=runtime.read(report + 0xC0, "<I")[0],
        flag_b4=bool(b4),
        flag_b5=bool(b5),
        flag_b9=bool(b9),
        flag_ba=bool(ba),
        edge_override=edge if edge_enabled else None,
        normal_override=normal if normal_enabled else None,
    )
    runtime.write(smoother + 0xA0, "<BB", stage.alpha.counter, stage.alpha.guard_active)
    runtime.write(smoother + 0x98, "<ff", *stage.alpha.delta)
    runtime.write(
        smoother + 0xA8, "<iiB", *stage.previous_regions, stage.transition_remaining
    )
    return result


def install_reference_iir(runtime):
    state = {"calls": 0}

    def substitute(uc, address, size, unused):
        result = run_reference_iir(
            runtime, uc.reg_read(arm.UC_ARM64_REG_X0), uc.reg_read(arm.UC_ARM64_REG_X1)
        )
        runtime.write(uc.reg_read(arm.UC_ARM64_REG_X8), "<dd", *result)
        state["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    runtime.uc.hook_add(UC_HOOK_CODE, substitute, begin=0x64ADF0, end=0x64ADF0)
    return state
