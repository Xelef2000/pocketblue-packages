"""Owned false-separation hold and matching-radius expansion."""
import struct
from touch_coordinate_policy import add
from touch_tracker_retirement import set_tracker_status


def false_separation(store, indices, detected_count, sequence, *, age_limit,
                     missed_limit, radius_step, delta, previous_source, first_index=None):
    if detected_count == len(indices):
        return False
    # Native reads the first supplied slot even when tracked count is zero.
    first = indices[0] if indices else first_index
    if first is None:
        raise ValueError('An explicit first slot is required for an empty group')
    started = struct.unpack_from('<H', store.records[first], 0xfc)[0]
    age = abs((sequence & 65535)-started) & 255
    if not age < age_limit or any(store.status(index) == 1 for index in indices):
        return False
    held = max((store.records[index][0x104] for index in indices), default=0) < missed_limit
    for index in indices:
        if held:
            set_tracker_status(store,index,3,previous_source=previous_source)
        record = bytearray(store.records[index])
        if held:
            elapsed = struct.unpack_from('<f',record,0x144)[0]
            struct.pack_into('<f',record,0x144,add(delta,elapsed))
            record[0x104] = (record[0x104]+1) & 255
        radius = struct.unpack_from('<f',record,0xf8)[0]
        struct.pack_into('<f',record,0xf8,add(radius_step,radius))
        store.records[index] = bytes(record)
    return held
