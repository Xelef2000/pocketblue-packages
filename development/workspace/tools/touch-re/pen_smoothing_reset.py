"""Scalar smoothing reset and fixed four-state Kalman initialization matrices."""

import struct


def initial_matrices():
    diagonal = lambda n, value: [
        value if row == col else 0.0 for col in range(n) for row in range(n)
    ]
    return {
        0: (
            4,
            4,
            [
                1.0,
                0.0,
                0.0,
                0.0,
                0.0,
                1.0,
                0.0,
                0.0,
                0.8,
                0.0,
                0.8,
                0.0,
                0.0,
                0.8,
                0.0,
                0.8,
            ],
        ),
        0x18: (2, 4, [1.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0]),
        0x30: (4, 4, diagonal(4, 0.04)),
        0x48: (2, 2, diagonal(2, 0.4)),
        0x90: (4, 4, diagonal(4, 0.1)),
        0xD8: (4, 4, diagonal(4, 1.0)),
    }


def smoothing_scalars(data):
    data = bytearray(data)
    for off in (0x40, 0x70):
        struct.pack_into("<d", data, off, 65535.0)
    for off in (0x60, 0x90):
        struct.pack_into("<H", data, off, 65535)
    for dest, src in ((0x50, 0x48), (0x80, 0x78)):
        data[dest : dest + 8] = data[src : src + 8]
    for begin, end in (
        (0xA4, 0xA8),
        (0x18, 0x22),
        (0x238, 0x250),
        (0x38, 0x3A),
        (0x68, 0x6A),
        (0xA0, 0xA2),
        (0x24, 0x2D),
        (0x30, 0x38),
        (0x200, 0x204),
        (0x230, 0x238),
    ):
        data[begin:end] = bytes(end - begin)
    data[0xB8] = 1
    return data
