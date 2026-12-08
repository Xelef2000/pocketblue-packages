"""Independent signal normalization by the pen-voltage estimate."""
import math

from pen_voltage_average import f32


def normalize(voltage, reference, tip, ring):
    """Normalize two axes of nine unsigned signal powers each.

    The voltage ratio and its square are rounded to float32 before unsigned
    powers are converted to doubles and multiplied. No pen-state estimation.
    """
    if (not math.isfinite(voltage) or not math.isfinite(reference) or
            not 0 <= voltage <= 100 or not 0 < reference <= 100):
        raise ValueError('Unsupported voltage range')
    for signals in (tip, ring):
        if len(signals) != 2 or any(len(axis) != 9 for axis in signals):
            raise ValueError('Expected two axes of nine signal powers')
        if any(type(v) is not int or not 0 <= v <= 0xffffffff for axis in signals for v in axis):
            raise ValueError('Expected unsigned 32-bit powers')
    ratio = f32(f32(voltage) / f32(reference))
    scale = float(f32(ratio * ratio))
    return tuple([[float(v) * scale for v in axis] for axis in signals] for signals in (tip, ring))
