"""Policy for applying forward candidates or consuming backward history."""
from touch_classifier_tree import inside_virtual_area


def prediction_route(status, mode, blocked, held):
    if status in (2, 3) and mode == 1 and blocked == 0:
        return 'backward'
    if status not in (3, 5):
        return 'idle'
    return 'virtual' if held == 1 else 'forward'


def hold_virtual(position, region, source):
    return inside_virtual_area(position, region) and source in (1, 2)


def rejected_candidate(status, pending, held):
    if status != 5:
        return pending, held, False
    if pending == 1:
        pending, held = 0, 1
    return pending, held, True
