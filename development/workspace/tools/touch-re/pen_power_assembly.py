"""Bounded tip/ring power assembly; all calibration is supplied by the caller.

Windows are transmitter-major, then axis-major, each (real, imag, center).
Only tip windows determine peak consistency and physical-boundary indication.
"""
from pen_dft_window import power_window


def peak_matches(powers, start, center):
    if len(powers) != 9 or any(type(p) is not int or not 0 <= p <= 0xffffffff for p in powers):
        raise ValueError('Expected nine unsigned powers')
    if not -128 <= start <= 255 or not -128 <= center <= 255:
        raise ValueError('Expected byte antenna indices')
    # Strict greater-than selection keeps the first maximum, including all-zero.
    index = max(range(9), key=powers.__getitem__)
    return (start + index) & 255 == center & 255


def assemble_windows(windows, roi, coefficients, antenna_counts):
    if len(windows) not in (1, 2) or any(len(pair) != 2 for pair in windows):
        raise ValueError('Expected tip and optionally ring, each with two axes')
    if len(roi) != 2 or len(coefficients) != 2 or len(antenna_counts) != 2:
        raise ValueError('Expected two-axis configuration')
    if any(type(n) is not int or not 1 <= n <= 65535 for n in antenna_counts):
        raise ValueError('Invalid physical antenna counts')
    output = []
    for pair in windows:
        output.append(tuple(power_window(real, imag, center, roi[axis], coefficients[axis])
                            for axis, (real, imag, center) in enumerate(pair)))
    consistent = all(peak_matches(output[0][axis][0], window[2]-4, window[2])
                     for axis, window in enumerate(windows[0]))
    boundary = any(window[2] in (0, antenna_counts[axis]-1)
                   for axis, window in enumerate(windows[0]))
    return tuple(output), consistent, boundary
