"""Independent bounded reference for the observed adaptive position-IIR weight.

This is one stage, not the position estimator. Numeric state/flag identifiers
retain their observed meaning; their full lifecycle is not reconstructed here.
Each arithmetic step rounds to binary32, matching the inspected ARM64 stage.
"""
from dataclasses import dataclass
import math
from pen_pressure import f32


@dataclass(frozen=True)
class AlphaConfig:
    guard_enabled: bool = True
    state1_override: float = 0.5
    final_override: float = 0.5

    def __post_init__(self):
        for value in (self.state1_override, self.final_override):
            if not math.isfinite(value) or not 0 <= value <= 1:
                raise ValueError('Override weights must be finite and in [0, 1]')


class PositionAlpha:
    def __init__(self, config=AlphaConfig()):
        self.config = config
        self.counter = 0
        self.guard_active = False
        self.delta = (0.0, 0.0)

    def update(self, previous, current, previous_state, denominator, bias,
               *, flag_b4=False, flag_b5=False):
        if any(not isinstance(v, int) or not -(1 << 20) <= v <= (1 << 20)
               for point in (previous, current) for v in point) or any(
                   len(point) != 2 for point in (previous, current)):
            raise ValueError('Expected two bounded integer XY pairs')
        if not math.isfinite(denominator) or not 0.001 <= denominator <= 1e6:
            raise ValueError('Denominator outside bounded reference range')
        if not math.isfinite(bias) or not 0 <= bias <= 1:
            raise ValueError('Bias must be finite and in [0, 1]')
        dx, dy = (f32(f32(a - b) * f32(.01)) for a, b in zip(previous, current))
        self.delta = dx, dy
        bias = f32(bias)
        if previous_state == 1 and flag_b4:
            weight, bias = f32(self.config.state1_override), 0.0
        else:
            cap = 1.0
            if self.config.guard_enabled:
                if previous_state == 2:
                    large_on_both_axes = abs(dx) > 6 and abs(dy) > 6
                    if self.guard_active:
                        if large_on_both_axes:
                            self.counter = 20
                        else:
                            self.counter -= 1
                            if self.counter < 0:
                                self.counter, self.guard_active = 0, False
                    elif large_on_both_axes:
                        self.counter += 1
                        if self.counter >= 5:
                            self.counter, self.guard_active = 20, True
                    else:
                        self.counter = 0
                if self.guard_active:
                    cap = f32(.1)
            distance = f32(math.sqrt(f32(f32(dx * dx) + f32(dy * dy))))
            scaled = f32(f32(distance * 100.0) / f32(denominator))
            weight = min(cap, f32(scaled + bias))
        # This override has priority even when the earlier special case ran.
        if flag_b5:
            weight, bias = f32(self.config.final_override), 0.0
        return weight, bias
