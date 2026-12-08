"""High-frequency ink/hover centroid indication and retained threshold."""

import math
import struct
from pen_acos import f32


def highfreq_hover(data, source, profile, config, database, peaks):
    get = lambda buf, off, fmt: struct.unpack_from(fmt, buf, off)[0]
    put = lambda off, fmt, value: struct.pack_into(fmt, data, off, value)
    if source[0x2B0] not in (1, 2):
        return
    if any(
        (peaks[axis] & 255) in data[0xD4 + axis * 2 : 0xD6 + axis * 2]
        for axis in range(2)
    ):
        put(0xE0, "<I", 0)
        return
    time = get(source, 0x2A8, "<I")
    identity = get(source, 0x2AC, "<I")
    vendor = source[0x2B7]
    if (
        ((time - get(data, 0xB5C, "<I")) & 0xFFFFFFFF) > 600000000
        or data[0xB60] != vendor
        or identity
        and get(data, 0xB64, "<I") != identity
    ):
        put(0xF4, "<I", get(profile, 4, "<I"))
        initial = f32(get(profile, 0, "<I"))
        if vendor and source[0x3F8] < 2:
            initial = f32(initial * get(database, 0x148 + vendor * 8, "<f"))
        put(0x100, "<f", initial)
    values = [
        f32(math.sqrt(f32(get(data, offset, "<I"))))
        for offset in (0x178, 0x174, 0x17C, 0x19C, 0x198, 0x1A0)
    ]
    magnitude = values[0]
    for value in values[1:]:
        magnitude = f32(magnitude + value)
    total = int(magnitude)
    count = get(data, 0xFC, "<I")
    if count < 10 and source[0x2B8] == 2:
        count += 1
        if count == 10:
            put(0xF4, "<I", get(data, 0xF8, "<I"))
    else:
        count = 0xFFFFFFFF
    put(0xFC, "<I", count)
    magnitude = f32(total)
    if (
        not source[0x2B9]
        and source[0x2B8] == 2
        and (not source[0x41] or source[0x45])
        and (not source[0x42] or source[0x46])
    ):
        alpha = get(config, 0x4BC, "<f")
        put(
            0x100,
            "<f",
            f32(
                f32(alpha * magnitude) + f32(get(data, 0x100, "<f") * f32(1.0 - alpha))
            ),
        )
        if count > 9 and total < get(data, 0xF4, "<I"):
            put(0xF8, "<I", total)
            put(0xFC, "<I", 0)
    put(0xB5C, "<I", time)
    data[0xB60] = vendor
    if identity:
        put(0xB64, "<I", identity)
    threshold = get(data, 0xF4, "<I")
    if get(data, 0xE0, "<I") == 1:
        if magnitude < f32(get(config, 0x4B4, "<f") * f32(threshold)):
            put(0xE0, "<I", 0)
    elif f32(get(config, 0x4B8, "<f") * f32(threshold)) < magnitude:
        put(0xE0, "<I", 1)
    struct.pack_into("<I", database, 0x24, threshold)
