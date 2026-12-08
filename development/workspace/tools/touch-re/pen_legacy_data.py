"""Legacy pulse-word framing, parity and retained three-bit data fragments."""

import struct


def add_bit(word, count, pulse):
    if pulse == 2:
        return True, 0, 0
    if pulse in (3, 4):
        return True, ((word << 1) | (pulse == 4)) & 65535, (count + 1) & 65535
    return False, word, count


def parse_data(data):
    """Update an owned 28-byte data record, preserving rejected words verbatim."""
    result = bytearray(data)
    word = struct.unpack_from("<H", result, 8)[0]
    bit = lambda n: (word >> n) & 1
    checks = ((6, 7, 9), (6, 8, 9), (6, 7, 8), (10, 11, 13), (10, 12, 13), (10, 11, 12))
    if any(bit(i) != (bit(a) ^ bit(b) ^ bit(c)) for i, (a, b, c) in enumerate(checks)):
        return result
    fragment = (word >> 6) & 7
    index = (word >> 9) & (15 if bit(13) else 3)
    offset, fmt = (
        (0, "<2I") if bit(13) else ((0xC, 0x10, 0x18, 0x14)[(word >> 11) & 3], "<2H")
    )
    value, mask = struct.unpack_from(fmt, result, offset)
    shift = (index * 3) & 31
    shifted = (fragment << shift) & 0xFFFFFFFF
    flag = 1 << index
    if mask & flag:
        if value & ((7 << shift) & 0xFFFFFFFF) == shifted:
            return result
        value, mask = shifted, flag
    else:
        value, mask = value | shifted, mask | flag
    limit = 0xFFFFFFFF if bit(13) else 65535
    struct.pack_into(fmt, result, offset, value & limit, mask & limit)
    return result
