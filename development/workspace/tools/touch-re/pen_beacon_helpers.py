"""Beacon input/output marshaling and measured complex-power extraction."""

import struct


def prepare_beacon(data, source, process, result, region, obj_address, source_address):
    mode = source[0x18]
    if mode > 7 or not 0 <= region <= 255:
        raise ValueError("invalid beacon mode/region")
    result[:4] = process[0x18:0x1C]
    result[4:0x290] = source[0x7C:0x308]
    for target, offset in (
        (0x290, 0x558),
        (0x298, 7),
        (0x2B0, 0x12E0),
        (0x2B8, 0x12E2),
    ):
        struct.pack_into("<Q", result, target, source_address + offset)
    for target, offset in ((0x2A0, 0x4C), (0x2A8, 0x38), (0x2D8, 0x18)):
        struct.pack_into("<Q", result, target, obj_address + offset)
    for target, origin, count in (
        (0x308, 0x1A, 1),
        (0x309, 0x19, 1),
        (0x30A, 0x18, 1),
        (0x30E, 0x20, 1),
        (0x2D0, 0x10, 4),
        (0x2D4, 0xC, 4),
        (0x30F, 0x2C, 2),
        (0x314, 0xBD8, 8),
        (0x31C, 0x34, 2),
        (0x444, 0x37, 1),
        (0x2E0, 0x12E4, 4),
    ):
        result[target : target + count] = source[origin : origin + count]
    result[0x30B] = 0
    result[0x30C] = data[0x48]
    result[0x30D] = source[0x434 + region] if source[0x30C + region] else 0
    result[0x311] = int(source[6] == 1)
    result[0x2E4 + mode * 4 : 0x2E8 + mode * 4] = data[
        0x80 + mode * 4 : 0x84 + mode * 4
    ]
    result[0x31E] = data[0x1699]
    result[0x31F] = data[0x1698]
    result[0x440:0x444] = data[0x1690:0x1694]
    result[0x320:0x440] = data[0x1570:0x1690]


def handle_beacon(data, process, result):
    for target, source, count in (
        (0x78, 0x50, 8),
        (0x90, 0x58, 8),
        (0x98, 0x58, 8),
        (0xA0, 0x60, 4),
        (0x88, 0x68, 8),
        (0x80, 0x58, 8),
        (0xEE, 0x87, 1),
        (0xC4, 0x78, 12),
        (0xDE, 0x64, 1),
        (0xEF, 0x88, 6),
        (0x179, 0x120, 1),
        (0xE4, 0x86, 1),
        (0xA8, 0x70, 8),
        (0x20, 0, 80),
    ):
        process[target : target + count] = result[source : source + count]
    if result[0x8E]:
        data[0x1570:0x1600] = result[0x90:0x120]
    if struct.unpack_from("<I", process, 0xB4)[0] == 6:
        process[0xE1] = result[0x85]


def copy_beacon(source, result):
    for target, offset in ((8, 0x558), (0, 0x858)):
        real = struct.unpack_from("<h", source, offset + 0x10)[0]
        imag = struct.unpack_from("<h", source, offset + 0x22)[0]
        struct.pack_into(
            "<I2h", result, target, (real * real + imag * imag) & 0xFFFFFFFF, real, imag
        )
