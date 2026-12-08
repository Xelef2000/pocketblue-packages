"""Bounded pen interference-pattern detector over explicit antenna data."""

import math
import struct
from pen_acos import f32


def get(data, offset, fmt="I"):
    return struct.unpack_from("<" + fmt, data, offset)[0]


def signed32(value):
    return ((value + 2**31) & 0xFFFFFFFF) - 2**31


def divide(a, b):
    if b:
        return f32(a / b)
    return math.nan if a == 0 else math.copysign(math.inf, a * math.copysign(1.0, b))


class BlackPrint:
    def __init__(
        self, data, cfg, roi, thresholds, signals, peaks, second, powers, dfts
    ):
        self.data = bytearray(data)
        self.cfg, self.roi, self.thresholds = cfg, roi, thresholds
        self.signals, self.peaks, self.second, self.powers, self.dfts = (
            signals,
            peaks,
            second,
            powers,
            dfts,
        )
        if cfg[0xCC] > 9:
            raise ValueError("blackprint skirt exceeds nine-bin window")

    def ratio(self, peak, count, skirt, edge, mode):
        numerator = f32((peak * count) & 0xFFFFFFFF)
        denominator = f32((skirt + 1) & 0xFFFFFFFF)
        return divide(numerator, denominator) < get(
            self.cfg, mode * 0x38 + (12 if edge else 8), "f"
        )

    def extreme(self, window, axis, side, mode):
        real = get(window, 0x12 if side == 1 else 0xE, "h")
        imag = get(window, 0x24 if side == 1 else 0x20, "h")
        adjacent = (real * real + imag * imag) & 0xFFFFFFFF
        peak = get(window, 4)
        denominator = (peak + 1) & 0xFFFFFFFF
        value = (
            ((((adjacent + peak) & 0xFFFFFFFF) * adjacent) // denominator) & 0xFFFFFFFF
            if denominator
            else 0
        )
        return value < get(self.cfg, mode * 0x38 + axis * 0x14 + side * 4 + 0x20)

    def one_side(self, window, axis, side, edge, mode):
        if side not in (0, 1):
            return False
        count = self.cfg[0xCC]
        peak = get(window, 4)
        # Both axes deliberately use the first ROI pair for this window check.
        if peak < get(self.cfg, mode * 0x38 + axis * 0x14 + 0x14):
            return False
        if get(window, 0x2C, "b") < self.roi[0] or get(window, 0x2D, "b") > self.roi[1]:
            return False
        indexes = range(count) if side == 1 else range(9 - count, 9)
        total = sum(
            get(window, 8 + i * 2, "h") ** 2 + get(window, 0x1A + i * 2, "h") ** 2
            for i in indexes
        )
        return self.ratio(peak, count, total & 0xFFFFFFFF, edge, mode)

    def pattern(self, window, center, axis, side, edge, mode):
        if side not in (0, 1):
            return False
        if self.one_side(window, axis, side, edge, mode):
            return True
        boundary = self.roi[axis * 2 + (0 if side == 1 else 1)]
        return boundary == center and self.extreme(window, axis, side, mode)

    def per_axis(self, source, axis):
        selector = source[0x2C8]
        if selector >= 16:
            raise ValueError("blackprint selector outside DFT array")
        base = selector * 0x30
        other = get(self.dfts, base + (0 if axis == 0 else 0x300) + 0x2E, "b")
        window = self.dfts[
            base + (0x300 if axis == 0 else 0) : base
            + (0x300 if axis == 0 else 0)
            + 0x30
        ]
        center = get(window, 0x2E, "b")
        edge = other in self.roi[(1 - axis) * 2 : (1 - axis) * 2 + 2]
        second = self.second[axis]
        adjacent = abs((second if second < 128 else second - 256) - center) == 1
        if (
            self.roi[axis * 2] <= second <= self.roi[axis * 2 + 1]
            and edge
            and not adjacent
        ):
            return True
        return any(
            self.pattern(window, center, axis, side, edge, source[0x30])
            for side in (1, 0)
        )

    def noise_axis(self, axis):
        start, end = self.roi[axis * 2 : axis * 2 + 2]
        peak = self.peaks[axis]
        if peak not in (start, end):
            return False
        return any(
            self.signals[axis][i] > self.thresholds[axis] and abs(i - peak) > 2
            for i in range(start, end)
        )

    def noise(self, source):
        p0, p1 = self.peaks
        if p0 >= 128 or p1 >= 128:
            raise ValueError("negative signed antenna read is outside bounded input")
        if p0 in self.roi[:2] and self.signals[0][p0] > self.thresholds[0]:
            if p1 in self.roi[2:] and self.signals[1][p1] > self.thresholds[1]:
                ratio = divide(f32(self.signals[0][p0]), f32(self.signals[1][p1]))
                if (
                    ratio < get(self.data, 0x10, "f")
                    or get(self.data, 0x14, "f") < ratio
                ):
                    return True
        if source[0x64] and source[0x32]:
            for axis in range(2):
                if self.powers[axis] < get(
                    self.data, 0x18 + axis * 4
                ) and self.noise_axis(axis):
                    return True
        return False

    def update(self, source, output):
        output[1] = 0
        self.data[:8] = source[0x20:0x28]
        enabled = self.cfg[0xCD]
        if not enabled:
            return
        if source[0x64]:
            if enabled == 1 and source[0x64] == 1 and self.noise(source):
                output[:] = b"\x01\x01"
                return
            if source[0x31]:
                return
        if self.per_axis(source, 0) or self.per_axis(source, 1):
            output[:] = b"\x01\x01"
