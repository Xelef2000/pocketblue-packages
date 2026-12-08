"""Pressure curve arithmetic with explicitly supplied private profile constants."""

import math
import struct
from pen_pressure import f32


def signed_conversion(value):
    if math.isnan(value):
        return 0
    if value >= 0x7FFFFFFF:
        return 0x7FFFFFFF
    if value <= -0x80000000:
        return -0x80000000
    return int(value)


def ideal_inverse(pressure, coefficients):
    value = pressure if pressure < 32768 else pressure - 65536
    if value < 0:
        return 0.0
    c = coefficients[int(value >= 512)]
    square = f32(value * value)
    cube = f32(square * value)
    fourth = f32(cube * value)
    result = f32(value * c[0] + c[1])
    result = f32(c[2] * square + result)
    result = f32(c[3] * cube + result)
    return f32(c[4] * fourth + result)


def user_curve(value, profile):
    mode, a, b, c, d = struct.unpack("<I4h", profile)
    if mode == 0:
        return value
    if mode == 1:
        return f32(f32(a * value) + b)
    if mode == 2:
        denominator = signed_conversion(f32(f32(c * value) + d))
        if denominator == 0:
            return 1023.0
        numerator = f32(f32(a * value) + b)
        result = max(0.0, f32(numerator / f32(denominator)))
        return f32(signed_conversion(result) & 0xFFFFFFFF)
    raise ValueError("Unsupported pressure curve mode")


def adjust_pressure(pressure, profile, coefficients):
    if not 0 <= pressure <= 65535:
        raise ValueError("Pressure must be uint16")
    if struct.unpack_from("<I", profile)[0] == 0:
        value = float(pressure * 4)
    else:
        value = f32(
            min(1024.0, user_curve(ideal_inverse(pressure, coefficients), profile)) * 4
        )
    return signed_conversion(value + 0.5) & 65535
