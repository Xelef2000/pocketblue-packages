"""Owned tracker closure, including irregular-event grace across active tracks."""
import struct
from touch_coordinate_policy import add
from touch_track_lifecycle import close_decision, set_status


FIELDS = dict(x=(0x20, 'f'), y=(0x24, 'f'), velocity=(0x70, 'f'),
    status=(0xd4, 'I'), streak=(0xdb, 'B'), age=(0xf2, 'H'), radius=(0xf8, 'f'),
    missed=(0x104, 'B'), match=(0x106, 'B'), checked=(0x108, 'B'), small=(0x109, 'B'),
    mode=(0x10d, 'B'), elapsed=(0x144, 'f'), source_flag=(0x14c, 'I'),
    special=(0x188, 'B'), statistics=(0x1cc, 'I'))


def close_tracks(store, *, config, frame, carried, irregular_count,
                 previous_source, array_delta, array_radius_step):
    reasons = []
    for index in store.order:
        record = bytearray(store.records[index])
        state = {key: struct.unpack_from('<'+fmt, record, offset)[0]
                 for key, (offset, fmt) in FIELDS.items()}
        state['history'] = len(store.histories[index])
        if carried == 1 and irregular_count < 10:
            if state['status'] in (0, 1, 4, 5):
                continue
            updates = set_status(state, 3, previous_source)
            updates.update(elapsed=add(array_delta, state['elapsed']),
                           radius=add(array_radius_step, state['radius']))
            reason = 'irregular'
        else:
            if state['status'] in (0, 4, 5):
                continue
            closed, updates, reason = close_decision(state, config, frame,
                                                     store.active, previous_source)
            if closed:
                store.active = (store.active-1) & 255
        for key, value in updates.items():
            offset, fmt = FIELDS[key]
            struct.pack_into('<'+fmt, record, offset, value)
        store.records[index] = bytes(record)
        reasons.append(reason)
    return tuple(reasons)
