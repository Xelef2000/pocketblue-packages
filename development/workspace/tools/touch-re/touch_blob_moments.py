"""Independent blob moment accumulation and union, not segmentation decisions.

The eight moments are two groups of (sum, squared sum, x moment, y moment).
Signal lookup and baseline step/floor are caller-provided parameters.
"""
import math
from touch_geometry import f32


def junction_moments(signal, baseline, step, x, y, floor=None):
    if not all(math.isfinite(v) for v in (signal, baseline, step)):
        raise ValueError('Nonfinite signal/baseline')
    if not (0 <= x <= 65535 and 0 <= y <= 65535):
        raise ValueError('Invalid junction coordinates')
    signal = f32(signal)
    adjusted = f32(signal-f32(f32(baseline)+f32(step)))
    if floor is not None:
        adjusted = max(adjusted, f32(floor))
    return tuple(v for weight in (adjusted, signal)
                 for v in (weight, f32(weight*weight), f32(weight*x), f32(weight*y)))


def add_moments(left, right):
    if len(left) != 8 or len(right) != 8:
        raise ValueError('Expected eight moments')
    return tuple(f32(a+b) for a, b in zip(left, right))


def union_bounds(left, right):
    return (min(left[0], right[0]), min(left[1], right[1]),
            max(left[2], right[2]), max(left[3], right[3]))
