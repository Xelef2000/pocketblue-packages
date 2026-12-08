"""Binary32 arccosine for pen phase differences (round-to-nearest).

Numeric result only: does not emulate FP exception flags or alternate FPCR modes.
"""

import math
import struct


def f32(value):
    return struct.unpack("<f", struct.pack("<f", value))[0]


def from_bits(value):
    return struct.unpack("<f", struct.pack("<I", value))[0]


def bits(value):
    return struct.unpack("<I", struct.pack("<f", value))[0]


def acos_bits(word):
    absolute = word & 0x7FFFFFFF
    if absolute > 0x7F800000:
        return word | 0x00400000
    x = from_bits(word)
    hi, lo = from_bits(0x3FC90FDA), from_bits(0x33A22168)
    pi = from_bits(0x40490FDA)
    if absolute >= 0x3F800000:
        if absolute == 0x3F800000:
            return bits(f32(f32(lo + lo) + pi)) if word >> 31 else 0
        return 0x7FC00000
    if absolute <= 0x32800000:
        return bits(f32(lo + hi))

    def ratio(z):
        p = f32(z * from_bits(0xBC0DD36B))
        p = f32(p + from_bits(0xBD2F13BA))
        p = f32(z * p)
        p = f32(p + from_bits(0x3E2AAA75))
        p = f32(z * p)
        q = f32(f32(z * from_bits(0xBF34E5AE)) + 1.0)
        return f32(p / q)

    if absolute < 0x3F000000:
        r = ratio(f32(x * x))
        return bits(f32(f32(f32(lo - f32(r * x)) - x) + hi))
    if word >> 31:
        z = f32(f32(x + 1.0) * 0.5)
        s = f32(math.sqrt(z))
        w = f32(f32(s * ratio(z)) - lo)
        return bits(f32(pi - f32(2.0 * f32(s + w))))
    z = f32(f32(1.0 - x) * 0.5)
    s = f32(math.sqrt(z))
    df = from_bits(bits(s) & 0xFFFFF000)
    c = f32(f32(z - f32(df * df)) / f32(s + df))
    return bits(f32(2.0 * f32(f32(f32(s * ratio(z)) + c) + df)))


def acos(value):
    return from_bits(acos_bits(bits(value)))
