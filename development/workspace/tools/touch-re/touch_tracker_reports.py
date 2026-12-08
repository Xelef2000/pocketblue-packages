"""Owned tracker report assembly, split-display gap policy and counters."""
from dataclasses import dataclass
import struct
from touch_coordinate_policy import add, sub, mul, f32
from touch_track_lifecycle import set_status


@dataclass(frozen=True)
class TrackerReportProfile:
    pitch: tuple
    scale: tuple
    swapped: bool
    maximum: int
    split_disabled: bool
    topology: int
    axis: int
    geometry: tuple
    gap: float


class TrackerReports:
    def __init__(self):
        self.data = bytearray(4+20*24)
        self.gaps = [0]*5

    @property
    def count(self):
        return self.data[0]


def split_report(record, report, *, profile, track_geometry):
    read = lambda offset, fmt: struct.unpack_from('<'+fmt, record, offset)[0]
    if (profile.split_disabled or profile.topology != 2
            or profile.geometry[profile.axis] != profile.geometry[profile.axis+4]):
        return True
    mode, axis = read(0x198, 'I'), read(0x1c8, 'I')
    if axis not in (0, 1):
        raise ValueError('Invalid tracker split axis')
    width = read(0x1c6, 'H')
    edge = track_geometry[axis+2]
    current = record[0x1c2]
    if mode == 2:
        value = mul(read(0x38+axis*4, 'f'), 100.)
        current = int(f32((edge-400) & 0xffffffff) <= value < f32((edge+width+400) & 0xffffffff))
        record[0x1c3], record[0x1c2] = record[0x1c2], current
    if current and not record[0x1c3] and abs(read(0x58+axis*4, 'f')) > 10.:
        record[0x188] = 1
    elif record[0x1c5] and not record[0x1c4]:
        record[0x188] = 0
    offset = (profile.axis ^ bool(profile.swapped))*4
    value = struct.unpack_from('<f', report, offset)[0]
    mapped = mode == 2 and f32(edge) <= value < f32((edge+width) & 0xffffffff)
    keep = True
    if mapped:
        lift = report[20]
        if read(0x14c, 'I') == 0 or not (lift or record[0x188]):
            keep = False
        else:
            report[:] = record[0x170:0x188]
            if lift:
                report[20] = 1
        record[0x1c5], record[0x1c4] = record[0x1c4], 1
    else:
        boundary = add(profile.gap, f32(profile.geometry[profile.axis+2]))
        if value > boundary:
            struct.pack_into('<f', report, offset, sub(value, profile.gap))
        record[0x1c5], record[0x1c4] = record[0x1c4], 0
        record[0x170:0x188] = report
    return keep


def assemble_tracker_reports(store, reports, *, profile, track_geometries,
                             sequence, previous_source):
    reports.data[0] = 0
    for index in store.order:
        record = bytearray(store.records[index])
        read = lambda offset, fmt: struct.unpack_from('<'+fmt, record, offset)[0]
        status = read(0xd4, 'I')
        if record[0x154] or status not in (2, 3, 4, 5):
            continue
        forced = not record[0x156]
        if forced:
            updates = set_status(dict(mode=record[0x10d], streak=record[0xdb],
                statistics=read(0x1cc, 'I'), source_flag=read(0x14c, 'I')), 5, previous_source)
            for key, value in updates.items():
                offset, fmt = dict(status=(0xd4, 'I'), streak=(0xdb, 'B'), statistics=(0x1cc, 'I'))[key]
                struct.pack_into('<'+fmt, record, offset, value)
            store.active = (store.active-1) & 255
            record[8:16] = record[16:24]
            status = 5
        start = 4+reports.count*24
        report = bytearray(reports.data[start:start+24])
        if len(report) != 24:
            raise ValueError('Tracker report capacity exceeded')
        axes = (1, 0) if profile.swapped else (0, 1)
        for output_axis, axis in enumerate(axes):
            struct.pack_into('<f', report, output_axis*4,
                mul(read(8+axis*4, 'f'), profile.pitch[axis]))
            struct.pack_into('<f', report, 8+output_axis*4,
                mul(mul(read(0x50+axis*4, 'f'), profile.scale[axis]), profile.pitch[axis]))
        report[16:18] = record[0x158:0x15a]
        report[18:20] = record[0x8a:0x8c]
        report[20] = int(status == 4 or (status == 5 and not record[0x148]))
        keep = split_report(record, report, profile=profile, track_geometry=track_geometries[index])
        report[21] = int(forced)
        reports.data[start:start+24] = report
        record[16:24] = record[8:16]
        if keep:
            previous = read(0x1d0, 'I')
            gap = (sequence-previous) & 0xffffffff
            if previous and gap > 1:
                bucket = 0 if gap < 6 else 1 if gap < 11 else 2 if gap < 51 else 3 if gap <= 100 else 4
                reports.gaps[bucket] = (reports.gaps[bucket]+1) & 0xffffffff
            struct.pack_into('<I', record, 0x1d0, sequence)
            reports.data[0] += 1
            if not report[20]:
                struct.pack_into('<I', record, 0x14c, (read(0x14c, 'I')+1) & 0xffffffff)
        store.records[index] = bytes(record)
        if reports.count >= profile.maximum:
            break
