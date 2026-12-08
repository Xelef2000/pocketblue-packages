"""Owned tracker status changes, list retirement and forced closure."""
import struct
from touch_track_lifecycle import set_status


def set_tracker_status(store, index, status, *, previous_source):
    record = bytearray(store.records[index])
    state = dict(mode=record[0x10d], streak=record[0xdb],
        statistics=struct.unpack_from('<I', record, 0x1cc)[0],
        source_flag=struct.unpack_from('<I', record, 0x14c)[0])
    for key, value in set_status(state, status, previous_source).items():
        offset, fmt = dict(status=(0xd4, 'I'), streak=(0xdb, 'B'), statistics=(0x1cc, 'I'))[key]
        struct.pack_into('<'+fmt, record, offset, value)
    store.records[index] = bytes(record)


def clean_tracks(store, *, previous_source):
    for index in store.order:
        set_tracker_status(store, index, 0, previous_source=previous_source)
    store.order = []
    store.active = 0


def retire_old_tracks(store, *, previous_source):
    retained = []
    for index in store.order:
        status = store.status(index)
        if status == 4 or (status == 5 and not store.records[index][0x148]):
            set_tracker_status(store, index, 0, previous_source=previous_source)
        else:
            retained.append(index)
    store.order = retained


def force_close_tracks(store, *, previous_source):
    for index in store.order:
        if store.status(index) not in (4, 5):
            set_tracker_status(store, index, 5, previous_source=previous_source)
            store.active = (store.active-1) & 255
