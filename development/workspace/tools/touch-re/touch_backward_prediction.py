"""Backward position history policy, independent of deque allocation/storage."""


def history_action(count, phase, status):
    """An empty queue finishes; otherwise toggle phase and optionally retain input."""
    if count == 0:
        return phase, 'empty'
    return phase ^ 1, 'append' if phase != 0 and status == 2 else 'pop'


def history_slot(index):
    """Each stock deque block holds 512 raw pairs of 32-bit coordinates."""
    return index // 512, (index % 512) * 8


def consumed_history(start, count):
    """Return the new cursor/count and whether native storage may reclaim a block."""
    if count <= 0:
        raise ValueError('Cannot consume empty history')
    return start + 1, count - 1, start + 1 >= 1024
