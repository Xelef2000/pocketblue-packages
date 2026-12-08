"""Unmatched-track eligibility and stable nearest-candidate selection."""
from touch_geometry import f32


def needs_match(consumed, status):
    return consumed == 0 and status not in (0, 4, 5)


def candidate_distance(position, prediction, consumed, eligible, best):
    if consumed != 0 or eligible != 1:
        return None
    x, y = (f32(a-b) for a,b in zip(position,prediction))
    value = f32(f32(x*x)+f32(y*y))
    return value if value < best else None
