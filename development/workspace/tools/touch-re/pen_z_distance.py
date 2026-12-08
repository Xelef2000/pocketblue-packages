"""Owned zero-force distance history and contact hysteresis."""

import math
import struct
from pen_pressure import f32

MAX_FLOAT = struct.unpack("<f", bytes.fromhex("ffff7f7f"))[0]


def sigmoid(value):
    try:
        exponential = math.exp(-value)
        exponential = f32(exponential) if exponential <= MAX_FLOAT else math.inf
    except OverflowError:
        exponential = math.inf
    return f32(1.0 / f32(exponential + 1.0))


def limited(value, radius):
    result = sigmoid(f32(f32(value * 2.0) / radius))
    return f32(f32(f32(result + result) - 1.0) * radius)


def threshold(value, low, high, previous):
    if high < value and previous:
        return previous ^ 1
    if low <= value or previous:
        return previous
    return previous ^ 1


class ZDistance:
    def __init__(self, data, cfg, decay, gain):
        self.data, self.cfg = bytearray(data), bytes(cfg)
        self.decay, self.gain = decay, gain
        self.average_update = None
        if len(data) != 0x1F0 or len(cfg) < 0x18:
            raise ValueError("Invalid distance state size")

    def get(self, off, fmt="f"):
        return struct.unpack_from("<" + fmt, self.data, off)[0]

    def put(self, off, value, fmt="f"):
        struct.pack_into("<" + fmt, self.data, off, value)

    def config(self, off):
        return struct.unpack_from("<f", self.cfg, off)[0]

    def reset(self):
        self.put(0x14, MAX_FLOAT)
        self.put(0x10, 0, "B")

    def reset_pen(self):
        self.data[0x1B8:0x1D8] = bytes(32)
        self.put(0x1C, 0.0)
        self.put(0x10, 0, "B")
        self.data[0x20:0x23] = b"\1\1\1"

    def add(self, value):
        count, index = self.get(0x1B8, "Q"), self.get(0x1C0, "Q")
        if count > 100 or index >= 100:
            raise ValueError("Invalid bounded distance history")
        total, squares = self.get(0x1C8), self.get(0x1CC)
        if count < 100:
            self.put(0x1B8, count + 1, "Q")
        else:
            old = self.get(0x24 + index * 4)
            total = f32(total - old)
            squares = f32(squares - f32(old * old))
        self.put(0x24 + index * 4, value)
        self.put(0x1C0, (index + 1) % 100, "Q")
        self.put(0x1C8, f32(total + value))
        self.put(0x1CC, f32(squares + f32(value * value)))

    def counters(self, value, stats):
        self.add(value)
        count = self.get(0x1B8, "Q")
        if count < 100:
            return
        total, squares = self.get(0x1C8), self.get(0x1CC)
        mean = f32(total / f32(count))
        variance = f32(f32(squares - f32(f32(total * total) / f32(count))) / f32(count))
        deviation = f32(math.sqrt(variance)) if variance >= 0 else math.nan
        self.put(0x1D0, mean)
        self.put(0x1D4, deviation)
        stats[0x37] = 1
        stats[0x38:0x40] = self.data[0x1D0:0x1D8]
        average = limited(mean, f32(f32(self.config(0x14) + self.config(0x10)) / 6.0))
        self.put(0x1C, average)
        self.average_update = average
        stats[0x40:0x46] = bytes(
            (self.data[0x20], 0, self.data[0x21], 0, self.data[0x22], self.data[0x10])
        )
        self.data[0x20] = threshold(
            abs(mean), self.config(0), self.config(4), self.data[0x20]
        )
        self.data[0x21] = threshold(
            deviation, self.config(8), self.config(12), self.data[0x21]
        )
        stats[0x41], stats[0x43] = self.data[0x20], self.data[0x21]
        self.data[0x22] = self.data[0x21] if self.data[0x20] else 0

    def inking(self, value):
        if value == MAX_FLOAT or not self.data[0x22]:
            self.data[0x10] = 0
            return
        middle = f32(f32(self.config(0x14) + self.config(0x10)) * 0.5)
        centered = f32(f32(value - self.get(0x1C)) - middle)
        clipped = f32(
            sigmoid(f32(f32(centered + centered) / middle)) * f32(middle + middle)
        )
        smoothed = self.get(0x1E0, "d") * self.decay + clipped
        self.put(0x1E0, smoothed, "d")
        value = f32(smoothed * self.gain)
        self.put(0x18, value)
        self.data[0x10] = threshold(
            value, self.config(0x14), self.config(0x10), self.data[0x10]
        )

    def uplink(self):
        value = self.get(0x14)
        indication = 0
        if self.data[0x22] and value != MAX_FLOAT:
            indication = 1 if self.data[0x10] else 2 if value < 1000 else 3
        self.data[0x1E8] = indication

    def handle(self, valid, value, mode, physical, stats):
        self.average_update = None
        if valid:
            self.put(0x14, value)
        elif mode == 1:
            self.put(0x14, MAX_FLOAT)
        value = self.get(0x14)
        if value != MAX_FLOAT and physical:
            self.counters(value, stats)
        self.inking(value)
        self.uplink()
