"""Relief rectangles and first-containing-track likelihood adjustment."""
from touch_geometry import f32


def rectangle(delta, bounds, padding):
    x, y = delta
    left, top, right, bottom = bounds
    p = float(padding)
    return (f32(x+f32(float(left)-p)), f32(y+f32(float(top)-p)),
            f32(x+f32(p+float(right))), f32(y+f32(p+float(bottom))))


def contains(rect, bounds):
    return rect[0] < bounds[0] and bounds[2] < rect[2] and rect[1] < bounds[1] and bounds[3] < rect[3]


def adjusted(values, offsets, doubled):
    factor = 2 if doubled else 1
    return tuple(f32(value-float(factor*offset)) for value,offset in zip(values,offsets))
