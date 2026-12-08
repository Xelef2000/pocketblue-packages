"""Adjacent pressure-bin selection and calibrated pressure index."""

import math
import struct
from pen_acos import f32


def second_bin(peak, first, last, mask, powers):
    previous, following = (peak - 1) & 255, (peak + 1) & 255

    def present(index):
        return mask >> (index & 31) & 1

    def result(index):
        if index >= len(powers):
            raise ValueError("pressure bin outside bounded bank")
        return powers[index], index

    if peak == first:
        return result(following) if present(following) else (0, 0)
    if peak != last:
        # Native uses two successive shifts for the both-neighbor test.
        both_next = (mask >> (peak & 31)) >> 1 & 1
        if present(previous) and both_next:
            return result(
                following if powers[following] > powers[previous] else previous
            )
        if present(following):
            selected = result(following)
        else:
            selected = (0, 0)
    else:
        selected = (0, 0)
    return result(previous) if present(previous) else selected


def pressure_index(peak, second, powers, table):
    index = next(
        (i for i in range(10) if table[i] == peak and table[i + 10] == second), None
    )
    if index is None:
        raise ValueError("pressure-bin pair absent from calibration table")
    start, mode = table[index + 20], table[index + 110]
    coefficients = struct.unpack_from("<4h", table, 30 + index * 8)
    magnitude_sum = weighted = 0.0
    if mode in (1, 2):
        for i, coefficient in enumerate(coefficients[:3]):
            if coefficient:
                power = f32(powers[(start + i) & 255])
                magnitude = f32(math.sqrt(power))
                magnitude_sum = f32(magnitude_sum + (magnitude if mode == 1 else power))
                weighted = f32(weighted + f32(magnitude * coefficient))
        if mode == 2:
            magnitude_sum = f32(math.sqrt(magnitude_sum))
    denominator = f32(weighted + f32(magnitude_sum * coefficients[3]))
    if denominator == 0:
        ratio = math.nan if magnitude_sum == 0 else math.copysign(math.inf, denominator)
    else:
        ratio = f32(magnitude_sum / denominator)
    value = f32(f32(ratio * 22054884.0) - 945.0) + 0.5
    value = 0 if math.isnan(value) else int(max(-(2**31), min(2**31 - 1, value)))
    return max(1, min(256, value))
