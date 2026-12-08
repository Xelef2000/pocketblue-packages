"""Finite binary32 border threshold and backward-direction policy."""
from touch_geometry import f32


def border_threshold(bases, step, source, frame_flag, special, irregular,
                     pending, movement_extra, current, previous):
    value = bases[2 if special == 1 else 1 if source == 1 or frame_flag == 1 else 0]
    if irregular >= 2:
        value = f32(value + f32(step * f32(irregular)))
    elif pending == 1:
        value = f32(value + step)
    if movement_extra == 1:
        dx, dy = [abs(f32(a-b)) for a, b in zip(current, previous)]
        value = f32((dx if dx > dy else dy) + value)
    return value


def backward_direction(current, previous, older, mask, blocked, per_step, total):
    for bit, axis, sign in ((1, 0, 1), (4, 0, -1), (2, 1, 1), (8, 1, -1)):
        if not mask & bit:
            continue
        first = sign * f32(current[axis]-previous[axis])
        second = sign * f32(previous[axis]-older[axis])
        span = sign * f32(current[axis]-older[axis])
        if (first >= per_step and second >= per_step) or (span >= total and blocked == 0):
            return bit
    return 0
