"""Peak selection over signed-16 complex DFT bins, without private calibration."""


def find_peak(real, imag, start, end):
    if len(real) != len(imag):
        raise ValueError('Mismatched complex arrays')
    if any(type(x) is not int or not -32768 <= x <= 32767 for x in (*real, *imag)):
        raise ValueError('Expected signed-16 components')
    if any(type(x) is not int or not 0 <= x <= 255 for x in (start, end)):
        raise ValueError('Expected unsigned-byte bounds')
    if start < end and end > len(real):
        raise ValueError('Range exceeds DFT bins')
    index, power = start, 0
    for i in range(start, end):
        candidate = real[i]*real[i] + imag[i]*imag[i]
        if candidate > power:
            index, power = i, candidate
    return index, power
