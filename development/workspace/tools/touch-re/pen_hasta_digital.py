"""Owned Hasta digital message assembly, integrity and retained identity state."""

import struct
from pen_button_state import ButtonState
from pen_hasta_bits import reset_aggregation, increment, parse_bits, hamming, crc4


class HastaDigital:
    def __init__(self, data, thresholds):
        self.data = bytearray(data)
        self.thresholds = thresholds
        if len(self.data) != 0xD0:
            raise ValueError("Invalid Hasta state size")

    def get(self, offset):
        return struct.unpack_from("<I", self.data, offset)[0]

    def put(self, offset, value):
        struct.pack_into("<I", self.data, offset, value & 0xFFFFFFFF)

    def button(self, signal):
        machine = ButtonState()
        machine.state, machine.pending, machine.count = (
            self.get(0xB8),
            bool(self.data[0xBC]),
            self.data[0xBD],
        )
        result = machine.update(signal)
        self.put(0xB8, machine.state)
        self.data[0xBC], self.data[0xBD] = int(machine.pending), machine.count
        return result

    def no_detection(self, output):
        output = bytearray(output)
        struct.pack_into("<I", output, 8, self.button(3))
        output[0:4] = bytes(4)
        output[16:20] = bytes(4)
        output[12:14] = b"\0\1"
        output[4] = 255
        output[20:22] = bytes(2)
        return output

    def pen_id(self, kind, cycle, output):
        data = self.data
        if kind > 1:
            return False
        if kind == 0:
            if data[0xA7]:
                reset_aggregation(data)
                return False
            data[0xA7] = 1
            data[0xB0] = data[0xA8]
        count = data[0xA8]
        if count >= 6:
            raise ValueError("Invalid pen identity aggregation count")
        if count and (self.get(0xAC) + 1) & 0xFFFFFFFF != cycle:
            reset_aggregation(data)
            return False
        self.put(0xAC, cycle)
        data[0x28 + count * 6 : 0x2E + count * 6] = data[0x9C:0xA2]
        data[0xA8] = count + 1
        if count == 5:
            if not data[0xA7]:
                reset_aggregation(data)
                return False
            start = data[0xB0] * 6
            if start >= 36:
                raise ValueError("Invalid pen identity start index")
            bits = data[0x28 + start : 0x4C] + data[0x28 : 0x28 + start]
            if crc4(bits):
                value = 0
                for bit in bits[4:]:
                    value = (value << 1) | bool(bit)
                struct.pack_into("<I", output, 0, value)
                output[20] = 1
                increment(data, 0x10)
            else:
                increment(data, 0x1C)
            reset_aggregation(data)
        output[12] = data[0xA5]
        return True

    def local_id(self, kind, cycle):
        delta = (cycle - self.get(0xC8)) & 0xFFFFFFFF
        self.put(0xC8, cycle)
        return int(delta > 5), self.data[0x9D] | self.data[0x9C] << 1 | (kind & 1) << 2

    def status(self, previous):
        data = self.data
        kind = data[0x9E] | data[0x9C] << 2 | data[0x9D] << 1
        if kind == 1:
            value = data[0xA1] | data[0x9F] << 2 | data[0xA0] << 1
            return True, value or 4
        return kind == 7, previous

    def buttons(self, output):
        output[12] = self.data[0xA5]
        value = self.data[0x9D] | self.data[0x9C] << 1
        return 0 if value == 1 else 1 if value == 0 else 3

    def run(self, output, bits, powers, count, mode, valid, cycle):
        data = self.data
        output = bytearray(output)
        output[0:4] = bytes(4)
        output[12] = 0
        struct.pack_into("<I", output, 8, 1)
        output[16:20] = bytes(4)
        output[4] = 255
        output[20:23] = bytes(3)
        output[13] = int(mode != 6)
        if mode == 6:
            data[0xB1] = 0
        signal = 3
        if not valid:
            reset_aggregation(data)
            data[0x4C:0x5C] = bytes(16)
            increment(data, 0x14)
        elif mode not in (6, 7):
            return output
        else:
            if count > 8 or count < 0 or len(bits) < count or len(powers) < count:
                raise ValueError("Unbounded Hasta input span")
            half = count // 2
            for bank, base in enumerate((12, 4) if mode == 6 else (8, 0)):
                for index in range(half):
                    target = base + half - index - 1
                    data[0x4C + target] = bits[bank * half + index]
                    struct.pack_into(
                        "<i", data, 0x5C + target * 4, powers[bank * half + index]
                    )
            data[0xB1] |= 1 if mode == 6 else 2
            if data[0xB1] != 3:
                return output
            data[0xB1] = 0
            kind = parse_bits(data, self.thresholds)
            corrupt_high = 0
            valid_word = False
            if data[0xB3] <= 3:
                valid_word, corrupt_high = hamming(
                    data, (15, 0, 1, 3, 7, 2, 4, 5, 6, 8, 9, 10, 11, 12, 13, 14)
                )
            if not valid_word:
                reset_aggregation(data)
                increment(data, 0x20)
                if corrupt_high or data[0xB4]:
                    increment(data, 0x24)
                elif kind == 6:
                    signal = self.buttons(output)
                elif kind < 2:
                    signal = 2
                elif kind in (4, 5):
                    output[22], output[4] = self.local_id(kind, cycle)
            elif kind in (0, 1):
                if self.pen_id(kind, cycle, output):
                    output[21] = 1
                    signal = 2
            elif kind == 2:
                valid_status, status = self.status(0)
                struct.pack_into("<I", output, 16, status)
            elif kind in (4, 5):
                output[22], output[4] = self.local_id(kind, cycle)
            elif kind == 6:
                signal = self.buttons(output)
        struct.pack_into("<I", output, 8, self.button(signal))
        return output
