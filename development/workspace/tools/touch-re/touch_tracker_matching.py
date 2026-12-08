"""Owned nearest-track selection and complete matching effects on tracker storage."""
from dataclasses import dataclass
import struct
from touch_geometry import f32
from touch_match_policy import match_policy
from touch_track_lifecycle import close_decision
from touch_tracker_close import FIELDS
from touch_tracker_update import update_track


@dataclass(frozen=True)
class TrackerMatchingContext:
    admission: dict
    closure: dict
    update_profile: object
    update_frame: object
    policy: dict


def nearest_track(store, report):
    position = struct.unpack_from('<2f', report)
    best, minimum = None, float.fromhex('0x1.fffffep+127')
    for index in store.order:
        record = store.records[index]
        if record[0x108] or store.status(index) in (0, 4, 5):
            continue
        delta = tuple(f32(a-b) for a, b in zip(position, struct.unpack_from('<2f', record, 0x20)))
        squared = f32(f32(delta[0]*delta[0])+f32(delta[1]*delta[1]))
        if squared < minimum:
            best, minimum = index, squared
    return best, minimum


def close_one(store, index, *, config, frame, previous_source):
    record = bytearray(store.records[index])
    state = {key: struct.unpack_from('<'+fmt, record, offset)[0]
             for key, (offset, fmt) in FIELDS.items()}
    state['history'] = len(store.histories[index])
    closed, updates, reason = close_decision(state, config, frame, store.active, previous_source)
    for key, value in updates.items():
        offset, fmt = FIELDS[key]
        struct.pack_into('<'+fmt, record, offset, value)
    store.records[index] = bytes(record)
    if closed:
        store.active = (store.active-1) & 255
    return closed, reason


def apply_action(store, index, report, action, *, context, matching_buffer):
    incoming = bytes(report)
    if action == 'account':
        slot = incoming[0x2b]
        matching_buffer[3*slot+2] = (matching_buffer[3*slot+2]+1) & 255
        record = bytearray(store.records[index])
        record[0x105] = slot
        store.records[index] = bytes(record)
    elif action == 'add':
        record = bytearray(store.records[index])
        record[0x155] = 1
        store.records[index] = bytes(record)
        incoming, _ = update_track(store, index, incoming,
            profile=context.update_profile, frame=context.update_frame)
        store.opened = (store.opened+1) & 255
    elif action in ('close', 'close-open'):
        close_one(store, index, **context.closure)
    elif action not in ('open', 'none'):
        raise ValueError('Unknown matching action: '+action)
    if action in ('open', 'close-open'):
        incoming, _, _ = store.open(incoming, **context.admission)
    return incoming


def match_single(store, index, report, source, squared_distance, *, context, matching_buffer):
    record = store.records[index]
    read = lambda offset, fmt: struct.unpack_from('<'+fmt, record, offset)[0]
    state = dict(context.policy, source=source, squared_distance=squared_distance,
        radius=read(0xf8, 'f'), status=store.status(index), report_age=report[0x2a],
        track_age=record[0x143], speed=read(0x4c, 'f'), streak=record[0xdb],
        report_position=struct.unpack_from('<2f', report),
        reported_position=struct.unpack_from('<2f', record, 0x18),
        track_enabled=record[0x155], report_enabled=report[0x29])
    action, gate = match_policy(state)
    incoming = apply_action(store, index, report, action, context=context, matching_buffer=matching_buffer)
    return incoming, action, gate


def add_finger(store, index, report, *, context, matching_buffer):
    action = 'add' if store.records[index][0x155] or report[0x29] else 'close-open'
    return apply_action(store, index, report, action, context=context, matching_buffer=matching_buffer), action
