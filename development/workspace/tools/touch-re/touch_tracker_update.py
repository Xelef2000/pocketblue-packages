"""Complete owned matched-report update through history, filters and eligibility."""
from dataclasses import dataclass
import struct
from touch_tracker_motion import motion_prefix
from touch_tracker_history import prepare_history
from touch_tracker_jitter import restrict_jitter
from touch_tracker_kalman import update_kalman
from touch_match_limit import match_limit
from touch_track_filters import coordinate_iir
from touch_track_report_state import report_eligibility
from touch_classifier_tree import inside_virtual_area


@dataclass(frozen=True)
class TrackerUpdateProfile:
    motion: object
    history: object
    jitter: object
    kalman: object
    match_limits: dict
    source_delays: tuple
    noise_delay: int
    virtual_region: tuple | None


@dataclass(frozen=True)
class TrackerUpdateFrame:
    interval: float
    source: int
    special: int
    region: int
    gate: int
    irregular: int
    thresholds: tuple
    snrs: tuple
    count: int


def update_track(store, index, report, *, profile, frame):
    incoming, error_delta, error, _ = motion_prefix(store, index, report,
        profile=profile.motion, interval=frame.interval)
    if store.status(index) == 1 and store.records[index][0x10d] != 3:
        prepare_history(store, index, profile=profile.history, source=frame.source,
                        frame_flag=frame.special, irregular=frame.irregular)
    record = bytearray(store.records[index])
    read = lambda offset, fmt: struct.unpack_from('<'+fmt, record, offset)[0]
    fields = dict(distance=(0x7c, 'f'), separation=(0x107, 'B'), status=(0xd4, 'I'),
        vx=(0x58, 'f'), vy=(0x5c, 'f'), vertical_speed=(0x4c, 'f'), mode=(0x10d, 'B'),
        edge_counter=(0x140, 'B'), x=(0x28, 'f'), y=(0x2c, 'f'), area=(0x100, 'f'), age=(0x150, 'I'))
    state = {key: read(offset, fmt) for key, (offset, fmt) in fields.items()}
    radius, counter, _ = match_limit(state, profile.match_limits, error_delta, error, frame.source)
    struct.pack_into('<f', record, 0xf8, radius)
    record[0x140] = counter
    position = coordinate_iir(struct.unpack_from('<2f', record, 0x18),
        struct.unpack_from('<2f', record, 0x168), read(0x15c, 'f'), record[0x15a])
    struct.pack_into('<4f', record, 0x160, *(position+position))
    store.records[index] = bytes(record)
    if profile.jitter.enabled == 1 and store.status(index) != 1:
        restrict_jitter(store, index, profile=profile.jitter, source=frame.source)
    else:
        record = bytearray(store.records[index])
        struct.pack_into('<2f', record, 0, *position)
        store.records[index] = bytes(record)
    update_kalman(store, index, profile=profile.kalman, interval=frame.interval,
        source=frame.source, thresholds=frame.thresholds, snrs=frame.snrs, count=frame.count)
    record = bytearray(store.records[index])
    if record[0x10d] != 2:
        struct.pack_into('<I', record, 0xd4, 2)
        record[0xdb] = 0
    state = dict(age=read(0x150, 'I'), noise=profile.motion.reported['noise'],
        noise_delay=profile.noise_delay, frame_gate=frame.gate,
        source_delay=profile.source_delays[int(frame.region == 1)], valid=record[0x156],
        source_flag=read(0x14c, 'I'), pending=record[0x154], status=read(0xd4, 'I'),
        mode=record[0x10d], kind=incoming[0x26], source=frame.source, frame_special=frame.special,
        inside=inside_virtual_area(struct.unpack_from('<2f', record, 0x40), profile.virtual_region))
    enabled, pending, reason = report_eligibility(state)
    record[0x155], record[0x154] = enabled, pending
    struct.pack_into('<I', record, 0x150, (read(0x150, 'I')+1) & 0xffffffff)
    store.records[index] = bytes(record)
    return incoming, reason
