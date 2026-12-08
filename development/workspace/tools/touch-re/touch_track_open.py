"""Track admission, first-free-slot selection and bounded counter arithmetic."""
from touch_geometry import f32


def select_slot(count, enabled, position, margin, bounds, blocked, statuses):
    if count >= 20:
        return None, 'capacity'
    reason = 'enabled'
    if not enabled:
        if margin <= 0:
            return None, 'disabled'
        x, y = position
        width, height = bounds
        if x < margin:
            reason = 'left'
        elif f32(width-x) < margin:
            reason = 'right'
        elif y < margin and blocked[0] == 0:
            reason = 'top'
        elif f32(height-y) < margin and blocked[1] == 0:
            reason = 'bottom'
        else:
            return None, 'interior'
    slot = next((i for i, status in enumerate(statuses) if status == 0), None)
    return slot, reason if slot is not None else 'no-slot'


def next_id(value):
    result = (value+1)&65535
    return 0 if result == 65534 else result
