"""Owned postprocessor coordinate translation and track-input preparation."""

import struct
from pen_pressure import f32
from pen_pressure_curve import signed_conversion


def read(data, offset, fmt="I"):
    return struct.unpack_from("<" + fmt, data, offset)[0]


def write(data, offset, value, fmt="I"):
    if fmt in ("B", "H", "I", "Q"):
        value &= (1 << (struct.calcsize(fmt) * 8)) - 1
    struct.pack_into("<" + fmt, data, offset, value)


def i32(value):
    return (value + 0x80000000) % 0x100000000 - 0x80000000


class TrackInput:
    def __init__(self, data, config, scaled, display, offsets, split):
        self.data = bytearray(data)
        self.config = config
        self.scaled = scaled
        self.display = display
        self.offsets = offsets
        self.split = split

    def translate(self, x, y, relative=False):
        values = [f32(x), f32(y)]
        axis = read(self.data, 0x16BC)
        if axis not in (0, 1):
            raise ValueError("Unsupported track split axis")
        if not relative and self.config[0x245]:
            values = [
                f32(value + read(self.display, 0x50 + i * 4, "f"))
                for i, value in enumerate(values)
            ]
            if self.data[0x16E8]:
                coordinate = (x, y)[axis]
                index = int((read(self.display, 0x20 + axis * 4) >> 1) < coordinate)
                offset = f32(self.offsets[index] * 100)
                selected = 1 if self.data[0x16E9] else 0
                values[selected] = f32(values[selected] - offset)
        if self.scaled:
            values = [
                f32(value * read(self.display, 0x38 + i * 4, "f"))
                for i, value in enumerate(values)
            ]
            if not relative:
                values = [
                    f32(value + read(self.display, 0x48 + i * 4, "f"))
                    for i, value in enumerate(values)
                ]
        # Scalar native addition is binary64 after converting the float operand.
        return tuple(signed_conversion(value + 0.5) for value in values)

    def prepare(self, source, zero):
        data = self.data
        result = bytearray(0xB8)
        result[4:0x54] = b"\xff" * 0x50
        result[0x54:0x5C] = b"\xff" * 8
        for dest, src, size in (
            (0x6C, 0xA0, 4),
            (0x70, 0xB0, 1),
            (0x74, 0xB4, 4),
            (0x80, 0xBC, 1),
            (0x84, 0xD0, 4),
            (0x94, 0xA8, 8),
            (0x9C, 0xCC, 4),
            (0xA0, 0xEE, 1),
            (0xA1, 0xE2, 1),
            (0xA2, 0xE3, 1),
            (0xA5, 0xF1, 4),
            (0xAC, 0x160, 4),
            (0xB0, 0x179, 1),
            (0xB4, 0x174, 4),
        ):
            result[dest : dest + size] = source[src : src + size]
        result[2:4] = zero[4:6]
        result[0x78:0x80] = data[0x165C:0x1664]
        result[0x88:0x8C] = zero[:4]
        denominator = max(0, min(0xFFFFFFFF, int(f32(read(source, 0x70, "f") * 100))))
        write(result, 0, read(data, 0x1674) // denominator if denominator else 0, "H")
        if source[0xEE]:
            values = [f32(read(source, 0x88 + i * 4, "i")) for i in range(2)]
            if self.scaled:
                values = [
                    f32(v * read(self.display, 0x38 + i * 4, "f"))
                    for i, v in enumerate(values)
                ]
            values = [signed_conversion(f32(v + 0.5)) for v in values]
            struct.pack_into("<2i", result, 0x5C, *values)
            if not data[0x167D]:
                data[0x1680:0x1688] = result[0x5C:0x64]
                data[0x167D] = 1
        state = read(data, 0x1658)
        if read(source, 0xD0, "i") < 2 and (read(source, 0xB4) != 11 or source[0xE6]):
            accepted = (
                read(source, 0xD8) == 1 or read(source, 0xCC) == 1 or state in (2, 3, 5)
            )
            if accepted:
                valid = read(source, 0xC4, "i") < 5
                if valid:
                    struct.pack_into(
                        "<2i",
                        result,
                        0x54,
                        *self.translate(
                            read(source, 0x78, "i"), read(source, 0x7C, "i")
                        ),
                    )
                    for index in range(10):
                        struct.pack_into(
                            "<2i",
                            result,
                            4 + index * 8,
                            *self.translate(
                                read(source, 0x20 + index * 8, "i"),
                                read(source, 0x24 + index * 8, "i"),
                            ),
                        )
                    result[0xA3] = 1
                result[0x8C:0x94] = source[0xC4:0xCC]
                result[0x64:0x6C] = data[0x1680:0x1688]
            else:
                struct.pack_into(
                    "<2i",
                    result,
                    0x54,
                    *self.translate(read(source, 0x80, "i"), read(source, 0x84, "i")),
                )
                valid = read(source, 0xC4) != 6
                result[0xA3] = int(valid)
                struct.pack_into("<2I", result, 0x8C, 4, 4)
            if valid:
                x, y = struct.unpack_from("<2i", result, 0x54)
                margin = read(data, 0x18, "i")
                if (
                    read(data, 0x10, "i") < i32(x - margin)
                    or i32(x + margin) < 0
                    or read(data, 0x14, "i") < i32(y - margin)
                    or i32(y + margin) < 0
                ):
                    result[0xA3] = 0
                    struct.pack_into("<2I", result, 0x84, 3, 2)
                    result[0xA0] = 0
        if data[0x16B8] and state in (2, 5) and read(result, 0x88) == 0:
            write(result, 0x88, 2)
        if source[0xE1] or source[0xE4]:
            result[0x70] = 7
        old = data[0x16C6]
        data[0x16C7] = old
        if result[0xA3]:
            axis = read(data, 0x154C)
            if axis not in (0, 1):
                raise ValueError("Unsupported report split axis")
            width = read(data, 0x1548, "H")
            boundary = read(self.split, 0x28 + axis * 4, "i")
            allowance = read(data, 0x16C4, "H")
            position = read(result, 0x54 + axis * 4, "i")
            data[0x16C6] = int(
                bool(width)
                and i32(boundary - allowance)
                <= position
                < i32(boundary + width + allowance)
            )
        if data[0x16C6]:
            axis = read(data, 0x16BC)
            gap = read(data, 0x16C0, "i")
            span = i32(
                read(data, 0x16AC + axis * 8, "i") - read(data, 0x16A8 + axis * 8, "i")
            )
            if gap and i32(span * 2) <= i32(read(data, 0x10 + axis * 4, "i") - gap):
                data[0x16B8] = 0
            elif not data[0x16C7] and read(self.config, 0x27E, "H") < abs(
                read(data, 0x12F0 + axis * 4, "f")
            ):
                data[0x16B8] = 1
        elif data[0x16C9] and not data[0x16C8]:
            data[0x16B8] = 0
        result[0xA4] = data[0x16B8]
        return result

    def finish(self, source):
        self.data[0x16EF] = source[0xF0]
        types = struct.unpack_from("<2I", source, 0xA8)
        for value, offset in ((3, 0x16EC), (6, 0x16ED), (7, 0x16EE)):
            if value in types:
                self.data[offset] = 1
                break
