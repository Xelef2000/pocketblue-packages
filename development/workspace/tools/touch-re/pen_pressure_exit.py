"""Pressure taper and report disposition at pen exit, with explicit bounds."""
from pen_interpolation_correction import signed32
from pen_pressure_interpolation import signed16


def border_bitmap(xy, bounds, margin):
    x, y = xy
    left, right, top, bottom = bounds
    bits = 1 if x < signed32(left+margin) else 4 if signed32(right-x) < margin else 0
    return bits | (2 if y < signed32(top+margin) else 8 if signed32(bottom-y) < margin else 0)


def exit_pressure(state, history, *, missing_count, bounds):
    if not state.recovery:
        return list(history), [], missing_count
    pending = list(history)
    actions = []
    while pending and (pending[0].category == 1 or pending[0].flags & 2):
        actions.append(('free', pending.pop(0)))
        missing_count = (missing_count-1) & 255
    if pending and pending[0].flags & 1 and border_bitmap(pending[0].xy, bounds, 1000) == 0:
        count = trailing = 0
        for item in pending:
            if item.window == 1:
                count = (count+trailing+1) & 65535
                trailing = 0
            elif item.window == 2:
                trailing = (trailing+1) & 65535
            else:
                break
        state.current = (state.target-(state.step & 65535)) & 65535
        if signed16(count) < 2:
            state.current //= 2
            state.step = 0
        else:
            state.step = signed16((state.current-state.current//3)//count)
        for item in pending:
            state.current = (state.current-(state.step & 65535)) & 65535
            item.pressure = state.current
            item.flags |= 2
            actions.append(('emit' if item.flags & 1 else 'free', item))
        pending = []
        missing_count = 0
    state.recovery = 0
    return pending, actions, missing_count
