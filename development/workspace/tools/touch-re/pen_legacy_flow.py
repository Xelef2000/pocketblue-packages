"""Owned legacy digital decoding from magnitude and signed signal samples."""

import struct
from pen_legacy_pulse import PulseSelector
from pen_legacy_buttons import analyze_button, combine_port, LegacyHysteresis
from pen_legacy_data import add_bit, parse_data


class LegacyDigital:
    def __init__(self, data):
        self.data = bytearray(data)

    def reset(self):
        self.data[:8] = bytes(8)
        self.data[0x28:0x2D] = bytes(5)
        self.data[0x30:0x34] = bytes(4)

    def update(self, output, mode, magnitudes, signals, threshold, mappings):
        output = bytearray(output)
        pulse_state = PulseSelector()
        pulse_state.count, pulse_state.enabled = struct.unpack_from(
            "<BB", self.data, 0x28
        )
        found, pulse, port = pulse_state.update(*magnitudes, threshold)
        struct.pack_into("<BB", self.data, 0x28, pulse_state.count, pulse_state.enabled)
        if not found:
            return output
        history = LegacyHysteresis()
        history.count_zero, history.count_one, history.valid = struct.unpack_from(
            "<BBB", self.data, 0x2A
        )
        history.previous = struct.unpack_from("<I", self.data, 0x30)[0]
        first = second = 0
        if pulse == 1:
            first, second = analyze_button(0, 0, *signals)
            port, first, second = combine_port(
                port, history.previous, first, second, *mappings
            )
        first, second = history.update(port, mode, first, second, *mappings)
        struct.pack_into(
            "<BBB",
            self.data,
            0x2A,
            history.count_zero,
            history.count_one,
            history.valid,
        )
        struct.pack_into("<I", self.data, 0x30, history.previous)
        identity = battery = 0
        if pulse != 1 and history.previous == 0:
            word, count = struct.unpack_from("<2H", self.data, 8)
            valid, word, count = add_bit(word, count, pulse)
            struct.pack_into("<2H", self.data, 8, word, count)
            if valid and count == 14:
                self.data = parse_data(self.data)
            if self.data[0xE] & 1:
                battery = 1 if struct.unpack_from("<H", self.data, 0xC)[0] else 2
                self.data[0xE:0x10] = bytes(2)
            if struct.unpack_from("<I", self.data, 4)[0] == 0x7FF:
                identity = struct.unpack_from("<I", self.data)[0]
                self.data[:8] = bytes(8)
        struct.pack_into("<2I2B", output, 0, identity, battery, first, second)
        struct.pack_into("<I", output, 12, history.previous)
        return output
