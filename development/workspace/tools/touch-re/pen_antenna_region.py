"""Independent physical-region lookup over caller-provided topology data."""


def region_index(axis, antenna, counts, regions):
    if type(axis) is not int or axis not in (0, 1) or type(antenna) is not int or not 0 <= antenna <= 255:
        raise ValueError('Invalid antenna/axis')
    if len(counts) != 2 or len(regions) != 2:
        raise ValueError('Expected two axes')
    for count, table in zip(counts, regions):
        if type(count) is not int or not 0 <= count <= 256 or len(table) != count:
            raise ValueError('Invalid region table length')
        if any(type(x) is not int or not 0 <= x <= 255 for x in table):
            raise ValueError('Invalid region index')
    return 255 if antenna >= counts[axis] else regions[axis][antenna]
