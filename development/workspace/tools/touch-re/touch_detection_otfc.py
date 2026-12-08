"""Per-track force-OTFC movement hysteresis and aggregate bounds."""
from touch_geometry import f32


def update_policy(enabled, threshold, delay, limits, delta, state, streak,
                  quality, quality_limit, bounds, aggregate, allowed):
    allowed = list(allowed)
    if not enabled:
        return state, streak, tuple(aggregate), tuple(allowed), 'disabled'
    distance = f32(f32(delta[0]*delta[0])+f32(delta[1]*delta[1]))
    if state == 1:
        if distance >= threshold:
            streak = 0
            allowed[0] = 0
            path = 'moving'
        else:
            streak = (streak+1)&255
            if streak > delay:
                streak, state = 0, 0
                path = 'settled'
            else:
                allowed[0] = 0
                path = 'waiting'
    elif distance < threshold:
        path = 'stationary'
    else:
        state = 1
        allowed[0] = 0
        path = 'started'
    if quality < quality_limit:
        allowed[1] = 0
    if state == 1:
        aggregate = (min(aggregate[0], bounds[0]), max(aggregate[1], bounds[2]),
                     min(aggregate[2], bounds[1]), max(aggregate[3], bounds[3]))
        if aggregate[1]-aggregate[0] > limits[0] or aggregate[3]-aggregate[2] > limits[1]:
            allowed[2] = 0
    return state, streak, tuple(aggregate), tuple(allowed), path
