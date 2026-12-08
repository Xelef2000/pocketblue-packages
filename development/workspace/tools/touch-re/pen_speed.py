"""Owned retained pen-speed estimator using explicit profile parameters."""

import math
import struct
from pen_pressure import f32


def i32(n):
    return ((n + 2**31) & 0xFFFFFFFF) - 2**31


def div(a, b):
    if b:
        return f32(a / b)
    if a == 0 or math.isnan(a):
        return float("nan")
    return math.copysign(float("inf"), a * math.copysign(1.0, b))


class SpeedEstimator:
    def __init__(self, data, history, speeds, times, features, profile):
        self.data = bytearray(data)
        self.history = list(history)
        self.speeds = list(speeds)
        self.times = list(times)
        self.features = list(features)
        self.profile = profile

    def get(self, offset, fmt):
        return struct.unpack_from("<" + fmt, self.data, offset)[0]

    def put(self, offset, fmt, value):
        struct.pack_into("<" + fmt, self.data, offset, value)

    def reset(self):
        self.history.clear()
        self.speeds.clear()
        self.data[0x38] = 0

    def update(self, source):
        def read(off, fmt):
            return struct.unpack_from("<" + fmt, source, off)[0]

        p = self.profile
        self.data[0x8C] = 0
        if (
            source[4] not in (1, 2)
            or ((read(0x10, "I") - 5) & 0xFFFFFFFF) <= 1
            or source[0x34]
        ):
            return bytes(2)
        category = read(0x28, "I")
        if category < 2:
            self.reset()
            return bytes(2)
        if category != 2 and read(0x20, "I") != 1:
            return bytes(2)
        current = (
            read(0x5C, "i"),
            read(0x60, "i"),
            *(
                f32(f32(f32(read(off, "f") * p["noise_a"]) + p["noise_b"]) * 100.0)
                for off in (0x40, 0x44)
            ),
            read(0x50, "i"),
        )
        self.data[0x3C:0x40] = source[0xBC:0xC0]
        self.times = []
        self.features = []
        for old in reversed(self.history):
            delta = i32(current[4] - old[4])
            if delta < 0:
                delta = i32(delta + (16777216 if self.data[0] == 1 else 65536))
            elapsed = f32(div(f32(delta), self.get(0x3C, "f")) * f32(0.001))
            self.times.append(elapsed)
            if elapsed < p["min_time"] or elapsed > p["max_time"]:
                continue
            differences = [i32(current[i] - old[i]) for i in range(2)]
            reciprocal = div(1.0, elapsed)
            velocities = [f32(f32(value) * reciprocal) for value in differences]
            ratios = [
                div(
                    f32(i32(abs(differences[i]))),
                    f32(
                        math.sqrt(
                            f32(
                                f32(current[i + 2] * current[i + 2])
                                + f32(old[i + 2] * old[i + 2])
                            )
                        )
                    ),
                )
                for i in range(2)
            ]
            ratio = ratios[0] if ratios[0] > ratios[1] else ratios[1]
            self.features.append((*velocities, ratio, elapsed))
        self.history.append(current)
        if len(self.history) > p["data_count"]:
            self.history.pop(0)
        self.data[0x8C] = 1
        if not self.features:
            return bytes(2)
        selected = self.features[-1]
        for feature in self.features:
            if feature[2] >= p["position_noise"]:
                selected = feature
                break
        speed = f32(
            math.sqrt(
                f32(f32(selected[0] * selected[0]) + f32(selected[1] * selected[1]))
            )
        )
        self.put(0x70, "f", speed)
        struct.pack_into("<4f", self.data, 0x74, *selected)
        self.put(0x84, "f", speed)
        threshold = p["min_position_noise"]
        if self.data[0x38]:
            threshold = f32(threshold * p["hysteresis"])
        self.put(0x90, "f", threshold)
        if selected[2] < threshold:
            speed = 0.0
            self.put(0x70, "f", speed)
        self.data[0x38] = int(speed <= 0.0)
        self.speeds.append(speed)
        if len(self.speeds) > p["speed_count"]:
            self.speeds.pop(0)
        total = weight_sum = 0.0
        for value, weight in zip(reversed(self.speeds), p["weights"], strict=False):
            total = f32(total + f32(value * weight))
            weight_sum = f32(weight_sum + weight)
        smooth = div(total, weight_sum)
        self.put(0x88, "f", smooth)
        limited = smooth if smooth <= p["max_speed"] else p["max_speed"]
        quantized = f32(p["inverse_max"] * f32(limited * 63.0))
        quantized = (
            0
            if math.isnan(quantized)
            else min(
                2**31 - 1,
                max(
                    -(2**31),
                    (
                        math.floor(quantized + 0.5)
                        if quantized >= 0
                        else math.ceil(quantized - 0.5)
                    ),
                ),
            )
        )
        return bytes((1, quantized & 255))
