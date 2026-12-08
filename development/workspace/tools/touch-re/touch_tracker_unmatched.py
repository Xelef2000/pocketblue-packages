"""Complete unmatched-track pass over owned reports and persistent track storage."""
import struct
from touch_track_unmatched import needs_match, candidate_distance
from touch_tracker_matching import close_one, match_single


def handle_unmatched(store, reports, *, enabled, contexts, matching_buffer):
    incoming = list(reports)
    actions = []
    if store.opened >= store.active:
        return incoming, tuple(actions)
    for index in store.order:
        record = store.records[index]
        if not needs_match(record[0x108], store.status(index)):
            continue
        selected, minimum = None, float.fromhex('0x1.fffffep+127')
        if enabled:
            prediction = struct.unpack_from('<2f', record, 0x20)
            for slot, report in enumerate(incoming):
                value = candidate_distance(struct.unpack_from('<2f', report), prediction,
                                           report[0x2c], report[0x2d], minimum)
                if value is not None:
                    selected, minimum = slot, value
        context = contexts[index]
        if selected is None:
            close_one(store, index, **context.closure)
            actions.append('close')
        else:
            incoming[selected], action, _ = match_single(store, index, incoming[selected],
                1, minimum, context=context, matching_buffer=matching_buffer)
            actions.append(action)
    return incoming, tuple(actions)
