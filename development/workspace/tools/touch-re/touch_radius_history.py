"""Independent bounded radius-history update, not the initial radius estimator.

Flag names describe only their ABI role; their broader classifier semantics
remain unproven. Caller owns tracking lifetime and supplies current blob radius.
"""
import math
from touch_geometry import f32


def update_radius(previous, measured, alpha, history_count, edge_flag, retained_flag):
    if any(type(v) is not int or not 0 <= v <= bound for v, bound in
           ((history_count, 65535), (edge_flag, 255), (retained_flag, 255))):
        raise ValueError('Invalid observed integer state')
    if not all(math.isfinite(v) for v in (previous, measured, alpha)) or not 0 <= alpha <= 1:
        raise ValueError('Expected finite radii and smoothing weight in [0,1]')
    radius = f32(previous)
    if edge_flag == 0 or retained_flag == 0:
        if history_count == 0:
            radius = f32(measured)
        else:
            a = f32(alpha)
            radius = f32(f32(a*f32(measured)) + f32(f32(1.-a)*radius))
    flag = retained_flag if retained_flag else int(edge_flag != 1)
    return radius, flag
