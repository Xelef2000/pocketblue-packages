"""Bounded independent offset smoothing and stationary-position restriction."""

import math
from pen_pressure import f32


def bounded_pair(pair):
    if len(pair) != 2 or any(not isinstance(v, int) or abs(v) > 2**20 for v in pair):
        raise ValueError("Expected bounded integer XY pair")


class OffsetCorrection:
    def __init__(self, alpha):
        if not math.isfinite(alpha) or not 0 <= alpha <= 1:
            raise ValueError("Alpha must be finite and in [0, 1]")
        self.alpha = f32(alpha)
        self.offset = (0.0, 0.0)
        self.valid = False
        self.pending_reset = False

    def update(
        self, xy, offset, state, *, enabled, hold=False, flag_b8=False, field_b0=0
    ):
        bounded_pair(xy)
        bounded_pair(offset)
        if state not in range(6):
            raise ValueError("Unmodeled track state")
        if not enabled:
            self.valid = False
            return tuple(xy)
        reset = not self.valid
        if self.valid:
            if state in (2, 3) or flag_b8:
                reset = self.pending_reset
                self.pending_reset = False
            elif state == 1 and field_b0 == 0:
                self.pending_reset = True
        if reset:
            self.offset = tuple(f32(v) for v in offset)
            self.valid = True
        elif not hold:
            complement = f32(1.0 - self.alpha)
            self.offset = tuple(
                f32(f32(old * complement) + f32(self.alpha * f32(new)))
                for old, new in zip(self.offset, offset)
            )
        return tuple(v + int(o) for v, o in zip(xy, self.offset))


class JitterRestrictor:
    def __init__(self, squared_thresholds, counter_limit):
        if len(squared_thresholds) < 4 or any(
            not isinstance(v, int) or not 0 <= v <= 0xFFFFFFFF
            for v in squared_thresholds
        ):
            raise ValueError("Need at least four uint32 thresholds")
        if not isinstance(counter_limit, int) or not 0 <= counter_limit < 0xFFFFFFFF:
            raise ValueError("Unsupported counter limit")
        self.thresholds = tuple(squared_thresholds)
        self.limit = counter_limit
        self.anchor = self.candidate = (0, 0)
        self.count = 0
        self.active = False

    def update(self, xy, previous_state, current_state, category, transition_remaining):
        bounded_pair(xy)
        if previous_state not in range(6) or current_state not in range(6):
            raise ValueError("Unmodeled track state")
        if (
            not 0 <= category < len(self.thresholds)
            or not 0 <= transition_remaining <= 255
        ):
            raise ValueError("Unmodeled category or transition state")
        dx, dy = (a - b for a, b in zip(self.anchor, xy))
        squared = (dx * dx + dy * dy) & 0xFFFFFFFF
        threshold = self.thresholds[category if current_state == 1 else 3]
        reset = previous_state == 0 or (previous_state == 1) != (current_state == 1)
        if reset or squared >= threshold:
            self.anchor = self.candidate = tuple(xy)
            self.count, self.active = 0, False
        else:
            if self.count > self.limit:
                self.active = True
                self.anchor = self.candidate
            else:
                self.count += 1
            if self.active:
                xy = self.anchor
                transition_remaining = max(0, transition_remaining - 1)
            else:
                self.candidate = tuple(xy)
        return tuple(xy), transition_remaining
