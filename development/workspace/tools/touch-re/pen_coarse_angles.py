"""Independent bounded coarse tilt/azimuth features, without learned weights."""
import math
from pen_pressure import f32


def coarse_angles(x, y, scales, gain):
    if len(scales) != 2 or any(not math.isfinite(v) or abs(v) > 1e6 for v in (x, y, *scales, gain)):
        raise ValueError('Unbounded coarse-angle input')
    if gain < 0 or any(v <= 0 for v in scales):
        raise ValueError('Unverified physical scales')
    sx, sy = (float(f32(v)) for v in scales)
    gain = float(f32(gain))
    vx, vy = -x * sx, -y * sy
    magnitude = max(math.sqrt(vx * vx + vy * vy), .0001)
    argument = magnitude * gain
    tilt = min(80., max(0., math.asin(argument) * (180. / math.pi))) if argument <= 1. else 80.
    # Keep the bearing denominator away from zero; zero follows the nonpositive
    # branch. This is an observed algorithm choice, not generic atan2 handling.
    horizontal = -max(x, .0001) if x > 0 else max(-x, .0001)
    azimuth = math.atan2(vy, horizontal * sx) * (180. / math.pi)
    return tilt, azimuth
