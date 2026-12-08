"""Independent bounded angle approximations used by the tip offset stage.

These deliberately reproduce binary32 rounding and the unusual zero-vector
bearing, rather than silently replacing the functions with libm atan2/cos.
"""
import math
from pen_pressure import f32


def cosine(angle):
    if not math.isfinite(angle) or abs(angle) > 100:
        raise ValueError('Angle outside bounded finite range')
    angle = f32(angle)
    turn = f32(2 * math.pi)
    while angle > turn:
        angle = f32(angle - turn)
    while angle < 0:
        angle = f32(angle + turn)
    phase = f32(angle * f32(1 / (2 * math.pi)))
    shift = f32(float(int(f32(phase + .25))) + .25)
    delta = f32(phase - shift)
    wave = f32(delta * f32(f32(abs(delta) - .5) * 16))
    return f32(wave + f32(f32(wave * f32(.225)) * f32(abs(wave) - 1)))


def bearing(x, y):
    if any(not math.isfinite(v) or abs(v) > 1e10 for v in (x, y)):
        raise ValueError('Vector outside bounded finite range')
    x, y = f32(x), f32(y)
    ax, ay = abs(x), abs(y)
    if ax == ay:
        angle = 45.0
    else:
        ratio = f32(min(ax, ay) / max(ax, ay))
        core = (f32(ratio * f32(math.pi / 4)) -
                (ratio * .0663 + .2447) * f32(ratio * f32(ratio - 1)))
        angle = f32(core * 180 / f32(math.pi)) if ax > ay else f32(core * -180 / f32(math.pi) + 90)
    if x <= 0 and y >= 0:
        return f32(180 - angle)
    if x <= 0 and y <= 0:
        return f32(angle + 180)
    return f32(360 - angle) if y <= 0 and x >= 0 else angle
