"""Independent bounded edge-position conversion; coefficients are caller data."""
import math

from pen_voltage_average import f32


def select_edge_mapping(low, high, antenna, bounds):
    if type(low) is not bool or type(high) is not bool:
        raise ValueError('Expected edge flags')
    if (len(bounds) != 2 or any(type(x) is not int or not 0 <= x <= 255
                               for x in (antenna, *bounds)) or bounds[0] > bounds[1]):
        raise ValueError('Invalid antenna bounds')
    if not (low or high):
        return None
    # Low wins table selection if both flags are set, but high still supplies
    # the negative direction. Preserve this behavior rather than normalizing it.
    slot = (0 if antenna == bounds[0] else 6) if low else (3 if antenna == bounds[1] else 9)
    return slot, -1. if high else 1.


def edge_position(antenna, direction, ratio, coefficients):
    if (type(antenna) is not int or not 0 <= antenna <= 255 or direction not in (-1., 1.)
            or len(coefficients) != 2 or not math.isfinite(ratio) or abs(ratio) > 1e6
            or any(not math.isfinite(x) or abs(x) > 1e6 for x in coefficients)):
        raise ValueError('Unverified edge-position input')
    slope, intercept = map(f32, coefficients)
    delta = float(slope) * ratio + float(intercept)
    limit = float(f32(.6))
    if abs(delta) > limit:
        delta = limit if delta > 0 else -limit
    return direction * delta + float(antenna)
