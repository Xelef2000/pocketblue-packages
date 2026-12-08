"""Palm map coordinate selection with ARM signed conversion and unsigned bounds checks."""
import math


def unsigned_coordinate(value):
    if math.isnan(value):
        return 0
    if value >= 2147483647:
        return 2147483647
    if value <= -2147483648:
        return 0x80000000
    return int(value)&0xffffffff


def map_cell(position, dimensions, spacing, shift):
    x, y = map(unsigned_coordinate, position)
    width, height = dimensions
    if x >= width or y >= height:
        return None
    half = spacing >> 1
    shift &= 63
    return (((y+half) >> shift)&65535)*72+(((x+half) >> shift)&65535)
