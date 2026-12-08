"""Independent, bounded reference for the observed stock pressure smoother.

Track-state numbers retain their observed numeric meaning. This models only
the pressure stage, not contact classification or the complete pen pipeline.
"""
import math
import struct


def f32(value):
    return struct.unpack('<f', struct.pack('<f', value))[0]


class PressureSmoother:
    def __init__(self, alpha, threshold):
        if not math.isfinite(alpha) or not 0 <= alpha <= 1:
            raise ValueError('Reference supports finite alpha in [0, 1]')
        if not isinstance(threshold, int) or not 0 <= threshold <= 65535:
            raise ValueError('Threshold must be uint16')
        self.alpha = f32(alpha)
        self.threshold = threshold
        self.previous = 0

    def update(self, pressure, track_state):
        if not isinstance(pressure, int) or not 0 <= pressure <= 65535:
            raise ValueError('Pressure must be uint16')
        if track_state == 1:
            self.previous = 0
        elif self.previous == 0:
            self.previous = pressure
        elif abs(pressure - self.previous) < self.threshold:
            # A full-scale reading bypasses the small-change hold.
            if pressure == 4096:
                self.previous = pressure
        else:
            new_part = f32(self.alpha * pressure)
            old_part = f32(f32(1.0 - self.alpha) * self.previous)
            self.previous = int(f32(new_part + old_part))
        return self.previous
