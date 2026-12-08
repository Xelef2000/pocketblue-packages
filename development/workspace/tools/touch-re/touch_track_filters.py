"""Independent track size/coordinate filters and bounded movement history.

Inputs are decoded binary32 values and caller-supplied tuning. No matching,
Kalman prediction, or coefficient-selection logic is included.
"""
from touch_geometry import f32


def blob_size(previous, bounds, alpha, enabled, valid):
    if valid != 1:
        return tuple(previous)
    x0, y0, x1, y1 = bounds
    measured = (float((x1-x0+1) & 65535), float((y1-y0+1) & 65535))
    if enabled == 0:
        return measured
    complement = f32(1.-alpha)
    return tuple(f32(f32(m*alpha)+f32(p*complement)) for m, p in zip(measured, previous))


def coordinate_iir(current, previous, alpha, enabled):
    if enabled != 1:
        return tuple(current)
    return tuple(f32(c*(1.-alpha)+f32(p*alpha)) for c, p in zip(current, previous))


def movement_rectangle(rectangle, position):
    x0, y0, x1, y1 = rectangle
    x, y = position
    # On equality (including signed zero), choose the incoming position.
    return (x0 if x0 < x else x, y0 if y0 < y else y,
            x1 if x1 > x else x, y1 if y1 > y else y)


def distance_bucket(counter, first, second, distance, period, half_period):
    counter = (counter+1) & 255
    if counter == half_period:
        first = 0.
    if counter == period:
        second, counter = 0., 0
    if first < distance:
        first = distance
    if second < distance:
        second = distance
    return counter, first, second, first if counter < half_period else second
