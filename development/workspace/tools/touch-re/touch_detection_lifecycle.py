"""Detection status accounting and classification streaks."""


def change_status(old, new, active, allocated):
    if new > 4:
        return old, active, allocated
    was_active = old in (1, 2)
    if new == 0:
        if old:
            allocated = max(allocated-1, 0)
            if was_active:
                active = max(active-1, 0)
    elif new in (1, 2):
        if old == 0:
            allocated = (allocated+1)&255
        if not was_active:
            active = (active+1)&255
    elif was_active:
        active = max(active-1, 0)
    return new, active, allocated


def update_counters(kind, first, second, consecutive, flag):
    if kind < 6:
        if kind == 4:
            first, second = (first+1)&65535, 0
        else:
            first, second = 0, (second+1)&65535
    return first, second, ((consecutive+1)&65535) if flag == 1 else 0
