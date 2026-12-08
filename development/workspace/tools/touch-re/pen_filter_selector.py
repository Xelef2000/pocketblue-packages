"""Position-filter choice and ten-sample transition blending.

Filter implementations are supplied by the caller. This module does not claim
to implement Kalman filtering, its initialization, or the entire pen pipeline.
"""

import math
from pen_pressure import f32


class FilterSelector:
    def __init__(self):
        self.mode = 0
        self.remaining = 0

    def update(
        self,
        previous_state,
        current_state,
        regions,
        speeds,
        report_mode,
        *,
        iir,
        kalman,
        initialize_kalman,
    ):
        if previous_state not in range(6) or current_state not in range(6):
            raise ValueError("Unmodeled track state")
        if self.mode not in (0, 1, 2) or not 0 <= self.remaining <= 9:
            raise ValueError("Unmodeled selector state")
        if (
            len(regions) != 2
            or len(speeds) != 2
            or any(not math.isfinite(v) for v in speeds)
        ):
            raise ValueError("Expected finite speed pair and region pair")
        if previous_state == 0:
            self.mode, self.remaining = 0, 0
        old = self.mode
        if report_mode != 1 and any(
            r >= 4 and f32(s) > 100 for r, s in zip(regions, speeds)
        ):
            self.mode = 1
        elif old == 0:
            self.mode = 2 if current_state == 2 else 1
        elif old == 1 and current_state == 2:
            self.mode = 2
        elif old == 2 and current_state == 1:
            self.mode = 1
        if self.mode != old:
            if self.mode == 2:
                initialize_kalman()
            if old:
                self.remaining = 9 - self.remaining if self.remaining else 10
        if not self.remaining:
            return kalman() if self.mode == 2 else iir()
        a, b = iir(), kalman()
        source, target = (a, b) if self.mode == 2 else (b, a)
        n = self.remaining
        self.remaining -= 1
        return tuple((t * 10.0 + (s - t) * n) / 10.0 for s, t in zip(source, target))
