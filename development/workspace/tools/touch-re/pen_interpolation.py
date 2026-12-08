"""Bounded independent reference for pen position/pressure interpolation.

Counter distances wrap modulo 256. This leaf does not reconstruct the caller's
history, missing-report detection, triangle logic or output scheduling.
"""
import math
from pen_pressure import f32


def i32(value):
    return (value + (1 << 31)) % (1 << 32) - (1 << 31)


def interpolate(previous, origin, current, counters):
    """Return XY/pressure for (origin, previous, current, target) counters.

    XY are integer coordinates; pressure is a normalized float. Degenerate
    history is rejected rather than attempting to emulate NaN conversions.
    """
    if len(counters) != 4 or any(type(v) is not int or not 0 <= v <= 255 for v in counters):
        raise ValueError('Expected four byte counters')
    for point in (previous, origin, current):
        if len(point) != 3 or any(type(v) is not int or abs(v) > 1 << 20 for v in point[:2]):
            raise ValueError('Expected bounded integer XY and normalized pressure')
        if not math.isfinite(point[2]) or not 0 <= point[2] <= 1:
            raise ValueError('Pressure outside [0, 1]')
    base, old, new, target = counters
    a, b, t = ((v - base) % 256 for v in (old, new, target))
    product = b * a * (a - b)
    denominator = i32(-2 * (a - b) * product)
    if product == 0 or denominator == 0:
        raise ValueError('Degenerate interpolation history')

    def axis(old_value, origin_value, new_value):
        p, o, n = map(f32, (old_value, origin_value, new_value))
        if p == n:
            return n
        u = f32(f32(n - o) * f32(a))
        v = f32(f32(o - p) * f32(b))
        shape = f32(f32(f32(o + o) + p) + f32(n * -3.0))
        linear = f32(f32(f32(shape * f32(b * a)) + f32(u * f32(a))) - f32(v * f32(b)))
        linear = f32(linear / f32(i32(product * 2)))
        cubic = f32(f32(v + u) / f32(denominator))
        delta = f32(t - b)
        cubic = f32(f32(cubic * delta) * delta)
        return f32(f32(f32(linear + cubic) * delta) + n)

    x, y, pressure = (axis(*values) for values in zip(previous, origin, current))
    # ARM FCVTZS saturates finite values outside the signed 32-bit range.
    return (*(max(-(1 << 31), min((1 << 31) - 1, int(v))) for v in (x, y)),
            max(0.0, min(1.0, pressure)))
