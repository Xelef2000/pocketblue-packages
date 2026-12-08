"""Owned downstream tracker storage, initialization and admission."""
from dataclasses import dataclass
import struct
from touch_track_initialize import initial_fields, final_fields
from touch_track_open import select_slot, next_id


@dataclass(frozen=True)
class TrackerInitializationProfile:
    radius: int
    small_limits: tuple


class TrackerStore:
    def __init__(self):
        self.records = [bytes(0x1f0) for _ in range(20)]
        self.histories = [[] for _ in range(20)]
        self.order = []
        self.active = 0
        self.opened = 0
        self.identifier = 0

    def status(self, index):
        return struct.unpack_from('<I', self.records[index], 0xd4)[0]

    def initialize(self, index, report, *, profile, source, kind, mode,
                   identifier, config_byte, irregular):
        if len(report) < 52:
            raise ValueError('A complete 52-byte report is required')
        record = bytearray(initial_fields(self.records[index], report, mode,
                                         identifier, profile.radius))
        # The owned history replaces the native deque; no native pointers remain.
        record[0x110:0x140] = bytes(48)
        self.histories[index] = []
        self.records[index] = final_fields(record, report, source, kind,
            config_byte, irregular, profile.small_limits[int(bool(source & 255))])

    def open(self, report, *, profile, source, kind, config_byte, irregular,
             margin, bounds, blocked):
        if len(report) != 52:
            raise ValueError('Expected a 52-byte tracker input')
        incoming = bytearray(report)
        incoming[0x2c] = 1
        index, reason = select_slot(self.active, incoming[0x29],
            struct.unpack_from('<2f', incoming), margin, bounds, blocked,
            [self.status(i) for i in range(20)])
        if index is not None:
            self.initialize(index, incoming, profile=profile, source=source,
                kind=kind, mode=0, identifier=self.identifier,
                config_byte=config_byte, irregular=irregular)
            self.opened = (self.opened+1) & 255
            self.active = (self.active+1) & 255
            self.identifier = next_id(self.identifier)
            self.order.append(index)
        return bytes(incoming), index, reason
