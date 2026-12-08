"""Independent bounded adaptive Kalman noise controls, not the matrix filter."""

import math
from pen_pressure import f32


def measurement_noise(previous, current):
    if any(not math.isfinite(v) or not 0 <= v <= 1e6 for v in (previous, current)):
        raise ValueError("Measurement scalar outside bounded range")
    previous, current = f32(previous), f32(current)
    old_weight, new_weight = (0.2, 0.8) if previous > current else (0.8, 0.2)
    filtered = f32(f32(previous * f32(old_weight)) + f32(current * f32(new_weight)))
    # The decompiler omitted this lower clamp; verified against ARM64 FMAX.
    deficit = f32(1.0 - max(filtered, 0.5))
    response = 0.0 if filtered > 1.0 else f32(deficit + deficit)
    noise = f32(f32(f32(response * response) * 32.0) + f32(0.2))
    return filtered, float(noise)


def process_noise(previous_speed, previous_xy, current_xy, previous_counter, counter):
    if not math.isfinite(previous_speed) or not 0 <= previous_speed <= 1e6:
        raise ValueError("Previous speed outside bounded range")
    if (
        len(previous_xy) != 2
        or len(current_xy) != 2
        or any(
            not math.isfinite(v) or abs(v) > 2**20
            for p in (previous_xy, current_xy)
            for v in p
        )
    ):
        raise ValueError("Expected bounded XY pairs")
    if any(
        not isinstance(v, int) or not 0 <= v <= 255 for v in (previous_counter, counter)
    ):
        raise ValueError("Counters must be uint8")
    elapsed = (counter - previous_counter) & 255
    if elapsed == 0:
        raise ValueError("Zero counter delta not modeled by this finite reference")
    dx, dy = (b - a for a, b in zip(previous_xy, current_xy))
    speed = math.sqrt(dx * dx + dy * dy) / elapsed
    filtered = previous_speed * 0.8 + speed * 0.2
    noise = 0.22 if filtered > 200 else (max(filtered, 0.0) / 200.0) * 0.2 + 0.02
    return filtered, speed, noise
