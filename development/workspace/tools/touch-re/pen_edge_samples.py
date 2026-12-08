"""Edge sample indices within caller-supplied, already selected signal windows.

Indices are not clamped: wrapping and signed-byte conversions are part of the
observed arithmetic. The caller must validate them against its window storage.
This does not select the physical region or construct the signal windows.
"""
from dataclasses import dataclass


def _signed_byte(value):
    return ((value + 128) & 255) - 128


@dataclass(frozen=True)
class EdgeSamples:
    low: bool
    high: bool
    offset: int
    tip: tuple
    cross_tip: tuple
    ring: tuple
    far_ring: int


def select_samples(antenna, lower, upper, tip_window_antenna, ring_window_antenna):
    for value in (antenna, lower, upper, tip_window_antenna, ring_window_antenna):
        if type(value) is not int or not 0 <= value <= 255:
            raise ValueError('Expected unsigned-byte antenna indices')
    distance = _signed_byte(antenna - lower)
    center = antenna - tip_window_antenna + 4
    low = distance < 2
    if low:
        offset = -distance
        neighbor = 1 - distance
    else:
        offset = upper - antenna
        neighbor = offset - 1
    ring_low = ring_window_antenna - lower
    ring_high = upper - ring_window_antenna
    if _signed_byte(ring_low) > 3:
        ring_offset, far = ring_high, ring_high + 3
    else:
        ring_offset, far = -ring_low, 5 - ring_low
    center_signed = _signed_byte(center)
    ring_start = _signed_byte(ring_offset) + 3
    return EdgeSamples(
        low, not low, offset & 255,
        (_signed_byte(offset) + center_signed, (neighbor + center) & 255),
        (center_signed - 1, center_signed, center_signed + 1),
        (ring_start, ring_start + 1, ring_start + 2), far & 255)
