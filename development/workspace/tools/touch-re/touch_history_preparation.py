"""Backward-history startup policy, border mask and sample spacing."""
import math
from touch_geometry import f32


def preparation_route(mode, source, frame_flag, current, previous, bounds):
    if mode != 0:
        return 'direction'
    if source == 0 and (current[0] in (0., bounds[0]) or current[1] in (0., bounds[1])):
        return 'finished'
    if frame_flag == 1 or (0. < previous[0] < bounds[0] and 0. < previous[1] < bounds[1]):
        return 'threshold'
    return 'seed'


def border_mask(current, previous, bounds, threshold):
    dx, dy = (f32(a-b) for a, b in zip(current, previous))
    x, y = previous
    return (int(x <= f32(threshold+dx)) |
            (int(y <= f32(threshold+dy)) << 1) |
            (int(f32(bounds[0]-x) <= f32(threshold-dx)) << 2) |
            (int(f32(bounds[1]-y) <= f32(threshold-dy)) << 3))


def interpolation_count(previous, older, border):
    def distance(a, b):
        dx, dy = (f32(x-y) for x, y in zip(a, b))
        return f32(math.sqrt(f32(f32(dx*dx)+f32(dy*dy))))
    span, step = distance(older, border), distance(previous, older)
    # ARM FCVTZS maps NaN to zero and positive overflow/infinity to INT_MAX.
    if step == 0.:
        whole = 0 if span == 0. else 0x7fffffff
    else:
        whole = min(int(f32(span/step)), 0x7fffffff)
    return 2 if whole > 3 else whole-1


def interpolation_step(first, last, accumulated, count):
    denominator = f32(count+1)
    return tuple(f32(v+f32(f32(b-a)/denominator))
                 for a, b, v in zip(first, last, accumulated))
