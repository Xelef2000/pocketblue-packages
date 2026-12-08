"""Independent separation hysteresis and coordinate-smoothing selection."""
from touch_geometry import f32


def separation_status(status, counter, classification, indicator, threshold):
    target = 3 if classification == 3 and indicator != 0 else 1
    if status not in (1, 3):
        return status, counter
    if status == target:
        return status, 0
    counter = (counter+1) & 255
    return (target, 0) if counter >= threshold else (status, counter)


def iir_parameters(enabled, alpha, velocity, separation, high_noise,
                   configured, velocity_limit, initial_alpha, decay):
    if configured == 0:
        return 0, alpha
    if (abs(velocity[0]) <= velocity_limit and abs(velocity[1]) <= velocity_limit
            and (high_noise == 1 or separation == 3)):
        return 1, initial_alpha
    if enabled != 1:
        return enabled, alpha
    alpha = f32(alpha-decay)
    return (1 if alpha > 0. else 0), alpha
