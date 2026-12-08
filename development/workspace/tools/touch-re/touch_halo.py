"""Bounded halo feature reconstruction; caller supplies signal and tuning.

No native layout or device configuration is embedded here. Finite positive
peak signal and a nonempty in-map rectangle are the supported oracle domain.
"""
from touch_geometry import f32


def halo_feature(bounds, width, height, label, label_at, signal_at, peak,
                 threshold_scale, meat_limit, ratios, epsilon, border=False):
    x0, y0, x1, y1 = bounds
    if not (0 <= x0 <= x1 < width <= 288 and 0 <= y0 <= y1 < height <= 288):
        raise ValueError('invalid halo bounds')
    if x1-x0+1 >= 11 or y1-y0+1 >= 11:
        return 0., 100.
    if peak <= 0:
        raise ValueError('positive peak required')
    cells = {}
    def region(padding):
        for y in range(max(0, y0-padding), min(height, y1+padding+1)):
            for x in range(max(0, x0-padding), min(width, x1+padding+1)):
                yield x, y
    def neighbors(x, y):
        return ((x-1, y), (x, y-1), (x+1, y), (x, y+1))
    for p in region(3):
        value = label_at(*p)
        cells[p] = 0 if value == label else (4 if value == 0 else 5)
    threshold = f32(threshold_scale * peak)
    if threshold < meat_limit:
        for p in region(0):
            if cells[p] == 0:
                for q in neighbors(*p):
                    if cells.get(q, 5) == 4 and threshold < signal_at(*q):
                        cells[q] = 1
    total = 0.
    for level, ratio in enumerate(ratios, 1):
        cutoff = f32(ratio - epsilon)
        for p in region(level):
            if cells[p] <= level:
                center = signal_at(*p)
                for q in neighbors(*p):
                    if cells.get(q, 5) != 4:
                        continue
                    value = signal_at(*q)
                    # Positive signals are the supported physical domain.
                    if value < threshold and value < center and center != 0 and cutoff < f32(value / center):
                        cells[q] = level+1
                        total = f32(value + total)
    feature = f32(total / peak)
    if border:
        feature = f32(feature + feature)
    return total, feature
