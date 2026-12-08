"""Frame gap arithmetic used by detector tracking (including stock wrap behavior)."""


def sequence_gap(previous,current):
    return current-previous if current>=previous else current+(previous^65535)


def clear_pending(enabled,limit,gap):
    return enabled==1 and gap>=limit
