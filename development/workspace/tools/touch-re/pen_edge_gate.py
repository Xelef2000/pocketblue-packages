"""Independent refresh gate after physical antenna bounds have been resolved."""


def should_refresh(antenna, lower, upper, method):
    if (any(type(x) is not int or not 0 <= x <= 255 for x in (antenna, lower, upper))
            or lower > upper or type(method) is not int or not 0 <= method <= 0xffffffff):
        raise ValueError('Invalid resolved antenna bounds or method')
    return method in (6, 7) and (lower <= antenna <= lower+1 or upper-1 <= antenna <= upper)
