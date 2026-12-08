"""Bounded pressure-entry history, including observed linear expiry scanning."""

import struct


class PressureEntryHistory:
    def __init__(self, data):
        if len(data) != 0x50:
            raise ValueError("Pressure history requires 0x50 ABI bytes")
        self.data = bytearray(data)

    def get(self, off, fmt):
        return struct.unpack_from("<" + fmt, self.data, off)[0]

    def put(self, off, fmt, value):
        struct.pack_into(
            "<" + fmt, self.data, off, value & ((1 << (struct.calcsize(fmt) * 8)) - 1)
        )

    def validate(self):
        if (
            self.get(0x28, "Q") >= 5
            or self.get(0x30, "Q") >= 5
            or self.get(0x38, "Q") > 5
        ):
            raise ValueError("Invalid bounded pressure history")

    def reset(self):
        self.data[0x28:0x46] = bytes(0x1E)
        self.put(0x48, "I", 0xFFFFFFFF)

    def average(self):
        count = self.get(0x38, "Q")
        if count:
            value = int(self.get(0x40, "I") * 0.85 / count)
            self.put(0x44, "H", min(value, 0x7FFFFFFF))
            self.put(0x48, "I", self.get(self.get(0x30, "Q") * 8, "I") + 330)
        else:
            self.put(0x40, "I", 0)
            self.put(0x48, "I", 0xFFFFFFFF)

    def add(self, pressure, cycle):
        self.validate()
        head = self.get(0x28, "Q")
        count = self.get(0x38, "Q")
        if count < 5:
            self.put(0x38, "Q", count + 1)
        else:
            self.put(0x40, "I", self.get(0x40, "I") - self.get(head * 8 + 4, "H"))
            self.put(0x30, "Q", (self.get(0x30, "Q") + 1) % 5)
        self.put(head * 8, "I", cycle)
        self.put(head * 8 + 4, "H", pressure)
        self.put(0x28, "Q", (head + 1) % 5)
        self.put(0x40, "I", self.get(0x40, "I") + pressure)
        self.average()

    def remove_old(self, cycle):
        self.validate()
        count, tail = self.get(0x38, "Q"), self.get(0x30, "Q")
        if self.get(0x48, "I") > cycle or not count:
            return
        removed = 0
        # Native advances linearly, without modulo, across the backing ABI.
        # Maximum accessed offset is 0x44: all reads remain inside this object.
        for index in range(tail, tail + count):
            if (self.get(index * 8, "I") + 330) & 0xFFFFFFFF <= cycle:
                removed += 1
                self.put(0x40, "I", self.get(0x40, "I") - self.get(index * 8 + 4, "H"))
        if removed:
            self.put(0x30, "Q", (tail + removed) % 5)
            self.put(0x38, "Q", count - removed)
            self.average()

    def output(self, cycle):
        self.remove_old(cycle)
        valid = self.get(0x38, "Q") > 1
        return valid, self.get(0x44, "H") if valid else 0
