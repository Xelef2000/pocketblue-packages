"""Independent ring-amplitude normalization; no learned model parameters."""
import math


def alternate_ring(methods):
    if len(methods) != 2 or any(not isinstance(m, int) or not 0 <= m <= 0xffffffff for m in methods):
        raise ValueError('Expected two uint32 methods')
    return any(m in (6, 7) for m in methods)


def normalize_ring(samples):
    """Return two nine-amplitude vectors and the unnormalized trailing value.

    A silent axis has no defined normalized direction and returns NaNs. The
    extra sample is a real observed write, not part of either axis's sum.
    Sequential binary64 addition intentionally preserves rounding order.
    """
    if len(samples) != 19 or any(not isinstance(v, int) or not 0 <= v <= 0xffffffff for v in samples):
        raise ValueError('Expected nineteen uint32 samples')
    amplitudes = [math.sqrt(v) for v in samples]
    result = []
    for axis in range(2):
        values = amplitudes[axis*9:axis*9+9]
        total = 0.0
        for value in values:
            total = value + total
        if total == 0:
            result.extend([float('nan')]*9)
        else:
            factor = 9.0 / total
            result.extend(value * factor for value in values)
    return tuple(result + amplitudes[18:])
