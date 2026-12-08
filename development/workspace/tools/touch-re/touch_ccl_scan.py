"""Bounded raster scan and sample cutoff with caller-provided encoding constants."""
import math
from touch_geometry import f32


def sample_cutoff(baseline, encoding_offset, encoding_step):
    if not all(math.isfinite(v) for v in (baseline, encoding_offset, encoding_step)) or encoding_step == 0:
        raise ValueError('Unsupported encoding')
    value = f32(f32(f32(f32(1.-baseline)+encoding_offset)/encoding_step)+.5)
    if not math.isfinite(value):
        raise ValueError('Non-finite cutoff')
    # FCVTZS W register saturates signed conversion, followed by unsigned CMP.
    return min(2147483647, max(-2147483648, int(value))) & 0xffffffff


def scan(bounds, cutoff, target, clear, parent_label, sample_at, visit):
    xmin, ymin, xmax, ymax = bounds
    if not all(0 <= v < 288 for v in bounds):
        raise ValueError('Unsupported scan bounds')
    for y in range(ymin, ymax+1):
        for x in range(xmin, xmax+1):
            clear(x, y)
            if parent_label(x, y) == target:
                sample = sample_at(x, y)
                if sample <= cutoff:
                    result = visit(x, y, sample)
                    if result:
                        return result
    return 0
