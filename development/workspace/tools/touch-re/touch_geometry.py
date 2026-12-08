"""Independent bounded touch-coordinate math; no vendor binary or tuning data.

Caller supplies sensor geometry. Arithmetic rounds at binary32 boundaries;
edge-pitch multiplication uses binary64 as observed. No tracking/classification.
"""
import math
import struct


def f32(value):
    return struct.unpack('<f', struct.pack('<f', value))[0]


def antenna_to_mm(position, axis, *, pitches, lengths, counts, edge_counts,
                  edge_pitches, flips, topology=0, seam_axis=0,
                  seam_threshold=0., seam_index=0, seam_origin=0.):
    """Convert one antenna coordinate, optionally localizing the second panel.

    The half-cell adjustment applies to BOTH axes if either has edge cells.
    Neither coordinate clipping nor radius-based edge stretching happens here.
    """
    pairs = (pitches, lengths, counts, edge_counts, edge_pitches, flips)
    if axis not in (0, 1) or seam_axis not in (0, 1) or any(len(v) != 2 for v in pairs):
        raise ValueError('Expected two-axis geometry')
    if any(type(v) is not int or not 0 <= v <= 65535 for v in (*counts, *edge_counts, seam_index)):
        raise ValueError('Expected uint16 geometry counts')
    if any(not math.isfinite(v) for v in (position, *pitches, *lengths, *edge_pitches,
                                           seam_threshold, seam_origin)):
        raise ValueError('Non-finite geometry is unsupported')
    x = f32(position)
    if any(edge_counts):
        x = f32(x + .5)
    pitch = f32(pitches[axis])
    n = edge_counts[axis]
    if n:
        near = min(x, float(n))
        middle = min(f32(x-near), float(counts[axis]-2*n))
        far = min(f32(x-f32(near+middle)), float(n))
        result = f32(edge_pitches[axis] * f32(near+far) + f32(pitch*middle))
    else:
        result = f32(x*pitch)
    if topology == 2 and seam_axis == axis and x > f32(seam_threshold):
        result = f32(f32(seam_origin) + f32(pitch*f32(x-float(seam_index))))
    if flips[axis] == 1:
        result = f32(f32(lengths[axis])-result)
    return result
