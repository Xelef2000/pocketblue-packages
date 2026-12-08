"""Owned zero-force postprocessing with explicit histories and pressure profile."""

import struct
from pen_pressure import f32
from pen_pressure_curve import adjust_pressure, signed_conversion
from pen_pressure_entry import PressureEntryHistory
from pen_z_distance import ZDistance


class ZeroForcePost:
    def __init__(
        self,
        data,
        cfg,
        distance_cfg,
        curve,
        coefficients,
        histories,
        decay,
        gain,
        exit_factor,
    ):
        self.data, self.cfg = bytearray(data), bytes(cfg)
        self.curve, self.coefficients = curve, coefficients
        self.histories = [list(h) for h in histories]
        self.distance = ZDistance(self.data[0x100:0x2F0], distance_cfg, decay, gain)
        self.entries = PressureEntryHistory(self.data[0x98:0xE8])
        self.exit_factor = exit_factor
        self.voltage_update = None

    def get(self, off, fmt="I"):
        return struct.unpack_from("<" + fmt, self.data, off)[0]

    def put(self, off, value, fmt="I"):
        if fmt in ("I", "H", "B", "Q"):
            value &= (1 << (struct.calcsize(fmt) * 8)) - 1
        struct.pack_into("<" + fmt, self.data, off, value)

    def adjusted(self, value):
        return adjust_pressure(value, self.curve, self.coefficients)

    def increment_stat(self, off):
        value = struct.unpack_from("<I", self.stats, off)[0]
        struct.pack_into("<I", self.stats, off, (value + 1) & 0xFFFFFFFF)

    def histories_update(self, pressure, mode, tilt, cycle):
        tilts, all_pressure, valid_pressure = self.histories
        tilts.append(tilt)
        del tilts[:-4]
        if mode != 5:
            return
        all_pressure.insert(0, pressure)
        del all_pressure[5:]
        if pressure == 65535:
            return
        valid_pressure.insert(0, pressure)
        del valid_pressure[3:]
        if (
            len(valid_pressure) == 3
            and valid_pressure[2] == 0
            and all(valid_pressure[:2])
        ):
            average = sum(valid_pressure) >> 1
            self.entries.add(average, cycle)
            struct.pack_into("<H", self.stats, 0x2F, average)
        if pressure:
            self.put(0x90, pressure, "H")

    def inking_method(self, contact, pressure, tilt, physical):
        old = self.get(0x78)
        override = self.distance.data[0x10]
        self.increment_stat(8)
        if physical:
            self.put(0x78, 1)
            self.put(0x7C, 8)
            self.stats[0x20] = override ^ 1
            self.put(0x58, 0)
            self.put(0x84, self.get(0x84) + 1)
        elif override:
            self.put(0x78, 2)
            self.stats[0xC] = 1
            struct.pack_into("<H", self.stats, 0xD, tilt)
            if pressure not in (0, 65535) and contact == 2:
                self.put(0x78, 3)
                self.increment_stat(4)
            if old == 0 and self.get(0x7C) < 8:
                self.stats[0x13] = int(self.get(0x7C) == 0)
                self.put(0x78, 0)
                self.put(0x7C, self.get(0x7C) + 1)
                override = 0
            else:
                self.put(0x7C, 8)
                self.put(0x80, self.get(0x80) + 1)
            history = self.histories[1]
            if contact == 0 and self.get(0x58) == 0 and len(history) == 5:
                oldest = list(reversed(history))[:4]
                if (
                    all(p not in (0, 65535) for p in oldest)
                    and self.adjusted(225) < sum(oldest) >> 2
                ):
                    self.put(0x58, 100)
            if self.get(0x58):
                self.put(0x78, 0)
                override = 0
                self.put(0x58, self.get(0x58) - 1)
        else:
            self.put(0x58, 0)
            self.put(0x78, 0, "Q")
            if old in (2, 3):
                self.increment_stat(0x14)
            if old:
                self.stats[0x21:0x29] = self.data[0x80:0x88]
                if self.get(0x90, "H"):
                    self.stats[0x31:0x33] = self.data[0x90:0x92]
                    self.put(0x90, 0, "H")
                self.put(0x80, 0, "Q")
        new = self.get(0x78)
        transition = bool(new and old and old != new and 2 in (old, new))
        return transition, override

    def pressure_output(self, pressure, cycle, transition):
        kind = self.get(0x78)
        if kind == 2:
            if not self.data[0x8C]:
                tilt = next(
                    (v for v in reversed(self.histories[0]) if v != 65535), 4499
                )
                high = max(8999, tilt)
                nominal = self.adjusted(((high - tilt) * 322 // 8999 + 79) >> 2)
                multiplier = self.get(0xE8, "f")
                if self.get(0x8A, "H") == 0:
                    valid, average = self.entries.output(cycle)
                    self.increment_stat(0x1C if valid else 0x18)
                    estimate = average if valid else nominal
                    base = signed_conversion(f32(multiplier * nominal)) & 0xFFFFFFFF
                    if estimate > f32(base) * 1.25:
                        multiplier = f32(multiplier * 1.25)
                    elif estimate < f32(base) * 0.8:
                        multiplier = f32(multiplier * 0.8)
                    else:
                        multiplier = f32(estimate / nominal)
                    multiplier = max(
                        self.get(0xEC, "f"), min(self.get(0xF0, "f"), multiplier)
                    )
                    self.put(0xE8, multiplier, "f")
                self.put(0x8A, signed_conversion(f32(multiplier * nominal)), "H")
            if transition:
                self.data[0x8C] = 1
                self.put(
                    0x8A, signed_conversion(self.get(0x90, "H") * self.exit_factor), "H"
                )
            pressure = max(self.adjusted(37), self.get(0x8A, "H"))
            pressure = min(self.adjusted(450), pressure)
            self.put(0x8A, pressure, "H")
        if kind == 0:
            self.put(0x8A, 0, "H")
            self.data[0x8C] = 0
        if transition:
            delta = pressure - self.get(0x88, "H")
            self.put(0xFC, delta)
            struct.pack_into("<I", self.stats, 0x2A, delta & 0xFFFFFFFF)
            self.stats[0x2E] = int(kind == 2)
            duration = 50 if delta < 0 else 3
            self.put(0xF4, duration)
            self.put(0xF8, duration)
        if pressure == 65535 or kind == 0 or self.get(0x88, "H") == 65535:
            self.put(0xF8, 0, "Q")
            self.put(0xF4, 0)
        elif self.get(0xF4):
            remaining = self.get(0xF4, "i") - 1
            self.put(0xF4, remaining)
            delta = 0
            if self.get(0xF8, "i"):
                product = (self.get(0xFC, "i") * remaining) & 0xFFFFFFFF
                if product >= 0x80000000:
                    product -= 0x100000000
                delta = int(product / self.get(0xF8, "i"))
            pressure = max(1, pressure - delta)
        self.put(0x88, pressure, "H")

    def update(self, source):
        self.stats = bytearray(0x46)
        output = bytearray(0x4D)
        output[:6] = source[0x18:0x1E]
        mode = source[0x1E]
        if mode in (0, 1, 2, 5):
            contact = struct.unpack_from("<I", source, 0x18)[0]
            pressure = struct.unpack_from("<H", source, 0x1C)[0]
            tilt = struct.unpack_from("<H", source, 0x20)[0]
            cycle = struct.unpack_from("<I", source, 0x24)[0]
            self.histories_update(pressure, mode, tilt, cycle)
            pen_id = struct.unpack_from("<I", self.cfg, 0x2C)[0]
            if self.get(0x5C) != pen_id:
                self.put(0x5C, pen_id)
                self.put(0x64, self.get(0x70, "f"), "f")
                self.put(0x68, 0)
                self.distance.reset_pen()
                self.put(0x60, cycle)
                self.increment_stat(0x33)
            physical = pressure not in (0, 65535) and contact == 1
            eligible = physical and self.cfg[0x28] != 0
            if (
                source[8]
                and eligible
                and self.adjusted(25) <= pressure <= self.adjusted(975)
            ):
                voltage = struct.unpack_from("<f", source, 12)[0]
                total = f32(voltage + f32(self.get(0x64, "f") * self.get(0x6C, "f")))
                self.put(0x64, total, "f")
                self.put(0x68, self.get(0x68) + 1)
                if self.get(0x68) >= 300:
                    self.voltage_update = f32(f32(1.0 - self.get(0x6C, "f")) * total)
                    self.put(0x74, self.voltage_update, "f")
                    if self.get(0x68) == 300 and self.get(0x60):
                        struct.pack_into(
                            "<I", self.stats, 0, (cycle - self.get(0x60)) & 0xFFFFFFFF
                        )
            physical_z = eligible and self.adjusted(125) <= pressure <= self.adjusted(
                750
            )
            self.distance.handle(
                bool(source[0]),
                struct.unpack_from("<f", source, 4)[0],
                mode,
                physical_z,
                self.stats,
            )
            transition, override = self.inking_method(contact, pressure, tilt, physical)
            self.pressure_output(pressure, cycle, transition)
            output[4:6] = self.data[0x88:0x8A]
            if override:
                struct.pack_into("<I", output, 0, 1)
        self.data[0x98:0xE8] = self.entries.data
        self.data[0x100:0x2F0] = self.distance.data
        output[6:0x4C] = self.stats
        output[0x4C] = self.data[0x2E8]
        return output
