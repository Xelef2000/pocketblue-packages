"""Private bridges for independent pressure and decoded-button state machines."""

from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_pressure import PressureSmoother
from pen_button_state import ButtonState
from pen_legacy_pulse import PulseSelector
from pen_legacy_buttons import analyze_button, combine_port, LegacyHysteresis

ENTRIES = {
    0x64A8CC: "pressure",
    0x687CB4: "button_state",
    0x691AAC: "pulse",
    0x691D40: "button_signal",
    0x691D78: "button_port",
    0x691EA8: "button_hysteresis",
}


def install_reference_pen_scalars(r):
    components = {name: dict(calls=0) for name in ENTRIES.values()}

    def replace(uc, address, size, unused):
        args = [uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(7)]
        obj = args[0]
        result = None
        if address == 0x64A8CC:
            cfg = r.read(obj, "<Q")[0]
            report = args[1]
            state = PressureSmoother(
                r.read(cfg + 0x2D0, "<f")[0], r.read(cfg + 0x2DC, "<H")[0]
            )
            state.previous = r.read(obj + 0x20, "<H")[0]
            pressure = state.update(
                r.read(report + 0x88, "<H")[0], r.read(report + 0xA8, "<I")[0]
            )
            r.write(obj + 0x20, "<H", state.previous)
            r.write(report + 0x88, "<H", pressure)
        elif address == 0x687CB4:
            state = ButtonState()
            state.state, state.pending, state.count = r.read(obj + 0xB8, "<IBB")
            result = state.update(args[1] & 0xFFFFFFFF)
            r.write(obj + 0xB8, "<IBB", state.state, state.pending, state.count)
        elif address == 0x691AAC:
            cfg = r.read(obj + 0x20, "<Q")[0]
            state = PulseSelector()
            state.count, state.enabled = r.read(obj + 0x28, "<BB")
            result, pulse, port = state.update(
                *(n & 0xFFFFFFFF for n in args[3:7]),
                r.read(cfg + 0xE0, "<I")[0],
                pulse=r.read(args[1], "<I")[0],
            )
            r.write(obj + 0x28, "<BB", state.count, state.enabled)
            r.write(args[1], "<I", pulse)
            r.write(args[2], "<I", port)
        elif address == 0x691D40:
            first, second = args[1:3]
            components16 = [((n + 32768) & 65535) - 32768 for n in args[3:7]]
            a, b = analyze_button(
                r.read(first, "<B")[0], r.read(second, "<B")[0], *components16
            )
            r.write(first, "<B", a)
            r.write(second, "<B", b)
        else:
            cfg = r.read(obj + 0x20, "<Q")[0]
            mapping = r.read(cfg + 0x24C, "<2B")
            port = r.read(args[1], "<I")[0]
            if address == 0x691D78:
                first, second = args[2:4]
                port, a, b = combine_port(
                    port,
                    r.read(obj + 0x30, "<I")[0],
                    r.read(first, "<B")[0],
                    r.read(second, "<B")[0],
                    *mapping,
                )
                r.write(args[1], "<I", port)
            else:
                first, second = args[3:5]
                state = LegacyHysteresis()
                state.count_zero, state.count_one, state.valid = r.read(
                    obj + 0x2A, "<BBB"
                )
                state.previous = r.read(obj + 0x30, "<I")[0]
                a, b = state.update(
                    port,
                    args[2] & 255,
                    r.read(first, "<B")[0],
                    r.read(second, "<B")[0],
                    *mapping,
                )
                r.write(
                    obj + 0x2A, "<BBB", state.count_zero, state.count_one, state.valid
                )
                r.write(obj + 0x30, "<I", state.previous)
            r.write(first, "<B", a)
            r.write(second, "<B", b)
        components[ENTRIES[address]]["calls"] += 1
        if result is not None:
            uc.reg_write(arm.UC_ARM64_REG_X0, int(result))
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in ENTRIES:
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return components
