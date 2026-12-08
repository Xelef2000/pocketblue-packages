"""Independent score-override ordering; no embedded model/tuning tables."""
from touch_geometry import f32


def inside_virtual_area(position, region):
    if region is None or region[0] != 1:
        return False
    _, xmin, xmax, ymin, ymax = region
    return xmin <= position[0] <= xmax and ymin <= position[1] <= ymax


def tree_scores(scores, *, primary_flag, kind, penalties, mode, bounds, count,
                signal, small_limits, small_scores, corner, edge, thumb,
                virtual_inside, categories):
    """Thumb callback receives corner=2, edge=1, general=0, in priority order."""
    result = list(scores)
    path = []
    if primary_flag == 1 or kind == 1:
        result[3] = f32(result[3]-penalties[0 if primary_flag == 1 else 1])
        path.append('penalty')
    if mode == 0:
        x0, y0, x1, y1 = bounds
        width, height, minimum_signal = small_limits
        if x1-x0 < width and y1-y0 < height and count < 7 and signal > minimum_signal:
            result = list(small_scores)
            path.append('small')
        choices = ([2] if corner == 1 else []) + ([1] if edge == 1 else []) + [0]
        for index in choices:
            override = thumb(index)
            path.append(f'thumb-{index}')
            if override is not None:
                result = list(override)
                break
    if virtual_inside and kind == 2 and categories == (2, 2):
        result[3] = f32(result[3]+100.)
        path.append('virtual')
    return result, path
