"""Ellipse descriptors from weighted central moments, with binary32 steps.

The angle uses a caller-provided atan implementation; the private replay uses
the same host-libm approximation as its imported Android atanf boundary.
"""
import math
from touch_geometry import f32


def shape_features(xx, yy, xy, signal_sum, count, axis_mode, atan):
    if signal_sum <= 0 or not 0 <= count <= 65535:
        raise ValueError('unsupported shape input')
    reciprocal = f32(1. / signal_sum)
    a, b, c = (f32(v * reciprocal) for v in (yy, xx, xy))
    if axis_mode != 1:
        a, b = b, a
    trace = f32(a+b)
    determinant = f32(f32(a*b)-f32(c*c))
    discriminant = f32(f32(trace*trace)+f32(determinant*-4.))
    # Binary32 cancellation can make a valid near-isotropic covariance's
    # discriminant slightly negative. ARM FSQRT/FMAX propagate a quiet NaN;
    # preserve that result instead of raising or clamping the discriminant.
    root = math.nan if discriminant < 0 else f32(math.sqrt(discriminant))
    low = f32(f32(trace-root)*.5)
    low = low if math.isnan(low) else max(0., low)
    high = f32(f32(trace+root)*.5)
    low, high = min(low, high), max(low, high)
    angle = 0
    floor = f32(1.15)
    gain = f32(4.6188)
    minor = floor
    if a == b:
        if a != 0:
            minor = f32(f32(math.sqrt(low))*gain)
    elif a == 0:
        angle = 9000
    elif b != 0:
        slope = f32(f32(c+c)/f32(a-b))
        theta = f32(atan(slope))
        degrees = f32(f32(f32(theta*.5)*18000.)/f32(math.pi))
        offset = 9000. if a <= b or c == 0 else (0. if c > 0 else 18000.)
        angle = int(f32(degrees+offset))
        if axis_mode == 1:
            adjusted = angle+9000
            angle = angle-9000 if ((adjusted >> 4) & 0xfff) >= 0x465 else adjusted
        minor = f32(f32(math.sqrt(low))*gain)
    if minor < 1.:
        minor = floor
    major = floor if a == b == 0 else f32(f32(math.sqrt(high))*gain)
    if major < 1.:
        major = floor
    angle = (angle+32768) % 65536-32768
    aspect = f32(major/minor)
    compactness = f32(f32(trace*f32(2*math.pi))/(count-1)) if count > 1 else 1.
    return angle, aspect, compactness
