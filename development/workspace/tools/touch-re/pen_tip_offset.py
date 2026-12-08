"""Bounded independent polynomial tip correction with explicit history.

This is not calibration fitting. Config coefficients are supplied by the caller;
no device/model coefficients are embedded. Returned offsets are not final XY.

The historical argument names ``previous``/``current`` identify two geometry
pairs, not necessarily consecutive time samples. In the pinned caller the
first pair is also written by ring-centroid processing. Do not interpret their
difference as pen velocity without establishing the calling path.
"""
from dataclasses import dataclass, field
import math
from pen_pressure import f32
from pen_trig import bearing, cosine


@dataclass
class TipOffset:
    # Tilt, previous azimuth, filtered azimuth, previous direction, direction.
    history: list = field(default_factory=lambda: [65535.0] * 5)
    previous_counter: int = 0
    entry_field: int = 50

    def update(self, previous, current, tilt, azimuth, counter, valid,
               coefficients, tilt_threshold, angle_alpha, tilt_alpha, scale):
        values = (*previous, *current, *coefficients, tilt_threshold,
                  angle_alpha, tilt_alpha, *scale, *self.history)
        if len(previous) != 2 or len(current) != 2 or len(coefficients) != 5 or len(scale) != 2 or len(self.history) != 5:
            raise ValueError('Invalid state/configuration dimensions')
        if any(not math.isfinite(v) or abs(v) > 1e10 for v in values):
            raise ValueError('Unbounded or nonfinite state/configuration')
        if not 0 <= angle_alpha <= 1 or not 0 <= tilt_alpha <= 1:
            raise ValueError('Invalid filter weights')
        if any(type(v) is not int or not 0 <= v <= 65535 for v in (tilt, azimuth)):
            raise ValueError('Expected uint16 angles')
        if any(type(v) is not int or not 0 <= v <= 0xffffffff for v in (counter, self.previous_counter)):
            raise ValueError('Expected uint32 counters')
        coeff = tuple(map(f32, coefficients))
        threshold, aa, ta = map(f32, (tilt_threshold, angle_alpha, tilt_alpha))
        sx, sy = map(f32, scale)
        dx, dy = (f32(c - p) for p, c in zip(previous, current))
        distance2 = dx * dx + dy * dy
        distance = math.sqrt(distance2)
        gap = (counter - self.previous_counter) & 0xffffffff
        h = self.history
        if h[0] == 65535 or gap > 2:
            h[0] = float(tilt)
        h[0] += (tilt - h[0]) * ta
        magnitude = (distance2 * coeff[0] + distance * coeff[1]) + coeff[2]
        if h[0] <= threshold:
            h[2] = 65535.0
        else:
            if (h[2] == 65535 or gap > 2 or
                (azimuth > 27000 and h[1] < 9000) or
                ((azimuth >> 3) <= 1124 and h[1] > 27000)):
                h[2] = float(azimuth)
            h[2] += (azimuth - h[2]) * aa
            az = h[2]
            folded = (18000 - az if 9000 <= az < 18000 else
                      az - 18000 if 18000 <= az < 27000 else
                      36000 - az if 27000 <= az < 36000 else az)
            magnitude += distance * (folded * coeff[3]) + distance2 * (folded * coeff[4])
        direction = (bearing(dx, dy) * (1 / 180)) * math.pi
        if h[4] == 65535 or gap > 2:
            h[4] = direction
        elif direction - h[3] > 1.5 * math.pi:
            h[4] += 2 * math.pi
        elif direction - h[3] < -1.5 * math.pi:
            h[4] -= 2 * math.pi
        h[4] += (direction - h[4]) * aa
        if h[4] >= 2 * math.pi:
            h[4] -= 2 * math.pi
        elif h[4] < 0:
            h[4] += 2 * math.pi
        self.previous_counter = counter
        ox = magnitude * cosine(f32(h[4]))
        oy = magnitude * cosine(f32(math.pi / 2 - h[4]))
        if abs(ox) > .5 or abs(oy) > .5:
            self.history = [65535.0] * 5
            return 0, 0, False
        if not valid:
            self.entry_field = 0
        h[1], h[3] = float(azimuth), h[4]
        clamp = lambda v: max(-(1 << 31), min((1 << 31) - 1, int(v)))
        return clamp(ox * sx + .5), clamp(oy * sy + .5), True
