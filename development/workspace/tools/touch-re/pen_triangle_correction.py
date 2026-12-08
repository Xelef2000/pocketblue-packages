"""Portable triangle correction math, without method selection or statistics.

None means no correction: callers must leave their output storage unchanged.
Geometry differences wrap as signed32; floating operations use binary32.
"""
import math
from pen_pressure import f32
from pen_interpolation_correction import norm32, round_away, signed32


def triangle_correction(delta, previous_xy, xy, weight, complementary=False):
    for pair in (delta, previous_xy, xy):
        if len(pair) != 2 or any(type(v) is not int or not -2**31 <= v < 2**31 for v in pair):
            raise ValueError('Expected signed32 geometry pairs')
    if not math.isfinite(weight) or not 0 <= weight <= 100:
        raise ValueError('Unsupported correction weight')
    distance = norm32(delta)
    if not 5 < distance < 300:
        return None
    movement = norm32(tuple(signed32(a-b) for a, b in zip(xy, previous_xy)))
    allowance = f32(f32(weight) * movement)
    if not allowance < distance:
        return None
    ratio = f32(allowance / distance)
    if complementary:
        ratio = f32(1 - ratio)
    return tuple(round_away(f32(f32(v) * ratio)) for v in delta)
