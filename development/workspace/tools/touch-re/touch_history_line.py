"""Binary32 history-line math; finite inputs and nonzero division denominators."""
from touch_geometry import f32


def line_from_points(first, second, thresholds, old_vertical):
    dx, dy = (f32(b-a) for a, b in zip(first, second))
    slope, intercept, vertical = 0., second[1], old_vertical
    if abs(dx) <= thresholds[0]:
        vertical = 1
    elif abs(dy) > thresholds[1]:
        slope = f32(dy/dx)
        intercept = f32(second[1]-f32(slope*second[0]))
    # Stock preserves the existing vertical byte on the nonvertical paths.
    return slope, intercept, vertical, second[0]


def from_x(x, slope, intercept, vertical, fallback_x, bounds):
    if vertical:
        return x, intercept
    y = f32(f32(slope*x)+intercept)
    if 0. <= y <= bounds[1]:
        return x, y
    y = min(bounds[1], max(y, 0.))
    return f32(f32(y-intercept)/slope), y


def from_y(y, slope, intercept, vertical, fallback_x, bounds):
    if vertical or slope == 0.:
        return fallback_x, y
    x = f32(f32(y-intercept)/slope)
    if 0. <= x <= bounds[0]:
        return x, y
    x = min(bounds[0], max(x, 0.))
    return x, f32(intercept+f32(slope*x))


def on_border(border, slope, intercept, vertical, fallback_x, bounds):
    args = (slope, intercept, vertical, fallback_x, bounds)
    if border in (1, 4):
        return from_x(0. if border == 1 else bounds[0], *args)
    return from_y(0. if border == 2 else bounds[1], *args)
