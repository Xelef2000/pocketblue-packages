"""Owned pen outbound reports, transitions, split gap and coordinate mapping."""

import math
import struct
from pen_report_flags import report_flags_pressure


def read(data, offset, fmt):
    return struct.unpack_from("<" + fmt, data, offset)[0]


def write(data, offset, fmt, value):
    struct.pack_into("<" + fmt, data, offset, value)


def i32(value):
    return ((value + 2**31) & 0xFFFFFFFF) - 2**31


def integer(value):
    if math.isnan(value):
        return 0
    return (
        max(-(2**31), min(2**31 - 1, int(value)))
        if math.isfinite(value)
        else (-(2**31) if value < 0 else 2**31 - 1)
    )


class ReportManager:
    def __init__(self, data, split_config):
        self.data = bytearray(data)
        self.split_config = bytes(split_config)

    def reset(self):
        pass  # The pinned manager reset is an empty function.

    def generate(self, report, accelerated, initial):
        result = bytearray(initial)
        category = read(report, 0xA8, "I")
        if category == 0:
            result[:20] = self.release()
            return result
        for axis in range(2):
            write(result, 4 + axis * 4, "i", max(0, read(report, axis * 4, "i")))
        pressure = read(report, 0x88, "H")
        contact = read(report, 0x98, "I")
        tool = read(report, 0x94, "I")
        write(result, 0, "H", read(report, 0x20, "H"))
        result[14:18] = (
            bytes(4)
            if contact == 0 or read(report, 0x84, "H") == 65535
            else report[0x84:0x88]
        )
        result[3] = (accelerated or read(report, 0x9C, "I")) & 255
        flags, pressure = report_flags_pressure(
            category, tool, contact, accelerated, pressure
        )
        result[2] = flags
        write(result, 12, "H", pressure)
        return result

    def release(self, hover=False, timestamp=None):
        result = bytearray(self.data[8:0x1C])
        result[12:18] = bytes(6)
        result[2] = result[2] & 0xED if hover else 0
        if timestamp is not None:
            write(result, 0, "H", timestamp)
        return result

    def split(self, output, message, enabled):
        width = read(self.data, 0x20, "H")
        axis = read(self.data, 0x24, "I")
        if axis not in (0, 1):
            raise ValueError("Unsupported split axis")
        boundary = read(self.split_config, 0x28 + axis * 4, "i")
        position = read(message, 4 + axis * 4, "i")
        upper = i32(boundary + width)
        gap = width != 0 and boundary <= position < upper
        if self.split_config[0x88]:
            if width and message[2] and gap and enabled:
                output[0x125] = 1
            return True
        if not width or not message[2]:
            return True
        if gap:
            if not enabled or not (self.data[10] & 2):
                return False
            count = (read(self.data, 0x30, "H") + 1) & 65535
            write(self.data, 0x30, "H", count)
            timestamp = message[:2]
            message[:20] = self.data[8:0x1C]
            message[:2] = timestamp
            if count < 100:
                output[0x125] = 1
            else:
                message[:20] = self.release()
                write(self.data, 0x30, "H", 0)
        else:
            write(self.data, 0x30, "H", 0)
            if position >= upper:
                write(message, 4 + axis * 4, "i", i32(position - width))
        return True

    def next_slot(self, output):
        count = output[0x123]
        if count >= 9:
            write(self.data, 0x1C, "I", (read(self.data, 0x1C, "I") + 1) & 0xFFFFFFFF)
            return None
        output[0x123] = count + 1
        return count * 20

    def transitions(self, output, report, enabled):
        flags = self.data[10]
        contact = read(report, 0x98, "I") == 1 and read(report, 0xA8, "I") != 0
        changed = (read(report, 0x94, "I") == 3) != bool(flags & 8)

        def release(hover):
            slot = self.next_slot(output)
            if slot is not None:
                output[slot : slot + 20] = self.release(
                    hover, read(report, 0x20, "H") if hover else None
                )

        def approach():
            slot = self.next_slot(output)
            if slot is None:
                return
            copy = bytearray(report)
            write(copy, 0x98, "I", 0)
            msg = self.generate(copy, 0, output[slot : slot + 20])
            self.split(output, msg, enabled)
            output[slot : slot + 20] = msg

        if not contact and flags & 0x12:
            release(True)
        if not flags & 0x12 and contact and not changed:
            approach()
        if changed:
            if flags & 0x12:
                release(True)
            if flags:
                release(False)
            if contact:
                approach()

    def convert(self, output, base, count):
        for index in range(count):
            for axis in range(2):
                offset = base + index * 20 + 4 + axis * 4
                value = integer(
                    read(self.data, 0x50 + axis * 8, "d") * read(output, offset, "i")
                    + 0.5
                )
                limit = read(self.data, 0x34 + axis * 4, "i")
                write(output, offset, "i", limit if value > limit else max(0, value))

    def update(self, output, reports, pending, current, enabled):
        output = bytearray(output)
        output[0x123:0x126] = bytes(3)
        freed = []
        for report in reports:
            window = read(report, 0x98, "I")
            category = read(report, 0xA8, "I")
            if window == 2:
                break
            if (self.data[10] or category) and (window == 1 or category < 2):
                self.transitions(output, report, enabled)
                slot = self.next_slot(output)
                if slot is not None:
                    msg = self.generate(report, 0, output[slot : slot + 20])
                    output[0x1C0 + output[0x123]] = report[0xBD]
                    keep = self.split(output, msg, enabled)
                    output[slot : slot + 20] = msg
                    if keep:
                        self.data[8:0x1C] = msg
                    else:
                        if output[0x123] == 0:
                            raise ValueError(
                                "Invalid zero report count after allocation"
                            )
                        output[0x123] -= 1
            freed.append(report)
        if {id(report) for report in freed} & {id(report) for report in pending}:
            raise ValueError("Pending reports overlap freed output reports")
        if current[0xAD] & 1:
            output[200:220] = self.generate(current, 1, output[200:220])
            output[0x124] += 1
        for report in pending:
            count = output[0x124]
            if count < 4:
                offset = 200 + count * 20
                output[offset : offset + 20] = self.generate(
                    report, 2, output[offset : offset + 20]
                )
                output[0x124] += 1
        self.convert(output, 0, output[0x123])
        self.convert(output, 200, output[0x124])
        output[0xB4:0xC8] = self.data[8:0x1C]
        return output, freed
