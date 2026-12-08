"""Pre-solver amplitude corrections, preserving unsigned arithmetic."""

import math
import struct
from pen_acos import f32


def amplitude_criteria(data, profile, config, axis, bins, flags, vendor, stitched):
    get = lambda buf, off, fmt: struct.unpack_from(fmt, buf, off)[0]
    base = axis * 0x24 + (0x1F8 if stitched & 1 else 0x168)
    powers = [get(data, base + i * 4, "<I") for i in bins]
    a, b, c, d = [int(f32(math.sqrt(f32(value)))) for value in powers]
    center = int(f32(math.sqrt(f32(get(data, base + 0x10, "<I")))))
    index = get(data, 0xF0, "<I") * 6 + vendor * 2
    old = lambda off: get(profile, off + index, "<H")
    new = lambda off: get(config, off + index, "<H")
    result = 2

    def changed():
        nonlocal result
        count = (get(data, 0xA0, "<I") + 1) & 0xFFFFFFFF
        struct.pack_into("<I", data, 0xA0, count)
        result = 1

    f0, f1, f2, f3 = [value & 1 for value in flags]
    stitched &= 1
    cap = old(0x8C)
    if not (d == 0 and stitched) and old(0x80) < d and f3:
        changed()
        d = cap
    if not (b == 0 and stitched) and f1:
        if b < old(0xA4) and old(0x98) <= ((center - a) & 0xFFFFFFFF):
            b = new(0x8E4)
            changed()
        if b < old(0xC8) and old(0xBC) <= ((center - a) & 0xFFFFFFFF):
            b = new(0x8F8)
            changed()
        if b < old(0xE0):
            b = new(0x90C)
            changed()
    if (f1 or f3) and (not stitched or (d != 0 and b != 0)):
        if ((b - d) & 0xFFFFFFFF) <= old(0x104):
            if cap < d and f3:
                changed()
                d = cap
            if f1:
                b = d + new(0x920)
                changed()
    if not (stitched and (c == 0 or b == 0)):
        if old(0xEC) < ((a - b) & 0xFFFFFFFF) and f2:
            if c < old(0xB0):
                c = new(0x934)
                changed()
            if old(0xD4) < c:
                c = new(0x948)
                changed()
        if not (c == 0 and stitched) and f0:
            if a < old(0x74):
                a = new(0x95C)
                changed()
            if ((a - c) & 0xFFFFFFFF) < old(0xF8):
                a = c + new(0x970)
                changed()
    if not config[0x4E1]:
        for index, value in zip(bins, (a, b, c, d)):
            struct.pack_into("<I", data, base + index * 4, (value * value) & 0xFFFFFFFF)
    return result
