"""Independent profile-width radius estimator for already bounded heat blobs.

Caller supplies heat bytes, inclusive bounds, signal lookup and pitch/gain.
Does not choose blob bounds, classify contacts or derive the signal lookup.
"""
import math
from touch_geometry import f32


def profile_radius(heat, bounds, weights, pitch, gain, along_rows):
    xmin, ymin, xmax, ymax = bounds
    if not heat or any(len(row) != len(heat[0]) for row in heat):
        raise ValueError('Expected rectangular heatmap')
    if not (0 <= xmin <= xmax < len(heat[0]) and 0 <= ymin <= ymax < len(heat)):
        raise ValueError('Invalid inclusive blob bounds')
    if len(weights) != 256 or not all(math.isfinite(v) for v in (*weights, pitch, gain)):
        raise ValueError('Expected finite signal table and geometry')
    table = tuple(f32(v) for v in weights)
    best = 0.
    outer = range(ymin, ymax+1) if along_rows else range(xmin, xmax+1)
    inner = range(xmin, xmax+1) if along_rows else range(ymin, ymax+1)
    for line in outer:
        total = peak = 0.
        for point in inner:
            code = heat[line][point] if along_rows else heat[point][line]
            if not 0 <= code < 256:
                raise ValueError('Expected byte heat samples')
            weight = table[code]
            total = f32(total+weight)
            peak = peak if weight <= peak else weight
        if peak == 0:
            raise ValueError('Zero-peak profile is outside the finite reference domain')
        ratio = f32(total/peak)
        best = best if ratio <= best else ratio
    return f32(f32(f32(f32(pitch)*.5)*best)*f32(gain))


def blob_radius(previous, border_code, forced, heat, bounds, weights, pitches, gain):
    """Observed numeric border codes; unknown codes preserve previous radius.

    Codes 0/2/4 use row profiles, 1/3 column profiles, 5 a fixed fallback.
    The force byte is tested for equality to one, not general truthiness.
    """
    if not math.isfinite(previous) or type(border_code) is not int or not 0 <= border_code < 2**32:
        raise ValueError('Invalid radius/border code')
    result = f32(previous)
    if border_code < 5:
        rows = border_code in (0, 2, 4)
        result = profile_radius(heat, bounds, weights, pitches[0 if rows else 1], gain, rows)
    if border_code == 5 or forced == 1:
        result = 4.5
    return result
