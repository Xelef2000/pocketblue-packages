"""Independent tip-amplitude normalization and per-identity two-value history."""
import math


def tip_normalizer(amplitudes, methods, history, active, phase):
    if len(amplitudes) != 10 or any(not math.isfinite(v) or v < 0 for v in amplitudes):
        raise ValueError('Expected ten finite nonnegative amplitudes')
    if len(methods) != 2 or len(history) != 2:
        raise ValueError('Expected method/history pairs')
    if not 0 <= active <= 255 or not 0 <= phase <= 255:
        raise ValueError('State flags must fit bytes')
    history = tuple(history)
    if tuple(methods) == (4, 4):
        value = history[1]
    else:
        total = 0.0
        for i in range(5):
            total += amplitudes[i]
            total += amplitudes[5+i]
        value = 1.0 / total if total else float('inf')
        if phase == 2:
            history = (value, history[0] if active else history[1])
            active = active if active else 1
        else:
            active = 0
    return value, history, active, ((4, 4) if value == -1.0 else tuple(methods))
