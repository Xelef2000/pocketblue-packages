"""Bounded thumb heuristic with caller-supplied features and thresholds.

Feature names are numeric pending semantic verification. A match overrides
four class scores; it is not itself a final accept/reject decision.
"""
from touch_geometry import f32


def thumb_scores(features, limits, signal, minimum_signal, kind, near_edge,
                 edge_penalty, class_biases):
    if len(features) != 3 or len(limits) != 3 or len(class_biases) != 4:
        raise ValueError('Invalid feature/model shape')
    if not (all(low <= value <= high for value, (low, high) in zip(features, limits))
            and signal >= minimum_signal and kind < 2):
        return None
    penalty = float(edge_penalty) if near_edge == 1 else 0.
    result = []
    for index, bias in enumerate(class_biases):
        if not -(2**31) < bias < 2**31:
            raise ValueError('Unsupported signed bias')
        value = f32(-bias) if index == 2 else f32(-.5-f32(bias))
        result.append(f32(value-penalty))
    return result
