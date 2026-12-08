"""Bounded pen antenna selection and phase-coherence scores."""

import math
import struct
from pen_acos import acos, f32, from_bits


def select_antennas(maximum, window, output, count):
    center = struct.unpack_from("<b", window, 0x2E)[0]
    start, end = max(center - 1, 0), min(maximum - 1, center + 1)
    if (start & 255) >= (end & 255):
        return False, count
    count = (end - start + 1) & 255
    if count > 3:
        raise ValueError("antenna selection exceeds three bounded neighbors")
    for i in range(count):
        slot = (start & 255) + 4 + i - center
        if not 0 <= slot < 9:
            raise ValueError("antenna selection outside DFT window")
        real = float(struct.unpack_from("<h", window, 8 + slot * 2)[0])
        imag = float(struct.unpack_from("<h", window, 0x1A + slot * 2)[0])
        norm = f32(f32(real * real) + f32(imag * imag))
        if norm == 0:
            return False, count
        inverse = f32(1.0 / f32(math.sqrt(norm)))
        struct.pack_into("<2f", output, i * 8, f32(inverse * real), f32(inverse * imag))
    return count > 1, count


def phase_differences(source, count):
    if not 0 <= count <= 3:
        raise ValueError("phase pair storage supports at most three antennas")
    values = struct.unpack_from("<18f", source)
    dots = []
    for i in range(count):
        for j in range(i + 1, count):
            dots.append(
                f32(
                    f32(values[i * 2] * values[j * 2])
                    + f32(values[i * 2 + 1] * values[j * 2 + 1])
                )
            )
    padded = dots + [0.0] * (3 - len(dots))
    maximum = padded[0] if padded[1] <= padded[0] else padded[1]
    maximum = maximum if padded[2] <= maximum else padded[2]
    a = b = c = maximum
    for value in dots:
        if value < c:
            c = value if b <= value else b
        if value < b:
            b = value if a <= value else a
        if value < a:
            a = value
    return tuple(acos(value) for value in (a, b, c))


def run_snr(raw, source):
    scores = [0.0] * 9
    if struct.unpack_from("<I", source, 12)[0] in (5, 6):
        return struct.pack("<9f", *scores)
    banks = 2 if source[9] and source[8] in (1, 2) else 1
    for bank in range(banks):
        for axis in range(2):
            selector = raw[0xD8C + 2 * bank + axis]
            if selector >= 16:
                raise ValueError("SNR DFT selector outside captured array")
            offset = (0x300 if axis == 0 else 0) + selector * 0x30
            normalized = bytearray(72)
            valid, count = select_antennas(
                source[0x10 + axis], raw[offset : offset + 0x30], normalized, 0
            )
            if valid:
                angle = phase_differences(normalized, count)[0]
                limit = from_bits(0x3FC90FDB)
                angle = limit if math.isnan(angle) else min(angle, limit)
                scores[bank * 2 + axis] = f32(f32(angle * f32(-0.63661975)) + 1.0)
    for target, left, right in ((4, 0, 1), (5, 2, 3), (6, 0, 2), (7, 1, 3), (8, 6, 7)):
        scores[target] = (
            scores[right] if scores[right] <= scores[left] else scores[left]
        )
    return struct.pack("<9f", *scores)
