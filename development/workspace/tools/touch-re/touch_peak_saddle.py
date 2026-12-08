"""Independent short-saddle peak suppression with caller-supplied signal/tuning.

All peak pairs are considered, even if their flag was already cleared. Numeric
coordinates are heatmap cells. Equal-height ties prefer the earlier raster cell.
"""
from touch_geometry import f32


def suppress_short_saddles(peaks, signal, thresholds, stride=288):
    result = [list(p) for p in peaks]
    for i, (x, y, _) in enumerate(peaks):
        for j in range(i+1, len(peaks)):
            u, v, _ = peaks[j]
            distance = (x-u)**2+(y-v)**2
            if distance == 2:
                valley = f32(signal(x, v)+signal(u, y))
            elif distance == 4:
                mid = signal((x+u)//2, (y+v)//2)
                valley = f32(mid+mid)
            elif distance == 5:
                if abs(y-v) == 2:
                    valley = f32(signal(x, (y+v)//2)+signal(u, (y+v)//2))
                else:
                    valley = f32(signal((x+u)//2, y)+signal((x+u)//2, v))
            else:
                continue
            if valley <= 0:
                continue
            first, second = signal(x, y), signal(u, v)
            if f32(first+second) < f32(valley*thresholds[distance]):
                loser = j if second < first or (second == first and x+y*stride < u+v*stride) else i
                result[loser][2] = 0
    return result
