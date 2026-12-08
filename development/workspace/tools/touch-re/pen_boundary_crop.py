"""Independent bounded stroke/boundary intersection and drop decision.

Coordinates are internal units, not display pixels. This is not simple clamping:
an existing stroke is intersected with the boundary using its previous point.
The caller owns history updates and forward/backward prediction.
"""


def i32(value):
    return (value + 2**31) % 2**32 - 2**31


def quotient(numerator, denominator):
    if denominator == 0:
        return 0
    magnitude = abs(numerator) // abs(denominator)
    return i32(-magnitude if (numerator < 0) != (denominator < 0) else magnitude)


def crop_boundary(xy, previous, bounds, category, inner_margin, outer_margin,
                  *, started, prediction_enabled, previous_valid):
    """Return (XY, category, border mask, clear startup flags)."""
    if len(xy) != 2 or len(previous) != 2 or len(bounds) != 4:
        raise ValueError('Expected XY pairs and four boundaries')
    if any(type(v) is not int or abs(v) > 2**20 for v in (*xy, *previous, *bounds)):
        raise ValueError('Unbounded coordinates')
    if not bounds[0] <= bounds[1] or not bounds[2] <= bounds[3]:
        raise ValueError('Inverted boundaries')
    if category not in range(6) or any(type(v) is not int or not -32768 <= v <= 32767
                                     for v in (inner_margin, outer_margin)):
        raise ValueError('Unverified state or margins')
    x, y = xy
    px, py = previous
    lo_x, hi_x, lo_y, hi_y = bounds

    def bitmap(margin):
        return ((1 if x < lo_x + margin else 4 if hi_x - x < margin else 0) |
                (2 if y < lo_y + margin else 8 if hi_y - y < margin else 0))

    if (not started and prediction_enabled) or category == 0:
        return tuple(xy), 0, 0, True
    near = bitmap(inner_margin)
    if not near:
        return tuple(xy), category, 0, False
    outside = bitmap(-outer_margin)
    if outside or not previous_valid:
        return tuple(xy), 0, outside, True

    out_x, out_y = x, -1
    if near & 5:
        out_x = lo_x if near & 1 else hi_x
        out_y = y if x == px else i32(py + quotient(i32((out_x - px) * (y - py)), x - px))
        if out_y < lo_y:
            near = 2
        if out_y > hi_y:
            out_y = -1
    if out_y < lo_y:
        out_y = lo_y if near & 2 else hi_y
        out_x = x if y == py else quotient(i32((out_y - y) * px - (out_y - py) * x), py - y)
    return (out_x, out_y), category, 0, False
