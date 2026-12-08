"""Owned jitter filtering, including region and parameter-table selection."""
from dataclasses import dataclass
import struct
from touch_jitter import restrict
from touch_stretch import region_for_position


@dataclass(frozen=True)
class TrackerJitterProfile:
    tables: tuple
    region_flags: tuple
    axis: int
    length: float
    minimum: float
    settling_limit: int
    enabled: int


FIELDS = dict(x=(0, 'f'), y=(4, 'f'), anchor_x=(0xdc, 'f'), anchor_y=(0xe0, 'f'),
    status=(0xe4, 'I'), initial_age=(0xe8, 'I'), settling=(0xec, 'B'),
    positive_x=(0xed, 'B'), positive_y=(0xee, 'B'), negative_x=(0xef, 'B'),
    negative_y=(0xf0, 'B'), moving_age=(0xf2, 'H'))


def restrict_jitter(store, index, *, profile, source):
    record = bytearray(store.records[index])
    region = region_for_position(struct.unpack_from('<2f', record, 0x38),
        struct.unpack_from('<I', record, 0x198)[0], profile.axis, profile.length)
    alternate = int(bool(profile.region_flags[region]))
    table = profile.tables[alternate][int(bool(source))]
    state = {key: struct.unpack_from('<'+fmt, record, offset)[0]
             for key, (offset, fmt) in FIELDS.items()}
    result = restrict(state, struct.unpack_from('<2f', record, 0x160), table,
                      profile.minimum, profile.settling_limit)
    for key, (offset, fmt) in FIELDS.items():
        struct.pack_into('<'+fmt, record, offset, result[key])
    store.records[index] = bytes(record)
    return region, alternate
