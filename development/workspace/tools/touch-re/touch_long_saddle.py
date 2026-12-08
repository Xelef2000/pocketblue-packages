"""Independent greedy monotone saddle walk, with caller-provided signal/tuning."""
from touch_geometry import f32


def suppress_long_saddles(peaks, signal, distance_limit, gain, stride=288):
    result = [list(p) for p in peaks]
    for i in range(len(result)):
        for j in range(i+1, len(result)):
            x, y, active = result[i]
            u, v, other = result[j]
            if active != 1 or other != 1:
                continue
            dx, dy = abs(u-x), abs(v-y)
            if not 5 < dx*dx+dy*dy < distance_limit:
                continue
            # Native remaining-distance tests use byte-sized values. Reject
            # longer walks rather than silently approximating their behavior.
            if dx > 255 or dy > 255:
                raise ValueError('Walk exceeds bounded byte-distance domain')
            sx, sy = (1 if u >= x else -1), (1 if v >= y else -1)
            first, second = signal(x, y), signal(u, v)
            px, py, valley = x, y, 1.
            while px != u or py != v:
                if dx == 0:
                    py += sy
                    dy -= 1
                elif dy == 0 or signal(px, py+sy) <= signal(px+sx, py):
                    px += sx
                    dx -= 1
                else:
                    py += sy
                    dy -= 1
                valley = min(valley, signal(px, py))
            if f32(first+second) < f32(valley*f32(gain+gain)):
                loser = j if second < first or (second == first and x+y*stride < u+v*stride) else i
                result[loser][2] = 0
    return result
