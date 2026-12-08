"""Border-corruption history and recovery policy."""

import struct


def reset(data, defaults):
    data[:8] = defaults
    data[8] = 0
    data[0x10:0x30] = bytes(32)


def trigger(data, source, output, criterion, ring, enabled):
    status = struct.unpack_from("<2i", output, 0x6C)
    if 4 not in status or source[0x2B0] not in (1, 2) or not enabled & 1 or not data[8]:
        return 0
    history = struct.unpack_from("<4d", data, 0x10)
    if any(
        status[axis] == 4 and (history[axis] == -1 or history[axis + 2] == -1)
        for axis in range(2)
    ):
        return 0
    return 2 if criterion == 0 and output[0x85] else (~ring & 1)


def handle(output, auxiliary, scenario, kind, categories):
    struct.pack_into("<2I", scenario, 0, 2, 2)
    struct.pack_into("<2I", auxiliary, 0xE44, 2, 2)
    status = struct.unpack_from("<2i", output, 0x6C)
    if 4 not in status:
        return
    if not 0 <= kind < len(categories):
        raise ValueError("invalid border-history kind")
    result = tuple(categories[kind] if value == 4 else 1 for value in status)
    struct.pack_into("<2I", output, 0x6C, *result)
    struct.pack_into("<2I", auxiliary, 0xE4C, *result)


def update(data, values):
    struct.pack_into("<I", data, 0, 0)
    data[8] = 1
    data[0x10:0x30] = values


def history(data, kind):
    if kind not in (1, 2) or not data[8]:
        return struct.pack("<4d", -1.0, -1.0, -1.0, -1.0)
    if kind == 2:
        count = struct.unpack_from("<I", data)[0]
        if count == 0:
            count = struct.unpack_from("<I", data, 4)[0]
        count = (count - 1) & 0xFFFFFFFF
        struct.pack_into("<I", data, 0, count)
        if count == 0:
            data[8] = 0
    return bytes(data[0x10:0x30])


def new_position(data, auxiliary, kind, defaults):
    get = lambda offset: struct.unpack_from("<I", auxiliary, offset)[0]
    if get(0xE44) == 5 and get(0xE48) == 5:
        return
    damaged = [7 <= get(offset) <= 9 for offset in (0xE4C, 0xE50)]

    def value(offset):
        return bytes(auxiliary[offset : offset + 8])

    if not any(damaged):
        reset(data, defaults)
        if get(0xE70) == 1:
            update(data, value(0xDF0) + value(0xDF8) + bytes(16))
        return
    if damaged[0]:
        if kind == 1 and not data[8]:
            return
        x = value(0xE10)
        dx = bytes(data[0x20:0x28]) if kind == 1 else value(0xE20)
    else:
        x, dx = value(0xDF0), bytes(8)
    if damaged[1]:
        if kind == 1:
            if not data[8]:
                return
            x, dx = bytes(data[0x10:0x18]), bytes(data[0x20:0x28])
            y, dy = value(0xE18), bytes(data[0x28:0x30])
        else:
            y, dy = value(0xE18), value(0xE28)
    else:
        y, dy = value(0xDF8), bytes(8)
        if kind == 1 and not data[8]:
            return
    values = x + y + dx + dy
    if kind != 1:
        update(data, values)
    else:
        data[0x10:0x30] = values
