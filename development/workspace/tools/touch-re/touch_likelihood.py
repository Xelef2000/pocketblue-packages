"""Independent masked quadratic scores, with caller-supplied model parameters.

Class indices are deliberately numeric: their semantic names are not proved.
This module contains no trained model, vendor tuning or feature extraction.
"""
import math
from touch_geometry import f32


def quadratic_score(features, masks, mean, transform, normalizer, prior, bias,
                    count, maximum_count):
    if len(features) != 10 or len(masks) != 10 or len(mean) != 10:
        raise ValueError('Expected ten features')
    if len(transform) != 10 or any(len(row) != 10-i for i, row in enumerate(transform)):
        raise ValueError('Expected upper triangular transform')
    if count > maximum_count:
        return -9999.
    values = [*mean, normalizer, prior, bias,
              *(v for row in transform for v in row)]
    if not all(math.isfinite(v) for v in values) or any(math.isinf(v) for v in features):
        raise ValueError('Nonfinite model or infinite input')
    # Ellipse roundoff can produce a quiet NaN feature. A nonzero mask
    # suppresses it; an unmasked NaN propagates through native score arithmetic.
    delta = [f32(f32(x)-f32(m)) if mask == 0 else 0.
             for x, m, mask in zip(features, mean, masks)]
    energy = 0.
    for i, row in enumerate(transform):
        projection = 0.
        for weight, value in zip(row, delta[i:]):
            projection = f32(projection+f32(f32(weight)*value))
        energy = f32(energy+f32(projection*projection))
    base = f32(f32(bias)+f32(f32(prior)-f32(f32(normalizer)*.5)))
    return f32(base-f32(energy*.5))
