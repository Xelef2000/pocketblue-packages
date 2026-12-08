"""Combine analog pressure with confidence-gated digital bits."""

import math
import struct
from pen_acos import f32


def combine_pressure(result, source, squared_threshold):
    threshold = (
        f32(math.sqrt(squared_threshold)) if squared_threshold >= 0 else math.nan
    )
    values = struct.unpack_from("<6i", source, 0x2A0)
    magnitude = [f32(abs(value)) for value in values]
    bits = source[0x2C0:0x2C6]
    initial = struct.unpack_from("<H", result)[0]

    def finish(pressure, contact):
        struct.pack_into("<H", result, 0, pressure & 65535)
        struct.pack_into("<I", result, 4, contact)

    if source[0x316]:
        if not source[0x318]:
            finish(0, 0)
            return
        pressure = 65535
        if all(threshold < value for value in magnitude):
            pressure = (
                bits[0] << 9
                | bits[1] << 8
                | (bits[2] & 1) << 7
                | (bits[3] & 3) << 6
                | (bits[4] & 7) << 5
                | (bits[5] & 15) << 4
            )
        finish(pressure, 2)
        return
    adjusted = initial
    skip = False
    if threshold < magnitude[0]:
        partial = bits[0] << 3
        if magnitude[1] <= threshold:
            decoded = (partial & 255) | 4
        else:
            partial |= bits[1] << 2
            if magnitude[2] <= threshold:
                decoded = (partial & 255) | 2
            else:
                partial |= bits[2] << 1
                decoded = (
                    ((partial & 255) | 1)
                    if magnitude[3] <= threshold
                    else (bits[3] | (partial & 255))
                )
    elif threshold < magnitude[1]:
        decoded = 8
    elif not threshold < magnitude[2]:
        decoded = 0
        skip = True
    else:
        decoded = 8
    if not skip:
        if initial == 256:
            if decoded == 15 and bits[4] and bits[5]:
                finish(1024, 1)
                return
            adjusted = 255
        low = (adjusted & 0xE0) + decoded
        high = ((adjusted & 0xE0) | 16) + decoded
        chosen = (
            low
            if (abs(low - adjusted) & 65535) <= (abs(high - adjusted) & 65535)
            else high
        )
        delta = (chosen & 65535) - adjusted
        if delta < 8:
            adjusted = chosen if delta > -8 else chosen + 16
        elif (chosen & 65535) > 15:
            adjusted = chosen - 16
    pressure = (bits[4] & 127) << 1 | bits[5] | (adjusted << 2)
    contact = 1
    if (
        any(threshold < value for value in magnitude[:3])
        and decoded == 0
        and struct.unpack_from("<i", source, 0x2E8)[0] < 2
        and not bits[4]
        and not bits[5]
    ):
        contact = 2 if initial else 0
    finish(pressure, contact)
