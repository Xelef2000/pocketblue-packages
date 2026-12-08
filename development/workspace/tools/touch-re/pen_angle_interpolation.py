"""Four-sample pen tilt/azimuth interpolation with explicit missing sentinels."""


def fill_angle_gaps(history, value):
    history = list(history)
    if len(history) != 4 or any(type(v) is not int or not 0 <= v <= 65535 for v in (*history, value)):
        raise ValueError('Expected four uint16 samples and one uint16 angle')
    if history[3] != 65535:
        return tuple(history)
    first = 1 if history[1] == 65535 else 2 if history[2] == 65535 else 3
    previous = history[first-1]
    delta = value-previous
    if delta < -20000:
        delta += 36000
    elif delta > 20000:
        delta -= 36000
    step = abs(delta)//(5-first)
    if delta < 0:
        step = -step
    for i in range(first, 4):
        previous += step
        if previous < 0:
            previous += 36000
        elif previous > 36000:
            previous -= 36000
        history[i] = previous & 65535
    return tuple(history)


def interpolate_angle(history, value, mode):
    if len(history) != 4 or any(type(v) is not int or not 0 <= v <= 65535 for v in (*history, value)):
        raise ValueError('Expected four uint16 samples and one uint16 angle')
    history = tuple(history)
    if mode == 2:
        return 0, history
    if mode != 0:
        return history[0], history
    result = history[0]
    if value == 65535:
        if history[1] == 65535:
            return result, history
    elif history[0] == 65535:
        history = (value,)*4
        result = value
    elif history[3] == 65535:
        history = fill_angle_gaps(history, value)
    return result, (*history[1:], value)
