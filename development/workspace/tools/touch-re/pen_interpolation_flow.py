"""Owned pen interpolation scheduling and retained reports.

Records retain the bounded research scalar layout, with linked-list pointers
removed. Geometry, thresholds, clock and report allocation remain caller-owned.
"""

import struct
from dataclasses import dataclass
from pen_interpolation import interpolate
from pen_interpolation_state import InterpolationState
from pen_interpolation_correction import InterpolationCorrection
from pen_triangle_state import TriangleState
from pen_pressure_interpolation import PressureInterpolation
from pen_pressure_exit import exit_pressure
from pen_angle_interpolation import interpolate_angle


class ScalarRecord:
    def __init__(self, data):
        self.data = bytearray(data)

    def get(self, offset, fmt):
        return struct.unpack_from("<" + fmt, self.data, offset)

    def put(self, offset, fmt, *values):
        struct.pack_into("<" + fmt, self.data, offset, *values)


class PenReport(ScalarRecord):
    def __init__(self, data):
        if len(data) != 0xC0:
            raise ValueError("Expected a complete scalar pen report")
        super().__init__(data)
        self.data[0x18:0x20] = bytes(8)

    @property
    def pressure(self):
        return self.get(0x88, "H")[0]

    @pressure.setter
    def pressure(self, value):
        self.put(0x88, "H", value)

    @property
    def flags(self):
        return self.data[0xAD]

    @flags.setter
    def flags(self, value):
        self.data[0xAD] = value

    @property
    def category(self):
        return self.get(0xA8, "I")[0]

    @property
    def xy(self):
        return self.get(0, "2i")

    @xy.setter
    def xy(self, value):
        self.put(0, "2i", *value)

    @property
    def window(self):
        return self.get(0x98, "I")[0]

    @property
    def state(self):
        return self.get(0xA0, "I")[0]


@dataclass(frozen=True)
class InterpolationProfile:
    weight: float
    pressure_threshold: int
    triangle_enabled: int


class InterpolationFlow(ScalarRecord):
    def __init__(self, initial, pending, profile, statistics):
        if len(initial) < 0x115:
            raise ValueError("Incomplete interpolation scalar state")
        super().__init__(initial)
        self.data[:0x20] = bytes(0x20)
        self.pending = list(pending)
        self.profile = profile
        self.statistics = tuple(statistics)
        self.freed = []

    def pressure_state(self):
        return PressureInterpolation(*self.get(0x98, "HHh"), *self.get(0xA4, "2B"))

    def save_pressure(self, state):
        self.put(0x98, "HHh", state.current, state.target, state.step)
        self.put(0xA4, "2B", state.awaiting, state.recovery)

    def exit(self, output, bounds):
        pressure = self.pressure_state()
        self.pending, actions, self.data[0xA6] = exit_pressure(
            pressure, self.pending, missing_count=self.data[0xA6], bounds=bounds
        )
        self.save_pressure(pressure)
        for action, item in actions:
            (output if action == "emit" else self.freed).append(item)

    def mode(self, report, noisy_mode, clock):
        previous, current, stamp = self.get(0x100, "iiq")
        state = InterpolationState(current, previous, stamp)
        clear = state.update(
            valid=bool(report.data[0xB6]),
            pair=report.get(0x84, "2h"),
            category=report.category,
            report_state=report.state,
            prior_category=self.get(0xA0, "I")[0],
            noisy_mode=noisy_mode,
            report_mode=report.get(0x94, "I")[0],
            hold=bool(report.data[0xBC]),
            clock=clock,
        )
        self.put(0x100, "iiq", state.previous_mode, state.mode, state.timestamp_ns)
        if clear:
            self.clear_angles()

    def clear_angles(self):
        for offset in (0xB2, 0xBA):
            self.data[offset : offset + 6] = b"\xff" * 6

    def correction(self, report):
        state = InterpolationCorrection(
            self.get(0xC0, "2i"),
            self.get(0xA8, "2i"),
            self.get(0xD8, "2i"),
            self.get(0xE0, "2I"),
        )
        correction, valid, hold = state.update(
            category=report.category,
            report_state=report.state,
            valid=report.data[0xB6],
            hold=report.data[0xB7],
            xy=report.xy,
            correction=report.get(0x24, "2i"),
            methods=report.get(0x8C, "2I"),
            mode=self.get(0x104, "I")[0],
            previous_mode=self.get(0x100, "I")[0],
            prior_category=self.get(0xA0, "I")[0],
            weight=self.profile.weight,
        )
        self.put(0xC0, "2i", *state.retained)
        self.put(0xA8, "2i", *state.previous)
        self.put(0xD8, "2i", *state.previous_xy)
        self.put(0xE0, "2I", *state.methods)
        report.put(0x24, "2i", *correction)
        report.put(0xB6, "2B", valid, hold)

    def triangle(self, report):
        state = TriangleState(
            self.get(0xE8, "2I"),
            tuple(self.get(0x48 + i * 8, "2i") for i in range(10)),
            self.get(0xF4, "2i"),
            self.data[0xF0],
        )
        report.xy, self.statistics = state.update(
            report.xy,
            report_state=report.state,
            enabled=self.profile.triangle_enabled,
            methods=report.get(0x8C, "2I"),
            candidates=tuple(report.get(0x34 + i * 8, "2i") for i in range(10)),
            previous_xy=self.get(0xD0, "2i"),
            current_xy=self.get(0xC8, "2i"),
            weight=self.profile.weight,
            statistics=self.statistics,
        )
        self.put(0xE8, "2I", *state.methods)
        self.put(0xF4, "2i", *state.delta)
        self.data[0xF0] = state.active
        for i, point in enumerate(state.candidates):
            self.put(0x48 + i * 8, "2i", *point)

    def position(self, target, current):
        previous = (*self.get(0x20, "2i"), self.get(0x2C, "f")[0])
        origin = (*self.get(0x34, "2i"), self.get(0x40, "f")[0])
        new = (*current.xy, current.get(0xC, "f")[0])
        x, y, pressure = interpolate(
            previous,
            origin,
            new,
            (self.data[0x3C], self.data[0x28], current.data[8], target.data[8]),
        )
        target.xy = (x, y)
        target.put(0xC, "fB", pressure, 1)
        target.flags |= 1
        for offset, length in ((0x8C, 8), (0xB4, 2), (0xAC, 1)):
            target.data[offset : offset + length] = current.data[
                offset : offset + length
            ]

    def push(self, incoming, *, noisy_mode, bounds, clock):
        output = []
        self.freed = []
        for report in incoming:
            original_angles = report.get(0x84, "2H")
            if report.state in (7, 8):
                self.mode(report, noisy_mode, clock)
            category = report.category
            prior = self.get(0xA0, "I")[0]
            if category == 0:
                self.data[0x114] = 1
                self.exit(output, bounds)
                output.append(report)
                continue
            if category == 1:
                if prior != 1:
                    self.data[0x114] = 1
                    self.exit(output, bounds)
                    self.data[0x31] = self.data[0x45] = 0
                    self.clear_angles()
                    self.freed.extend(self.pending)
                    self.pending = []
                    self.data[0xA6] = 0
                report.put(0x84, "2H", 65535, 65535)
            else:
                if prior == 1:
                    self.data[0x31] = self.data[0x45] = 0
                pressure = self.pressure_state()
                pressure.update(
                    report,
                    self.pending,
                    prior_category=prior,
                    missing_count=self.data[0xA6],
                    threshold=self.profile.pressure_threshold,
                )
                self.save_pressure(pressure)
                angles = report.get(0x84, "2H")
                mode = self.get(0x104, "I")[0]
                if mode == 0 and self.data[0x114] and angles[0] != 65535:
                    self.data[0x114] = 0
                    for offset, value in zip((0xB0, 0xB8), angles):
                        self.put(offset, "4H", *([value] * 4))
                for i, (offset, value) in enumerate(zip((0xB0, 0xB8), angles)):
                    result, history = interpolate_angle(
                        self.get(offset, "4H"), value, mode
                    )
                    self.put(offset, "4H", *history)
                    report.put(0x84 + i * 2, "H", result)
                    self.put(0x110 + i * 2, "H", result)
            mode = self.get(0x104, "I")[0]
            for i, value in enumerate(original_angles):
                if value != 65535 or mode == 2:
                    self.put(0x110 + i * 2, "H", value if value != 65535 else 0)
            if report.flags & 4:
                for item in self.pending:
                    if item.flags & 4:
                        break
                    item.flags |= 4
                    item.data[0x94:0x98] = report.data[0x94:0x98]
            if not report.flags & 1:
                if not self.data[0x45]:
                    self.freed.append(report)
                else:
                    self.pending.append(report)
                    self.data[0xA6] = (self.data[0xA6] + 1) & 255
            else:
                if report.state in (7, 8):
                    self.put(0xC8, "2i", *report.xy)
                self.triangle(report)
                for item in self.pending:
                    if not item.flags & 1:
                        self.position(item, report)
                        self.correction(item)
                self.correction(report)
                if report.state in (7, 8):
                    self.data[0xD0:0xD8] = self.data[0xC8:0xD0]
                self.pending.append(report)
                self.data[0xA6] = (self.data[0xA6] + 1) & 255
                if self.data[0x31]:
                    self.data[0x34:0x48] = self.data[0x20:0x34]
                self.data[0x20:0x28] = report.data[:8]
                self.data[0x28] = report.data[8]
                self.data[0x2C:0x30] = report.data[0xC:0x10]
                self.data[0x30] = report.data[0x10]
                self.data[0x31] = 1
            while (
                self.pending
                and self.pending[0].flags & 1
                and (self.pending[0].flags & 6 == 6 or self.pending[0].category == 1)
            ):
                output.append(self.pending.pop(0))
                self.data[0xA6] = (self.data[0xA6] - 1) & 255
            while self.data[0xA6] > 4:
                self.freed.append(self.pending.pop(0))
                self.data[0xA6] -= 1
                self.put(0xFC, "I", (self.get(0xFC, "I")[0] + 1) & 0xFFFFFFFF)
            self.put(0xA0, "I", category)
        return output
