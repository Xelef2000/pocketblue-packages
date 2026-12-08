"""Detector unmatched-track action; history analysis remains a separate callback."""


def action(status, matched, retained):
    if status == 0:
        return 'free'
    if matched:
        return 'keep'
    if status == 1:
        return 'analyze'
    if status in (2, 4) and not retained:
        return 'close'
    return 'keep'
