"""Pen hover classification and magnitude-input preparation."""

import struct


def hover_height(left_power, right_power, mode, high, low):
    power = max(left_power, right_power)
    if mode not in (1, 2):
        high >>= 2
        low >>= 2
    return 0 if power > high else 1 if power > low else 2


def prepare_magnitudes(source, process_output, result, source_address, mode_table):
    mode = source[0x18]
    if mode >= len(mode_table):
        raise ValueError("pen mode outside magnitude lookup table")
    for target, offset in (
        (0, 0x558),
        (8, 7),
        (0x18, 0xB58),
        (0x28, 0x308),
        (0x30, 0x430),
        (0x38, 0x3C),
        (0x50, 0x7C),
    ):
        struct.pack_into("<Q", result, target, source_address + offset)
    struct.pack_into("<I", result, 0x44, source[0xB8])
    result[0x58] = source[0x12E8]
    result[0x41] = mode
    result[0x40] = mode_table[mode]
    result[0x48] = source[0x1A]
    result[0x10:0x14] = process_output[0x18:0x1C]
    result[0x5C:0x60] = source[0x28:0x2C]
    result[0x61] = source[0x20]
