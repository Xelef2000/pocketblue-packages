"""Independent five-sample tail centroid, not the complete position estimator.

Input is the selected five uint32 magnitudes (stock array indices 2..6).
The caller supplies their signed-byte centre index. Constant magnitudes have
zero weight after baseline removal and produce NaN, as in the stock leaf.
"""
import math


def tail_centroid(magnitudes, centre):
    if type(centre) is not int or not -128 <= centre <= 127:
        raise ValueError('Centre must be a signed byte')
    if magnitudes is None:
        return -1.0
    if len(magnitudes) != 5 or any(type(v) is not int or not 0 <= v <= 0xffffffff
                                  for v in magnitudes):
        raise ValueError('Expected five uint32 magnitudes')
    roots = [math.sqrt(v) for v in magnitudes]
    baseline = min(roots)
    total = weighted = 0.0
    for offset, value in enumerate(roots, -2):
        weight = value - baseline
        total = weight + total
        weighted = weight * (centre + offset) + weighted
    return weighted / total if total else float('nan')
