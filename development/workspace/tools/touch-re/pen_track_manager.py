"""Owned pen track validity, state transitions, report creation and rate gating."""

import math
import struct
from pen_pressure import f32


def get(data, off, fmt="I"):
    return struct.unpack_from("<" + fmt, data, off)[0]


def put(data, off, value, fmt="I"):
    struct.pack_into("<" + fmt, data, off, value)


def i32(n):
    return ((n + 2**31) & 0xFFFFFFFF) - 2**31


def integer(v):
    if math.isnan(v):
        return 0
    if not math.isfinite(v):
        return -(2**31) if v < 0 else 2**31 - 1
    return min(2**31 - 1, max(-(2**31), int(v)))


def divide(a, b):
    if b:
        return f32(a / b)
    return float("nan") if not a else math.copysign(float("inf"), a)


def validity(source):
    flags = source[0xA3]
    if source[0xB0] and get(source, 0xB4) != 1 and source[0x70] in (0, 5):
        flags = 0
    if get(source, 0x88) != 2:
        flags |= 16
    if (
        source[0x70] == 5
        and (get(source, 0x84, "i") < 2 or source[0xA8])
        and 1 <= get(source, 2, "H") <= 4096
    ):
        flags |= 2
    if get(source, 0x6C, "H") != 65535:
        flags |= 8
    if get(source, 0x78):
        flags |= 4
    return flags


class TrackManager:
    def __init__(self, data, config):
        self.data = bytearray(data)
        self.config = bytes(config)

    def reset(self):
        put(self.data, 0x24, 0)
        self.data[0x10:0x18] = bytes(8)
        self.data[0x28] = 0
        self.data[0x21] = 0x44
        put(self.data, 0x2C, 255)

    def valid_position(self, x, y):
        d, cfg = self.data, self.config
        dt = (d[0x28] - d[0x30]) & 255
        if get(d, 0x24) == 0:
            d[0x30:0x44] = bytes(20)
            d[0x31] = 1
        else:
            old = (get(d, 0x34, "i"), get(d, 0x38, "i"))
            delta = [i32(v - p) for v, p in zip((x, y), old)]
            if d[0x31]:
                threshold = get(cfg, 0x28, "H")
                if threshold * threshold <= sum(n * n for n in delta) & 0xFFFFFFFF:
                    return False
                d[0x31] = 0
            else:
                velocity = (get(d, 0x3C, "f"), get(d, 0x40, "f"))
                errors = [
                    i32(-v + integer(f32(speed * f32(dt))))
                    for v, speed in zip(delta, velocity)
                ]
                speed = f32(
                    math.sqrt(f32(f32(velocity[0] ** 2) + f32(velocity[1] ** 2)))
                )
                threshold = i32(
                    integer(f32(speed * get(cfg, 0x2C, "f"))) + get(cfg, 0x2A, "H")
                )
                if (threshold * threshold) & 0xFFFFFFFF <= sum(
                    n * n for n in errors
                ) & 0xFFFFFFFF:
                    return False
            for axis in range(2):
                put(d, 0x3C + axis * 4, divide(f32(delta[axis]), f32(dt)), "f")
        put(d, 0x34, x, "i")
        put(d, 0x38, y, "i")
        d[0x30] = d[0x28]
        return True

    def transition(self, source, signal):
        d, cfg = self.data, self.config
        state = get(d, 0x24)
        contact, tool = get(source, 0x88), get(source, 0x78)
        if signal < 2:
            put(d, 0x10, 0)
        elif state:
            if tool != 3 or get(source, 0x74) == 6:
                count = (get(d, 0x10) + 1) & 0xFFFFFFFF
                put(d, 0x10, count)
                offset = 0x22 if source[0xA4] else (0x21 if state in (1, 3) else 0x20)
                if count == cfg[offset]:
                    put(d, 0x24, 0)
                    return
        if state == 0:
            if signal < 2:
                state = 5 if contact == 1 else 1
        elif state == 1:
            if contact == 1 and (signal < 2 or source[0x70] == 5):
                state = 3 if tool else 5
        elif state == 2:
            if contact == 2:
                state = 5
                put(d, 0x14, 1)
            elif contact == 0:
                state = 4
        elif state in (3, 4):
            if contact == 2:
                state = 5
                put(d, 0x14, 1)
            elif contact:
                state = 2
            else:
                state = 1
        elif state == 5:
            if contact == 1:
                if tool:
                    state = 2
            elif contact == 0:
                state = 1
            elif contact == 2:
                count = (get(d, 0x14) + 1) & 0xFFFFFFFF
                put(d, 0x14, count)
                if count >= cfg[0x24 if source[0xA4] else 0x23]:
                    state = 1
        put(d, 0x24, state)

    def rate(self, report):
        mode = get(report, 0xA0)
        if mode not in (6, 7, 8, 11):
            return
        mask = {6: 1, 7: 4, 8: 64, 11: 16}[mode]
        d = self.data
        flags = (d[0x21] | (mask << 1)) if report[0xB6] else (d[0x21] & ~(mask << 1))
        if not report[0xAD] & 1:
            d[0x21] = flags & ~mask
            return
        flags |= mask
        d[0x21] = flags
        selected = next((value for value in d[0x18:0x21] if not value & ~flags), 0x55)
        if not selected & mask:
            report[0xAD] &= 254

    def update(self, source, current, allocate):
        d = self.data
        previous = get(d, 0x24)
        flags = validity(source)
        current[0xAD] &= 254
        d[0x28] = (d[0x28] + 1) & 255
        kind = source[0x70]
        if kind == 7:
            flags &= 0xF6
            put(d, 0x24, 0)
        else:
            if kind == 8:
                if get(d, 0x24) == 0:
                    return 0, 0, None
                flags &= 254
            signal = get(source, 0x84)
            if not flags & 1 or not self.valid_position(
                i32(get(source, 0x64, "i") + get(source, 0x54, "i")),
                i32(get(source, 0x68, "i") + get(source, 0x58, "i")),
            ):
                flags &= 254
                signal = 3
            self.transition(source, signal)
            if flags & 1 and get(d, 0x24) in (2, 5) and get(d, 0x2C) == 255:
                put(d, 0x2C, source[0xA1])
        state = get(d, 0x24)
        if previous == 0 and state == 0:
            return 0, state, None
        report = allocate()
        if report is None:
            return 0xFFFFFFFF, None, None
        for target, start, size in (
            (0, 0x54, 8),
            (0xA0, 0x74, 4),
            (0x24, 0x5C, 8),
            (0x84, 0x6C, 4),
            (0x88, 2, 2),
            (0x94, 0x78, 4),
            (0xAC, 0x80, 1),
            (0x98, 0x88, 4),
            (0xB4, 0xA1, 1),
            (0x20, 0, 2),
            (0xB6, 0xA0, 1),
            (0xB5, 0xA2, 1),
            (0xB8, 0xA5, 1),
            (0xB0, 0x9C, 4),
            (0xB9, 0xA6, 1),
            (0xBA, 0xA7, 1),
            (0xBB, 0xA8, 1),
            (0xA4, 0x70, 1),
            (0xC, 0xAC, 4),
            (0xC0, 0xB4, 4),
            (0x34, 4, 0x50),
            (0x8C, 0x94, 8),
        ):
            report[target : target + size] = source[start : start + size]
        report[0x9C] = source[0x7C]
        report[0xAD] = flags
        put(report, 0xA8, state)
        report[8] = d[0x28]
        report[0xB7] = report[0x10] = 0
        report[0xBC] = int(get(d, 0x2C) == 1)
        if state in (3, 4):
            put(report, 0x98, 2)
            report[0xAD] &= 0xEF
        elif state == 0:
            put(report, 0x98, 0)
            return 0, state, report
        elif state == 1:
            put(report, 0x98, 0)
            report[0xAD] |= 16
        if flags & 1:
            current[:] = report
        self.rate(report)
        return 0, state, report
