"""Independent numeric/state conversion at the tracker-to-reporter boundary.

This does not select contacts, assign IDs, route panels, or implement tracking.
"""
import math


def floor_i32(value):
    """AArch64 FCVTMS signed-word result (not its floating status flags)."""
    if math.isnan(value):
        return 0
    if value >= 2147483647:
        return 2147483647
    if value <= -2147483648:
        return -2147483648
    return math.floor(value)


def report_fields(geometry, state, release):
    if len(geometry) != 4 or not 0 <= state <= 255 or not 0 <= release <= 255:
        raise ValueError('Expected four geometry values and two bytes')
    status = 0 if release == 1 else (7 if state == 0 else 2)
    return status, tuple(floor_i32(v) for v in geometry)
