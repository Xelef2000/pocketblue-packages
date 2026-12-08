"""Independent extended edge ratios; no predictor weights or antenna selection."""
import math

from pen_model_features import divide


def edge_ratios(tip, cross_tip, ring, far_ring, gain):
    """Return the seventeen cached features from selected signal powers.

    Antenna selection, cache lifetime, and model dispatch are separate stages.
    Keep binary64 operation order: reassociation changes predictor inputs.
    """
    if len(tip) != 2 or len(cross_tip) != 3 or len(ring) != 3:
        raise ValueError('Expected two tip, three cross-tip, three ring powers')
    if any(not math.isfinite(x) or not 0 <= x <= 1e16
           for x in (*tip, *cross_tip, *ring, far_ring)):
        raise ValueError('Unsupported signal powers')
    if not math.isfinite(gain) or not 0 <= gain <= 1e6:
        raise ValueError('Unsupported gain')
    a, b = map(math.sqrt, tip)
    c0, c1, c2 = map(math.sqrt, cross_tip)
    r0, r1, r2 = map(math.sqrt, ring)
    rf = math.sqrt(far_ring)
    cross = (c0 + c1) + c2
    total = a + b
    ring_total = (r0 + r1) + r2
    ring_pair = r1 + rf
    ratio = divide(a, b)
    cross_plus_a = cross + a
    denominator = cross_plus_a - b
    return (math.sqrt(ratio), divide(a, cross), divide(total, cross),
            divide(total, ring_total), divide(total, ring_pair),
            divide(a, r1), divide(b, rf), divide(cross, ring_pair),
            ratio, divide(b, a), divide(b, cross), divide(b, cross_plus_a),
            divide(b, denominator), divide(cross, denominator),
            divide(a - b, cross_plus_a), (cross + total) * gain, total * gain)
