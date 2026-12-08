"""Independent antisymmetric tip/ring features, without learned coefficients."""
import math


def cross_features(tip, ring):
    if len(tip) != 5 or len(ring) != 9:
        raise ValueError('Expected five tip and nine ring amplitudes')
    if any(not math.isnan(v) and (not math.isfinite(v) or abs(v) > 1e6)
           for v in (*tip, *ring)):
        raise ValueError('Unbounded amplitude')
    # Each feature subtracts its reflected counterpart. Product order matters
    # for binary64 rounding; do not refactor into powers or fused operations.
    t, r = tip, ring
    result = [r[i]-r[8-i] for i in range(4)]
    result += [r[i]*r[i]-r[8-i]*r[8-i] for i in range(4)]
    terms = (
        ((r[3], r[2]), (r[5], r[6])),
        ((r[3], r[2], r[1]), (r[5], r[6], r[7])),
        ((r[3], r[3], r[2]), (r[5], r[5], r[6])),
        ((r[3], t[1]), (r[5], t[3])),
        ((r[3], t[1], t[1]), (r[5], t[3], t[3])),
        ((r[3], t[1], t[0]), (r[5], t[3], t[4])),
        ((r[3], r[3], t[1]), (r[5], r[5], t[3])),
        ((r[3], r[2], t[1]), (r[5], r[6], t[3])),
        ((r[2], t[0]), (r[6], t[4])),
        ((r[3], r[2], t[0], t[1]), (r[5], r[6], t[4], t[3])),
    )

    def product(values):
        value = values[0]
        for factor in values[1:]:
            value *= factor
        return value

    result.extend(product(left)-product(right) for left, right in terms)
    return tuple(result)
