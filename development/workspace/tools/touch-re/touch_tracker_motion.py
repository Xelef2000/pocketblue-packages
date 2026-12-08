"""Owned ingestion and motion prefix before history preparation/filter update."""
from dataclasses import dataclass
import struct
from touch_track_ingest import ingest
from touch_velocity import prediction_error, speed, reported_update
from touch_track_filters import distance_bucket
from touch_track_filter_selection import separation_status, iir_parameters
from touch_track_report_state import average_area


@dataclass(frozen=True)
class MotionPrefixProfile:
    size_limit: int
    streak_limit: int
    size_weight: float
    size_smoothing: int
    velocity_period: int
    velocity_half_period: int
    separation_limit: int
    iir: tuple
    reported: dict


def motion_prefix(store, index, report, *, profile, interval):
    record, incoming, _, _ = ingest(store.records[index], report, profile.size_limit,
        profile.streak_limit, profile.size_weight, profile.size_smoothing)
    record = bytearray(record)
    values = lambda offset, fmt: struct.unpack_from('<'+fmt, record, offset)
    read = lambda offset, fmt: values(offset, fmt)[0]
    status = read(0xd4, 'I')
    delta, error = prediction_error(values(0x38, '2f'), values(0x20, '2f'), status, read(0xf4, 'f'), 0.)
    struct.pack_into('<f', record, 0xf4, error)
    length, overall, vertical = speed(values(0x38, '2f'), values(0x28, '2f'), status, read(0x144, 'f'), interval)
    struct.pack_into('<2f', record, 0x48, overall, vertical)
    counter, first, second, selected = distance_bucket(record[0xd0], *values(0x80, '2f'),
        length, profile.velocity_period, profile.velocity_half_period)
    record[0xd0] = counter
    struct.pack_into('<3f', record, 0x7c, selected, first, second)
    record[0x104] = 0
    struct.pack_into('<f', record, 0x144, 0.)
    record[0x107], record[0x10b] = separation_status(record[0x107], record[0x10b],
        incoming[0x26], incoming[0x2e], profile.separation_limit)
    area = struct.unpack_from('<H', incoming, 0x22)[0]
    struct.pack_into('<f', record, 0x100, average_area(read(0x150, 'I'), read(0x100, 'f'), area))
    struct.pack_into('<H', record, 0xfc, area)
    enabled, alpha = iir_parameters(record[0x15a], read(0x15c, 'f'), values(0x58, '2f'),
        record[0x107], profile.reported['noise'], *profile.iir)
    record[0x15a] = enabled
    struct.pack_into('<f', record, 0x15c, alpha)
    fields = dict(current=(0x38, '2f'), predicted=(0x20, '2f'), reported=(0x18, '2f'),
        velocity=(0x58, '2f'), position_gain=(0x60, '2f'), velocity_gain=(0x68, '2f'),
        status=(0xd4, 'I'), age=(0x10c, 'B'), initial=(0xd8, 'B'))
    state = {key: values(offset, fmt) if fmt == '2f' else read(offset, fmt)
             for key, (offset, fmt) in fields.items()}
    updates, branches = reported_update(state, profile.reported, interval)
    for key, value in updates.items():
        offset, fmt = fields[key]
        struct.pack_into('<'+fmt, record, offset, *(value if isinstance(value, tuple) else (value,)))
    store.records[index] = bytes(record)
    return incoming, delta, error, branches
