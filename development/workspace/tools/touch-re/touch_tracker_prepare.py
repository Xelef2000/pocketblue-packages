"""Owned downstream tracker frame preparation and handoff feedback gate."""
from dataclasses import dataclass
import struct
from touch_coordinate_policy import add, mul
from touch_single_handoff import single_handoff


@dataclass(frozen=True)
class TrackerPreparation:
    delta: float
    noise: int
    blocked: tuple
    irregular: int
    carried: int
    flag: int


@dataclass
class TrackerFrameState:
    previous_flag: int = 0
    current_flag: int = 0
    blocked: tuple = (0, 0)
    delta: float = 0.
    high_noise: int = 0
    enough_velocity: int = 0

    def prepare(self, store, frame, *, velocity_threshold):
        store.opened = 0
        self.delta = frame.delta
        self.blocked = frame.blocked
        keep = self.current_flag == 1 and (frame.irregular == 1 or frame.carried == 1)
        self.current_flag = 1 if keep else self.previous_flag
        self.previous_flag = frame.flag
        for index in store.order:
            record = bytearray(store.records[index])
            record[0x108] = 0
            record[0x106] = record[0x105]
            record[0x105] = 255
            status = store.status(index)
            if status in (2, 3) and not frame.irregular:
                position = struct.unpack_from('<2f', record, 0x18 if status == 2 else 0x20)
                velocity = struct.unpack_from('<2f', record, 0x58)
                struct.pack_into('<2f', record, 0x20,
                    *(add(p, mul(v, frame.delta)) for p, v in zip(position, velocity)))
            store.records[index] = bytes(record)
        # Stock uses storage slot zero's velocity, not the linked-list head.
        velocity = struct.unpack_from('<f', store.records[0], 0x70)[0]
        self.enough_velocity = int(store.active == 1 and velocity >= velocity_threshold)
        self.high_noise = int(self.enough_velocity and frame.noise == 1)
        return frame.noise


def tracker_handoff(store, *, source):
    if not store.order:
        return None
    record = store.records[store.order[0]]
    return single_handoff(source=source, status=struct.unpack_from('<I', record, 0xd4)[0],
        pending=record[0x154], mode=record[0x10d], border=record[0x1d4], enabled=record[0x155])
