"""Independent bounded voltage averaging stage; no model weights or device I/O."""
from dataclasses import dataclass
import math
import struct


def f32(value):
    return struct.unpack('<f', struct.pack('<f', value))[0]


@dataclass
class VoltageAverage:
    accumulator: float
    count: int
    alpha: float
    last_average: float

    def update(self, sample, valid=True, enabled=True):
        """Return a new persisted average, or None when no update is published.

        Caller owns pen-identity resets and persistence. Lift alone does not
        reset this state. Publication begins on update 300, not at a timer.
        """
        if not valid or not enabled:
            return None
        if (not all(math.isfinite(v) for v in (self.accumulator, self.alpha, sample))
                or not 0 <= self.alpha < 1 or not 0 <= self.count <= 0xffffffff):
            raise ValueError('Unsupported averaging state')
        self.accumulator = f32(f32(f32(self.accumulator) * f32(self.alpha)) + f32(sample))
        self.count = (self.count + 1) & 0xffffffff
        if self.count < 300:
            return None
        self.last_average = f32(f32(1.0 - f32(self.alpha)) * self.accumulator)
        return self.last_average
