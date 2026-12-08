"""Explicit scalar resets for reconstructed pen postprocessing stages."""

import struct


def digital_reset(data):
    data = bytearray(data)
    data[0x28:0xA9] = bytes(0x81)
    data[0xAC:0xB5] = bytes(9)
    data[0xBC:0xBE] = bytes(2)
    struct.pack_into("<I", data, 0xB8, 1)
    struct.pack_into("<I", data, 0xC8, 0)
    struct.pack_into(
        "<I", data, 0x18, (struct.unpack_from("<I", data, 0x18)[0] + 1) & 0xFFFFFFFF
    )
    return data


def zero_force_reset(data):
    data = bytearray(data)
    for begin, end in ((0xF4, 0x100), (0x8E, 0x92), (0x58, 0x5C), (0x78, 0x8D)):
        data[begin:end] = bytes(end - begin)
    data[0x110] = 0
    struct.pack_into("<I", data, 0x114, 0x7F7FFFFF)
    return data


def border_reset(data):
    data = bytearray(data)
    data[0x109:0x10B] = bytes(2)
    data[0x22:0x26] = bytes(4)
    return data
