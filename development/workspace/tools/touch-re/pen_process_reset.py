"""Complete scalar reset of pen processing and its retained subobjects."""

import struct
from pen_legacy_flow import LegacyDigital


def reset_position(data, output, border_default):
    def put(offset, fmt, *values):
        struct.pack_into("<" + fmt, data, offset, *values)

    put(0x93C, "B", 50)
    data[0xD8:0xE8] = bytes(16)
    data[0x938:0x93B] = bytes(3)
    put(0xFC, "I", 0xFFFFFFFF)
    struct.pack_into("<f", output, 0x70, 8.0)
    struct.pack_into("<Q", output, 0xA0, 0xFFFFFFFF)
    for offset in (0x270, 0x278, 0x280, 0x288, 0x290, 0x298, 0x2C0, 0x2C8):
        put(offset, "d", -1.0)
    data[0xB68:0xB6B] = bytes(3)
    data[0xB6D] = data[0xB71] = 0
    for offset in (0xB30, 0xB38, 0xB40, 0xB48, 0xB50):
        put(offset, "d", 65535.0)
    put(0x30, "2dIIB", 3.0, 3.0, 0, 0, 0)
    data[0xD38:0xD40] = border_default
    data[0xD40] = 0
    data[0xD48:0xD68] = bytes(32)


def reset_processing(data, output, border_default):
    position = data[0xA8:0xE10]
    reset_position(position, output, border_default)
    data[0xA8:0xE10] = position
    struct.pack_into("<I", data, 0x143C, 0)
    legacy = LegacyDigital(data[0xE18:0xE4C])
    legacy.reset()
    data[0xE18:0xE4C] = legacy.data
    struct.pack_into("<2I", data, 0x1470, 10, 10)
    saved = data[0x54:0x58]
    data[0x4C:0x5C] = bytes(16)
    data[0x8C:0xA8] = bytes(28)
    for offset in range(0x5C, 0xA4, 8):
        struct.pack_into("<2I", data, offset, 3, 3)
    data[0x58] = 7
    data[0x54:0x58] = saved
