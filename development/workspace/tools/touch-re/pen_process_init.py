"""Initialize pen output geometry and stitch selected physical regions."""

import struct
from pen_antenna_region import region_index


def initialize(
    data, source, output, cfg, enabled, tables, counts, regions, source_address
):
    get = lambda buf, off, fmt: struct.unpack_from("<" + fmt, buf, off)[0]
    put = lambda buf, off, value, fmt: struct.pack_into("<" + fmt, buf, off, value)
    mode = source[0x18]
    output[0xB0] = mode
    output[0x130:0x134] = source[0x24:0x28]
    output[0xE2] = data[0x48] = int(source[0x12E9] == 1)
    output[0xF3] = 0
    output[0xE3] = int(bool(source[0xB9] or source[0xBA]))
    output[0x17A] = source[0x35]
    count = get(data, 0x1550, "I")
    gap = get(data, 0x1560, "H")
    for axis in range(2):
        target = 8 + axis * 8
        if count == 1 or enabled[axis]:
            put(output, target, 0, "I")
            output[target + 4 : target + 8] = cfg[0x20 + axis * 4 : 0x24 + axis * 4]
            antenna = source[0x12E1 - axis]
            if (
                count > 1
                and antenna != 255
                and region_index(1 - axis, antenna, counts, regions)
            ):
                size = get(cfg, 0x6C + axis * 2, "H")
                for offset in (0x30E, 0xC5) if axis == 0 else (0x436, 0x1E5):
                    if offset + size * 2 > len(source):
                        raise ValueError("region stitch outside process input")
                    source[offset : offset + size] = source[
                        offset + size : offset + size * 2
                    ]
        else:
            width = get(cfg, 0x28 + axis * 4, "I")
            first, last = source[7 + axis * 2 : 9 + axis * 2]
            if max(first, last) >= len(tables[axis]):
                raise ValueError("geometry selector outside topology")
            put(output, target, ((width + gap) * tables[axis][first]) & 0xFFFFFFFF, "I")
            put(
                output,
                target + 4,
                (width + (width + gap) * tables[axis][last]) & 0xFFFFFFFF,
                "I",
            )
    if mode in (0, 6):
        data[0x48] = 0
    put(data, 0x38, source_address + 0xE58, "Q")
    put(data, 0x40, source_address + 0xBE8, "Q")
    output[0xEE] = 0
    put(output, 0xB8, 0, "I")
    put(output, 0xC4, 0x600000006, "Q")
    output[0x12C:0x130] = source[0x28:0x2C]
