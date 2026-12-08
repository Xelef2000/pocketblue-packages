"""Retained pen pressure interpolation and delayed report-history filling."""
from dataclasses import dataclass


def signed16(value):
    return ((value + 32768) & 65535) - 32768


@dataclass
class PressureReport:
    pressure: int
    flags: int
    category: int
    xy: tuple = (0, 0)
    window: int = 0


@dataclass
class PressureInterpolation:
    current: int = 0
    target: int = 0
    step: int = 0
    awaiting: int = 0
    recovery: int = 0

    def sample(self, report, *, threshold, force=False):
        if report.flags & 2:
            if not force and signed16(self.target-report.pressure) > threshold:
                self.recovery = 1
                report.flags &= 253
                self.current = report.pressure
                return
            self.current, self.target = self.target, report.pressure
            self.step = signed16((signed16(self.target)-signed16(self.current)) >> 2)
        else:
            if (self.step < 0 and self.current > self.target
                    or self.step > 0 and self.current < self.target):
                self.current = (self.current+self.step) & 65535
            report.flags |= 2
        report.pressure = self.current

    def update(self, report, history, *, prior_category, missing_count, threshold):
        if prior_category == 1:
            self.awaiting = int(not (report.flags & 2))
            if report.flags & 2:
                self.current = self.target = report.pressure
                self.step = 0
            return
        if self.awaiting:
            if not report.flags & 2:
                return
            self.target = report.pressure
            self.current = self.target*9//10
            if missing_count:
                self.step = signed16((self.target-self.current)//missing_count)
                for item in history:
                    if item.flags & 2:
                        break
                    item.pressure = self.current
                    item.flags |= 2
                    self.current = (self.current+self.step) & 65535
            self.current = self.target
            self.step = self.awaiting = 0
            return
        if self.recovery:
            if not report.flags & 2:
                return
            self.recovery = 0
            for i, item in enumerate(history):
                if item.category != 1 and not item.flags & 2:
                    item.flags |= 2
                    item.pressure = self.current
                    for following in history[i:]:
                        self.sample(following, threshold=threshold, force=True)
                    break
        self.sample(report, threshold=threshold)
