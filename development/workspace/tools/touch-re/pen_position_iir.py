"""Bounded independent position IIR stage, not the complete position estimator.

Numeric state and region identifiers are deliberately not assigned unverified
physical meanings. Previous position/state are owned by the surrounding flow.
"""

from dataclasses import dataclass
import math
from pen_position_alpha import AlphaConfig, PositionAlpha
from pen_pressure import f32


@dataclass(frozen=True)
class IIRConfig:
    alpha: AlphaConfig
    # (bias, displacement denominator), indexed by report category.
    categories: tuple
    normal_bias: float
    special_bias: float
    transition_cap: float
    transition_samples: int
    edge_cap: float

    def __post_init__(self):
        if len(self.categories) < 4:
            raise ValueError("Need at least four categories")
        weights = [
            self.normal_bias,
            self.special_bias,
            self.transition_cap,
            self.edge_cap,
        ]
        weights.extend(item[0] for item in self.categories)
        if any(not math.isfinite(v) or not 0 <= v <= 1 for v in weights):
            raise ValueError("Weights must be finite and in [0, 1]")
        if any(
            not math.isfinite(d) or not 0.001 <= d <= 1e6 for _, d in self.categories
        ):
            raise ValueError("Denominator outside bounded reference range")
        if (
            not isinstance(self.transition_samples, int)
            or not 0 <= self.transition_samples <= 255
        ):
            raise ValueError("Transition count must be uint8")


class PositionIIR:
    def __init__(self, config):
        self.config = config
        self.alpha = PositionAlpha(config.alpha)
        self.previous_regions = (0, 0)
        self.transition_remaining = 0

    def update(
        self,
        previous,
        current,
        previous_state,
        current_state,
        *,
        category=0,
        previous_mode=0,
        regions=(0, 0),
        speeds=(0.0, 0.0),
        report_mode=0,
        flag_b4=False,
        flag_b5=False,
        flag_b9=False,
        flag_ba=False,
        normal_override=None,
        edge_override=None,
    ):
        if any(len(p) != 2 for p in (previous, current, regions, speeds)):
            raise ValueError("Expected pairs")
        if any(
            not isinstance(v, int) or abs(v) > 2**20
            for p in (previous, current)
            for v in p
        ):
            raise ValueError("Expected bounded integer positions")
        if previous_state not in range(6) or current_state not in range(6):
            raise ValueError("Unmodeled track state")
        if not isinstance(category, int) or not 0 <= category < len(
            self.config.categories
        ):
            raise ValueError("Unmodeled category")
        if any(not math.isfinite(v) for v in speeds):
            raise ValueError("Speeds must be finite")
        for v in (normal_override, edge_override):
            if v is not None and (not math.isfinite(v) or not 0 <= v <= 1):
                raise ValueError("Override must be finite and in [0, 1]")
        if previous_state == 0:
            return tuple(float(v) for v in current)
        normalized = lambda state: 2 if state == 5 else state
        if normalized(previous_state) != normalized(current_state):
            weight = 1.0 if previous_state == 1 else 0.5
            self.transition_remaining = 0
        else:
            bias, denominator = self.config.categories[category]
            if previous_state >= 2:
                bias = (
                    self.config.special_bias
                    if previous_mode == 2
                    else self.config.normal_bias
                )
                denominator = self.config.categories[3][1]
            weight, _ = self.alpha.update(
                previous,
                current,
                previous_state,
                denominator,
                bias,
                flag_b4=flag_b4,
                flag_b5=flag_b5,
            )
            if regions != self.previous_regions or flag_b9 or flag_ba:
                self.transition_remaining = self.config.transition_samples
            if self.transition_remaining:
                weight = min(weight, f32(self.config.transition_cap))
                self.transition_remaining -= 1
            edge = report_mode != 1 and any(
                r >= 4 and f32(s) > 100 for r, s in zip(regions, speeds)
            )
            if edge:
                weight = (
                    min(weight, f32(self.config.edge_cap))
                    if edge_override is None
                    else f32(edge_override)
                )
            elif normal_override is not None:
                weight = f32(normal_override)
        self.previous_regions = tuple(regions)
        # ARM64 uses separate vector multiply/add, not fused multiply-add.
        return tuple(
            float(f32(f32(f32(b - a) * weight) + f32(a)))
            for a, b in zip(previous, current)
        )
