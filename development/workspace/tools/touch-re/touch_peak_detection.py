"""Four-neighbor peak selection; geometry, signals and tolerance are inputs."""
from touch_geometry import f32


def peak_neighbors(x, y, signal, width, height, tolerance):
    center = signal(x, y)
    lower = close = 0
    partner = None
    for u, v in (((x-1) & 65535, y), ((x+1) & 65535, y),
                 (x, (y-1) & 65535), (x, (y+1) & 65535)):
        value = signal(u, v) if u < width and v < height else 0.
        if center > f32(value+tolerance):
            lower += 1
        elif abs(f32(center-value)) < tolerance:
            close += 1
            partner = (u, v)
    return lower, close, partner


def is_peak(x, y, signal, width, height, tolerance):
    lower, close, partner = peak_neighbors(x, y, signal, width, height, tolerance)
    if lower == 4:
        return True
    if lower != 3 or close != 1:
        return False
    u, v = partner
    if not (u < width and v < height):
        raise ValueError('Plateau partner outside supported heatmap')
    other_lower, other_close, _ = peak_neighbors(u, v, signal, width, height, tolerance)
    if (other_lower, other_close) != (3, 1):
        return False
    first, second = signal(x, y), signal(u, v)
    return first > second or (first == second and x+y*width < u+v*width)
