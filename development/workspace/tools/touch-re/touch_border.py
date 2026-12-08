"""Independent geometric border classification; no detector or tuning data."""
import math
from touch_geometry import f32


def border_flags(bounds, position, dimensions, margin, half_cell, topology,
                 seam_enabled, seam, previous):
    """Return numeric border code and four flags, preserving unset flag bytes.

    Bounds are inclusive; dimensions and seam are in antenna cells. The four
    flags represent near-edge position, border bounds, corner bounds and the
    side/seam intersection. Names describe geometry, not palm semantics.
    """
    x0, y0, x1, y1 = bounds
    width, height = dimensions
    if not (0 <= x0 <= x1 < width <= 65535 and
            0 <= y0 <= y1 < height <= 65535):
        raise ValueError('Invalid bounds/dimensions')
    if len(previous) != 4 or any(not 0 <= v <= 255 for v in previous):
        raise ValueError('Invalid flag bytes')
    x, y, margin = map(f32, (*position, margin))
    if not all(map(math.isfinite, (x, y, margin))):
        raise ValueError('Nonfinite geometry')
    near, edge, corner, seam_corner = previous
    side = x0 == 0 or x1 == width-1
    code = 1 if x0 == 0 else 3 if side else 0
    if y0 == 0 or y1 == height-1:
        code = 2 if y0 == 0 else 4
        edge = 1
        if side:
            corner, code = 1, 5
    elif side:
        edge = 1
        if topology == 2 and seam_enabled == 1 and (y0 == seam or y1 == seam-1):
            seam_corner = 1
    threshold = f32(margin + .5) if half_cell == 1 else margin
    if (x <= threshold or y <= threshold or
            x >= f32(f32(width-1)-threshold) or
            y >= f32(f32(height-1)-threshold)):
        near = 1
    return code, (near, edge, corner, seam_corner)
