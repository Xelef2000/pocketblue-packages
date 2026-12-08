"""Independent active centroid arithmetic; no model coefficients embedded.

Three-sample mode uses a supplied power function (host math.pow by default).
Full Android libm equivalence is separate from arithmetic/branch equivalence.
"""
import math
from pen_centroid import tail_centroid
from pen_pressure import f32


def active_centroids(magnitudes, centres, peaks, powers, tail=False, power=math.pow):
    if len(magnitudes) != 2 or any(len(a) != 9 for a in magnitudes):
        raise ValueError('Expected two nine-element magnitude arrays')
    if any(type(v) is not int or not 0 <= v <= 0xffffffff for a in magnitudes for v in a):
        raise ValueError('Expected uint32 magnitudes')
    if len(centres) != 2 or any(type(v) is not int or not -128 <= v <= 127 for v in centres):
        raise ValueError('Expected two signed-byte centres')
    if len(peaks) != 2 or any(type(v) is not int or not 0 <= v <= 255 for v in peaks):
        raise ValueError('Expected two byte peak indices')
    if len(powers) != 2 or any(not math.isfinite(v) or not 0 <= v <= 8 for v in powers):
        raise ValueError('Unsupported power coefficient')
    if type(tail) is not bool:
        raise ValueError('Expected explicit tail mode')
    result = []
    for values, centre, peak, exponent in zip(magnitudes, centres, peaks, powers):
        if tail:
            result.append(tail_centroid(values[2:7], centre))
        elif not 1 <= peak <= 7:
            result.append(-1.0)
        else:
            exponent = f32(f32(exponent) * .5)
            left, mid, right = (power(v, exponent) for v in values[peak-1:peak+2])
            if not all(math.isfinite(v) for v in (left, mid, right)):
                raise ValueError('Nonfinite powered magnitude')
            baseline = min(left, right, mid)
            left, mid, right = left-baseline, mid-baseline, right-baseline
            # Assembly adds left+middle first, then right (not decompiler order).
            total = right + (left + mid)
            weighted = right * (centre + 1) + (left * (centre - 1) + mid * centre)
            result.append(weighted / total if total else -1.0)
    return tuple(result)
