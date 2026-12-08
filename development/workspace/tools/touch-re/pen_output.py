"""Independent reference for the recovered pen output boundary.

This is not a pen reconstruction algorithm or a drop-in library. Unknown ABI
fields are preserved explicitly; no proprietary binary is needed to run it.
"""
from dataclasses import dataclass
import struct


@dataclass(frozen=True)
class PenOutput:
    counter: int
    flags: int
    x: int
    y: int
    pressure: int
    tilt_x: int
    tilt_y: int
    unknown_24: int
    unknown_28: int

    @classmethod
    def from_intermediate(cls, record):
        if len(record) != 32:
            raise ValueError('Expected a 32-byte intermediate record')
        source_flags = record[1]
        # Presence, contact and side-button occupy different bits at this ABI.
        flags = ((source_flags & 0x18) | ((source_flags >> 1) & 1)
                 | ((source_flags & 1) << 2) | ((source_flags & 4) << 3))
        x, y, pressure, tx, ty, counter = struct.unpack_from('<iiHhhH', record, 4)
        unknown_a, unknown_b = struct.unpack_from('<IH', record, 24)
        return cls(counter, flags, x, y, pressure, tx, ty, unknown_a, unknown_b)

    def callback_record(self, *, unknown_prefix, device_identity):
        # Require callers to supply unknown bytes; never invent their meaning.
        if len(unknown_prefix) != 2 or len(device_identity) != 8:
            raise ValueError('Expected 2-byte prefix and 8-byte device identity')
        return unknown_prefix + struct.pack(
            '<BiiHhhIH8s', self.flags, self.x, self.y, self.pressure,
            self.tilt_x, self.tilt_y, self.unknown_24, self.unknown_28, device_identity)


def pressure_to_output(value):
    """Observed uint16 input -> saturated output, with binary32 multiplication."""
    if not isinstance(value, int) or not 0 <= value <= 65535:
        raise ValueError('Pressure input must be uint16')
    factor = struct.unpack('<f', struct.pack('<f', 65535 / 4096))[0]
    product = struct.unpack('<f', struct.pack('<f', value * factor))[0]
    return int(min(product, 65535.0))
