"""Owned backward-history preparation with explicit geometry and tuning."""
from dataclasses import dataclass
import struct
from touch_backward_gates import border_threshold, backward_direction
from touch_history_preparation import preparation_route, border_mask, interpolation_count, interpolation_step
from touch_history_line import line_from_points, on_border


@dataclass(frozen=True)
class TrackerHistoryProfile:
    bounds: tuple
    border_bases: tuple
    border_step: float
    direction_limits: tuple
    line_thresholds: tuple


def prepare_history(store, index, *, profile, source, frame_flag, irregular):
    record = bytearray(store.records[index])
    current, previous, older = (struct.unpack_from('<2f', record, off) for off in (0x38, 0x28, 0x30))
    route = preparation_route(record[0x10d], source, frame_flag, current, previous, profile.bounds)
    history = store.histories[index]
    if route == 'finished':
        record[0x10d] = 3
    elif route == 'threshold':
        threshold = border_threshold(profile.border_bases, profile.border_step,
            source, frame_flag, record[0x157], irregular, record[0x141], record[0x1c1], current, previous)
        mask = border_mask(current, previous, profile.bounds, threshold)
        record[0x10e], record[0x10d] = mask, 2 if mask else 3
    elif route == 'seed':
        history.append(bytes(record[0x28:0x30]))
        record[0x10d], record[0x10f] = 1, 0
    else:
        direction = backward_direction(current, previous, older, record[0x10e],
                                       record[0x142], *profile.direction_limits)
        if not direction:
            record[0x10d] = 3
        else:
            record[0x10d], record[0x10f] = 1, 1
            line = line_from_points(older, previous, profile.line_thresholds, 0)
            border = on_border(direction, *line, profile.bounds)
            history.append(struct.pack('<2f', *border))
            count = interpolation_count(previous, older, border)
            accumulated = border
            for _ in range(max(count, 0)):
                accumulated = interpolation_step(border, older, accumulated, count)
                history.append(struct.pack('<2f', *accumulated))
            history.extend((bytes(record[0x30:0x38]), bytes(record[0x28:0x30])))
    store.records[index] = bytes(record)
    return route
