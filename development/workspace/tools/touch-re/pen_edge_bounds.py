"""Resolve edge bounds from caller-supplied physical topology.

The region lookup is lazy: non-stitched/first-region paths must not need a
second-region mapping. None denotes the stock invalid-region exit.
"""


def resolve_bounds(axis, antenna, mode, region_count, default_bounds, lookup_region, region_bounds):
    if type(axis) is not int or axis not in (0, 1):
        raise ValueError('Invalid axis')
    if type(antenna) is not int or not 0 <= antenna <= 255:
        raise ValueError('Invalid antenna')
    if any(type(x) is not int or not 0 <= x <= 0xffffffff for x in (mode, region_count)):
        raise ValueError('Invalid topology scalar')

    def pair(bounds):
        if len(bounds) != 2 or any(type(x) is not int or not 0 <= x <= 255 for x in bounds):
            raise ValueError('Invalid boundary pair')
        return tuple(bounds)

    default = pair(default_bounds)
    if axis != 1 or mode != 1 or antenna <= default[1] or region_count < 2:
        return default
    region = lookup_region(axis, antenna)
    if type(region) is not int or not 0 <= region <= 255:
        raise ValueError('Invalid region index')
    return None if region == 255 else pair(region_bounds(region))
