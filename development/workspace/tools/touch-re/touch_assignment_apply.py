"""Detection-stage assignment decisions, independent of tracker storage."""
from touch_geometry import f32


def first_assignment(marks):
    return next((i for i, value in enumerate(marks) if value == 1), None)


def squared_limit(rows, detections, flags, normal, special):
    limit = special if rows == detections == 1 and flags == (1, 1) else normal
    return f32(limit * limit)


def needs_new_track(previous, detected, limit):
    dx, dy = (f32(a-b) for a, b in zip(previous, detected))
    return f32(f32(dx*dx) + f32(dy*dy)) >= limit
