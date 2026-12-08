"""Independent radius-dependent border stretching with caller-supplied tuning.

Does not estimate radius, decide whether a blob is eligible, or clip to the
display. Inputs/outputs are physical coordinates; not Linux screen pixels.
"""
import math
from touch_geometry import f32


def region_for_position(xy, topology, axis, full_length):
    if topology not in (0, 1, 2) or axis not in (0, 1):
        raise ValueError('Unsupported topology/axis')
    if len(xy) != 2 or not all(math.isfinite(v) for v in (*xy, full_length)):
        raise ValueError('Invalid region geometry')
    if topology != 2:
        return topology
    return int(f32(xy[axis]) > f32(f32(full_length)*.5))


def stretch_contact(xy, radius, *, coefficients, panel_lengths, total_lengths,
                    gap, stitch_axis, topology, stitched, region_axis,
                    region_length, gain, offset):
    """Coefficients: two panels, each eight floats (extent/shift per edge).

    Near-edge correction takes priority over the far edge on each axis.
    A stitched correction that crosses panel ownership is pinned to the seam.
    Finite nonsingular geometry only; rejected cases are not silently clipped.
    """
    if stitch_axis not in (0, 1) or any(len(v) != 2 for v in (xy, panel_lengths, total_lengths)):
        raise ValueError('Expected two-axis geometry')
    if len(coefficients) != 2 or any(len(v) != 8 for v in coefficients):
        raise ValueError('Expected eight edge coefficients per panel')
    values = (*xy, radius, *panel_lengths, *total_lengths, gap, gain, offset,
              *(v for row in coefficients for v in row))
    if not all(math.isfinite(v) for v in values):
        raise ValueError('Non-finite stretching inputs')
    p = [f32(v) for v in xy]
    radius = f32(radius)
    region = region_for_position(p, topology, region_axis, region_length)
    joined = topology == 2 and stitched == 1
    origin = f32(f32(panel_lengths[stitch_axis])+f32(gap))
    if joined and region == 1:
        p[stitch_axis] = f32(p[stitch_axis]-origin)
    cfg = [f32(v) for v in coefficients[region]]
    for axis in (0, 1):
        extent = f32(cfg[axis*4]+radius)
        distance = p[axis]
        far = False
        if distance >= extent:
            distance = f32(f32(panel_lengths[axis])-p[axis])
            extent = f32(radius+cfg[axis*4+2])
            far = True
        if distance < extent:
            shift = f32((float(radius)*gain+offset)+cfg[axis*4+(3 if far else 1)])
            denominator = f32(extent-shift)
            if denominator == 0:
                raise ValueError('Singular edge-stretching configuration')
            corrected = f32(f32(f32(extent*distance)-f32(extent*shift))/denominator)
            p[axis] = f32(f32(panel_lengths[axis])-corrected) if far else corrected
    if joined:
        if region == 1:
            p[stitch_axis] = f32(origin+p[stitch_axis])
        if region_for_position(p, topology, region_axis, region_length) != region:
            p[stitch_axis] = f32(f32(total_lengths[stitch_axis])*.5)
    return tuple(p)
