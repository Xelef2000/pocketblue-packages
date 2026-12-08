"""Bounded nine-bin power-window reconstruction for a valid central antenna.

Coefficients are caller data. Raw output is zero outside the physical ROI;
the model-facing output extrapolates the boundary power with binary32 math.
Only ordinary nine-bin windows are supported, not malformed/sentinel layouts.
"""
import math
import struct


def f32(value):
    return struct.unpack('<f', struct.pack('<f', value))[0]


def power_window(real, imag, center, roi, coefficients):
    if len(real) != 9 or len(imag) != 9:
        raise ValueError('Expected nine complex bins')
    if any(type(x) is not int or not -32768 <= x <= 32767 for x in (*real, *imag)):
        raise ValueError('Expected signed-16 components')
    if (type(center) is not int or len(roi) != 2
            or any(type(x) is not int for x in roi)
            or not 0 <= roi[0] <= center <= roi[1] <= 122):
        raise ValueError('Unsupported physical window')
    if len(coefficients) != 2 or any(not math.isfinite(x) or not 0 <= x <= 2 for x in coefficients):
        raise ValueError('Unverified extrapolation coefficients')
    low, high = roi
    start = center-4
    powers = [a*a+b*b for a, b in zip(real, imag)]
    boundary = (powers[low-start] if start < low else
                powers[high-start] if center+4 > high else 0)
    scale = f32(boundary)
    cooked, raw = [], []
    for i, power in enumerate(powers):
        antenna = start+i
        if low <= antenna <= high:
            cooked.append(power)
            raw.append(power)
            continue
        if antenna < low:
            coefficient, shift = coefficients[0], low-antenna-1
        else:
            coefficient, shift = coefficients[1], antenna-center-1
        value = f32(f32(f32(coefficient)/f32(1 << shift))*scale)
        cooked.append(min(0xffffffff, max(0, int(value))))
        raw.append(0)
    return tuple(cooked), tuple(raw)
