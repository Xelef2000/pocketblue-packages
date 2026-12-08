"""Owned forward-edge prediction and raw backward-position history consumption."""
import struct
from touch_backward_prediction import history_action
from touch_forward_prediction import forward_candidate
from touch_prediction_apply import prediction_route, hold_virtual, rejected_candidate
from touch_track_lifecycle import set_status


def fix_position(store, index, *, bounds, margin, movement_threshold, source,
                 previous_source, virtual_region):
    record = bytearray(store.records[index])
    read = lambda offset, fmt: struct.unpack_from('<'+fmt, record, offset)
    status = read(0xd4, 'I')[0]
    record[8:16] = record[:8]
    route = prediction_route(status, record[0x10d], record[0x154], record[0x148])
    closed = False
    check_virtual = False
    if route == 'backward':
        history = store.histories[index]
        phase, action = history_action(len(history), record[0x10f], status)
        if action == 'empty':
            record[0x10d] = 3
        else:
            record[0x10f] = phase
            if action == 'append':
                history.append(bytes(record[8:16]))
            sample = history.pop(0)
            if not isinstance(sample, bytes) or len(sample) != 8:
                raise ValueError('Tracker history entries must be raw eight-byte coordinates')
            record[8:16] = sample
            if not history:
                record[0x10d] = 3
    elif route == 'virtual':
        record[0x148] = 0
        check_virtual = True
    elif route == 'forward':
        state = dict(position=read(0, '2f'), predicted=read(0x20, '2f'),
            current=read(0x38, '2f'), previous=read(0x28, '2f'),
            rectangle=read(0x1d8, '4f'), status=status)
        accepted, candidate, _ = forward_candidate(state, bounds, margin,
            movement_threshold, source, (0., 0.))
        if accepted:
            struct.pack_into('<4f', record, 0, *candidate, *candidate)
            record[0x148] = 1
            if status != 5:
                updates = set_status(dict(mode=record[0x10d], streak=record[0xdb],
                    statistics=read(0x1cc, 'I')[0], source_flag=read(0x14c, 'I')[0]), 5, previous_source)
                for key, value in updates.items():
                    offset, fmt = dict(status=(0xd4, 'I'), streak=(0xdb, 'B'), statistics=(0x1cc, 'I'))[key]
                    struct.pack_into('<'+fmt, record, offset, value)
                closed = True
        else:
            record[0xd8], record[0x148], check_virtual = rejected_candidate(status, record[0xd8], record[0x148])
    if check_virtual and hold_virtual(read(0x40, '2f'), virtual_region, read(0x14c, 'I')[0]):
        record[0x148] = 1
    store.records[index] = bytes(record)
    return closed, route
