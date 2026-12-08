"""Transfer position solver auxiliary state without native orchestration."""

import struct


def create_aux(
    obj, coordinates, auxiliary, source, output, centers, alternate, force, raw
):
    def copy(dst, src, count, buf=obj):
        auxiliary[dst : dst + count] = buf[src : src + count]

    copy(0x600, 0x30, 0x19)
    for dst, src, count in (
        (0x620, 0xA10, 0x120),
        (0x740, 0x168, 0x48),
        (0x788, 0x120, 0x48),
        (0x7D0, 0x1F8, 0x48),
        (0x818, 0x1B0, 0x48),
        (0x860, 0x6E0, 0x50),
        (0x8B0, 0x730, 0x90),
        (0x940, 0x270, 0x60),
        (0x9A0, 0x2D0, 0x410),
        (0xDB0, 0xB68, 6),
    ):
        copy(dst, src, count)
    auxiliary[:0x600] = raw
    auxiliary[0xDB8:0xDF0] = bytes(0x38)
    auxiliary[0xE20:0xE30] = bytes(16)
    copy(0xDF0, 0x10, 16, coordinates)
    copy(0xE00, 0x9E0, 16)
    copy(0xE10, 0x40, 16, coordinates)
    auxiliary[0xE6A] = 0
    auxiliary[0xE40:0xE42] = bytes(2)
    copy(0xE44, 0xE8, 8)
    auxiliary[0xE54:0xE56] = centers
    auxiliary[0xE56:0xE58] = alternate
    struct.pack_into("<2I", auxiliary, 0xE58, 2, 2)
    for dst, src in (
        (0xE62, 0x26C),
        (0xE64, 0x268),
        (0xE66, 0x26E),
        (0xE68, 0x26A),
        (0xE60, 0xD2C),
    ):
        copy(dst, src, 2)
    if force & 1:
        auxiliary[0xE40:0xE42] = b"\1\1"
        struct.pack_into("<2I", auxiliary, 0xE44, 1, 1)
    copy(0xE4C, 0x6C, 8, output)
    struct.pack_into("<I", auxiliary, 0xE70, 3)


def store_aux(obj, auxiliary, source, output, enabled, raw):
    def copy(dst, src, count, axis=0, stride=0, source_stride=None):
        dst += axis * stride
        src += axis * (stride if source_stride is None else source_stride)
        obj[dst : dst + count] = auxiliary[src : src + count]

    for axis in range(2):
        if not enabled[axis]:
            continue
        for dst, src, count, stride in (
            (0xA10, 0x620, 0x48, 0x48),
            (0x168, 0x740, 0x24, 0x24),
            (0x120, 0x788, 0x24, 0x24),
            (0x6E0, 0x860, 0x28, 0x28),
            (0x730, 0x8B0, 0x48, 0x48),
            (0x270, 0x940, 0x10, 0x10),
            (0xE8, 0xE44, 4, 4),
            (0xA00, 0xDC0, 8, 8),
            (0xB80, 0xDD0, 8, 8),
            (0x9E0, 0xE00, 8, 8),
            (0x26C, 0xE62, 1, 1),
            (0x268, 0xE64, 1, 1),
            (0x26E, 0xE66, 1, 1),
            (0x26A, 0xE68, 1, 1),
        ):
            copy(dst, src, count, axis, stride)
        if obj[0xD2F] or auxiliary[0x618]:
            copy(0x30, 0x600, 8, axis, 8)
        if struct.unpack_from("<I", auxiliary, 0xE58 + axis * 4)[0] != 2:
            struct.pack_into("<2I", obj, 0xE8, 5, 5)
            offset = (
                0x60
                if struct.unpack_from("<I", auxiliary, 0xE58 + axis * 4)[0]
                else 0x64
            )
            count = (struct.unpack_from("<I", obj, offset)[0] + 1) & 0xFFFFFFFF
            struct.pack_into("<I", obj, offset, count)
        start = 0x300 if axis == 0 else 0
        raw[start : start + 0x300] = auxiliary[start : start + 0x300]
    if any(enabled):
        if auxiliary[0xE6A]:
            output[0x64:0x6C] = auxiliary[0xDB8:0xDC0]
            output[0x81] = auxiliary[0xE6A]
        obj[0xB71] = int(bool(auxiliary[0xE6A]))
        if auxiliary[0xE6B]:
            output[0x87] = 1
            output[0x88:0xD0] = obj[0x168:0x1B0]
            output[0xD0:0x118] = obj[0x120:0x168]
        copy(0x2D0, 0x9A0, 0x410)
        copy(0xB68, 0xDB0, 6)
        copy(0x40, 0x610, 9)
