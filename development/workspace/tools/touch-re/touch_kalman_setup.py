"""Independent covariance seeding and regional SNR selection, caller data only."""
import math
from touch_geometry import f32


def initial_covariance(interval, process_variance):
    q = f32(float(process_variance))
    dt2 = f32(interval*interval)
    diagonal = f32(f32(f32(f32(dt2*dt2)*.25)*10.)*q)
    cross = f32(f32(f32(f32(interval*dt2)*.5)*10.)*q)
    velocity = f32(f32(dt2*10.)*q)
    return diagonal, cross, cross, velocity


def region_row(mode, y, grid_y, thresholds, count, row_map):
    if mode in (0, 2):
        if not 0 <= count <= 255 or len(thresholds) < max(0, count-1):
            raise ValueError('Unsupported regional threshold count')
        return next((i for i in range(max(0, count-1)) if y > thresholds[i]), max(0, count-1))
    rounded = f32(grid_y+.5)
    if not math.isfinite(rounded):
        raise ValueError('Nonfinite row coordinate')
    index = math.trunc(rounded)
    if not 0 <= index < len(row_map):
        raise ValueError('Row-map index outside supplied domain')
    return row_map[index]
