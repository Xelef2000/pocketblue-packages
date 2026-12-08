"""Single-contact handoff eligibility after downstream tracker processing."""


def single_handoff(*, source, status, pending, mode, border, enabled):
    """Return the shared flag to publish, or None to leave shared state intact.

    Inputs describe the first downstream tracker slot, not a firmware blob.
    The caller handles an absent slot by skipping this operation.
    """
    if source != 1:
        return None
    if status in (2, 3):
        return 0 if not pending else None
    if status == 1 and (mode == 2 or border) and enabled:
        return border & 1
    return None
