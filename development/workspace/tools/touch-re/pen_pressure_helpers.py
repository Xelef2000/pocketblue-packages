"""Pressure-stage input preparation and output transfer with native sentinels."""

import struct


def prepare_pressure(data, process, digital, source, result, region, source_address):
    result[:0x28C] = source[0x7C:0x308]
    state = struct.unpack_from("<I", data, 0x70)[0]
    result[0x314] = int(state not in (2, 3, 4) and data[0xA4] == 0)
    result[0x317] = int(state not in (2, 3, 4))
    result[0x316] = int(data[0xA4] == 1)
    for target, origin, count in (
        (0x2F0, 0x78, 8),
        (0x2F8, 0x84, 4),
        (0x319, 0xEF, 2),
        (0x2D8, 0xC4, 12),
        (0x300, 0x88, 8),
        (0x308, 0xA0, 4),
        (0x311, 0xF4, 1),
        (0x312, 0xE4, 1),
        (0x2D4, 0xD8, 4),
        (0x30C, 0x18, 4),
        (0x2E8, 0xD4, 4),
    ):
        result[target : target + count] = process[origin : origin + count]
    struct.pack_into("<2Q", result, 0x290, source_address + 0x558, source_address + 7)
    result[0x2A0:0x2D4] = digital[:0x34]
    result[0x318] = data[0x1698]
    result[0x315] = data[0x48]
    result[0x31B] = 1 if source[0x30C + region] else source[0x434 + region]
    for target, origin, count in (
        (0x310, 0x1A, 1),
        (0x2E4, 0x19, 1),
        (0x2EC, 0x34, 2),
        (0x330, 0x2C, 2),
        (0x333, 0x20, 1),
        (0x458, 0x28, 4),
    ):
        result[target : target + count] = source[origin : origin + count]
    result[0x31C] = int(source[6] == 1)
    result[0x332] = data[0x1699]
    result[0x454:0x458] = data[0x1690:0x1694]
    result[0x334:0x454] = data[0x1570:0x1690]


def handle_pressure(data, process, result):
    pressure = struct.unpack_from("<H", result)[0]
    if 4096 < pressure < 65535:
        struct.pack_into("<H", result, 0, 4096)
    process[0x74:0x76] = result[:2]
    process[0xDE] = result[2]
    if result[0x31]:
        for target, origin, count in (
            (0x78, 0x14, 8),
            (0x80, 0x1C, 8),
            (0xC4, 8, 12),
            (0x90, 0x1C, 8),
            (0x98, 0x1C, 8),
            (0xEF, 0x33, 2),
        ):
            process[target : target + count] = result[origin : origin + count]
        if result[0x36]:
            data[0x1570:0x1600] = result[0x38:0xC8]
    for target, origin, count in (
        (0xE4, 0x30, 1),
        (0xE6, 0x31, 1),
        (0xEC, 0x32, 1),
        (0xD8, 4, 4),
        (0xF4, 0x35, 1),
    ):
        process[target : target + count] = result[origin : origin + count]
    process[0xF1] = 0
    if result[0x35]:
        process[0x78:0x80] = b"\xff" * 8
        struct.pack_into("<2I", process, 0xC4, 5, 5)
