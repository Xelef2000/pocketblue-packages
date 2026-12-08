"""Independent bounded model of pen ring-signal history/recovery.

State-machine reconstruction, not a signal detector or learned position model.
Counters count calls, not elapsed time. The 3.0 pair is the stock invalid
history sentinel; it is not a physical-distance threshold.
"""
from dataclasses import dataclass


@dataclass
class RingHistory:
    x: float = 3.0
    y: float = 3.0
    remaining: int = 0
    recovery: int = 0
    force: int = 0

    def __post_init__(self):
        if not (0 <= self.remaining <= 0xffffffff and
                0 <= self.recovery <= 0xffffffff and 0 <= self.force <= 255):
            raise ValueError('Counters/flag must fit the stock unsigned fields')

    def reset(self):
        self.x = self.y = 3.0
        self.remaining = self.recovery = self.force = 0

    def use_history(self):
        return self.remaining != 0

    def force_centroids(self):
        return bool(self.force or self.recovery)

    def during_corruption(self):
        return bool(self.remaining or self.force or self.recovery)

    def valid_history(self):
        return self.x != 3.0 and self.y != 3.0

    def start(self):
        if not self.during_corruption():
            self.remaining = 40

    def get_history(self):
        # The stock leaf wraps on zero; callers normally guard use_history().
        self.remaining = (self.remaining - 1) & 0xffffffff
        if not self.remaining and not self.force_centroids():
            self.force = 1
            self.x = self.y = 3.0
        return self.x, self.y

    def set_history(self, x, y):
        self.x, self.y = x, y
        self.remaining = 0
        if self.force:
            if not self.recovery:
                self.recovery = 10
            self.force = 0
        elif self.recovery:
            self.recovery -= 1

    def missing_signal(self):
        if self.recovery:
            self.force = 1
            self.recovery = 0
