"""Binary32 moments and calibrated voltage feature construction."""

import math
from pen_pressure import f32


def divide(a, b):
    if not b:
        if not a or math.isnan(a):
            return float("nan")
        return math.copysign(float("inf"), a * math.copysign(1.0, b))
    return f32(a / b)


def total(values):
    out = 0.0
    for x in values:
        out = f32(out + x)
    return out


def moments(values, previous):
    out = list(previous)
    for ring in range(2):
        for axis in range(2):
            v = values[ring * 18 + axis * 9 : ring * 18 + axis * 9 + 9]
            mass = total(v)
            first = f32(f32(v[1] + f32(v[0] * 0.0)) + 0.0)
            first = f32(first + f32(v[2] + v[2]))
            for i in range(3, 9):
                first = f32(first + f32(v[i] * i))
            center = divide(first, mass)
            delta = [f32(i - center) for i in range(9)]
            terms = [f32(f32(d * d) * x) for d, x in zip(delta, v)]
            variance = total(terms)
            start = ring * 10 + axis * 5
            out[start : start + 3] = [mass, f32(center - 4.0), divide(variance, mass)]
            if not ring:
                cubes = [f32(f32(d * d) * d) for d in delta]
                out[start + 3] = divide(
                    total(f32(c * v) for c, v in zip(cubes, v)), mass
                )
                out[start + 4] = divide(
                    total(f32(f32(d * c) * x) for d, c, x in zip(delta, cubes, v)), mass
                )
    return out


def features(m, offsets):
    return [
        m[0],
        m[5],
        *m[1:5],
        *m[6:10],
        f32(f32(m[11] - m[1]) + f32(offsets[0])),
        f32(f32(m[16] - m[6]) + f32(offsets[1])),
        m[12],
        m[17],
    ]


def quadratic(v):
    out = (
        [v[0], v[1]]
        + [f32(v[0] * x) for x in v[2:]]
        + [f32(v[1] * x) for x in v[2:]]
        + [0.0] * 156
    )
    index = 26
    for i in range(12):
        for j in range(i, 12):
            for amplitude in range(2):
                out[index + amplitude * 78] = f32(
                    f32(v[amplitude] * v[i + 2]) * v[j + 2]
                )
            index += 1
    return out
