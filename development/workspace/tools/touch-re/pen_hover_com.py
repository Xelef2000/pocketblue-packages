"""Five-antenna hover centroid with native binary32 rounding."""

import math
from pen_acos import f32


def hover_com(powers, starts):
    weights = []
    for axis in powers:
        magnitudes = [int(f32(math.sqrt(f32(value)))) for value in axis]
        floor = min(magnitudes)
        weights.append([value - floor for value in magnitudes])
    if any(sum(axis) == 0 for axis in weights):
        return None
    result = []
    for axis, start in zip(weights, starts):
        terms = [
            f32(value * (((start + i + 2 + 128) & 255) - 128))
            for i, value in enumerate(axis)
        ]
        total = terms[0]
        for term in terms[1:]:
            total = f32(total + term)
        result.append(f32(total / f32(sum(axis))))
    return result
