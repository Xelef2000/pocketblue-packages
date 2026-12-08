"""Independent bounded interpolation state transitions; numeric states retained.

Field meanings beyond the observed transitions remain unresolved. This does not
implement history management or interpolate a report. Clock is injected so the
two-second boundary and the stock double-read path can be tested explicitly.
"""
from dataclasses import dataclass


@dataclass
class InterpolationState:
    mode: int = 0
    previous_mode: int = 0
    timestamp_ns: int = 0

    def update(self, *, valid, pair, category, report_state, prior_category,
               noisy_mode, report_mode, hold, clock):
        if self.mode not in (0, 1, 2):
            raise ValueError('Unsupported interpolation state')
        if len(pair) != 2 or any(type(v) is not int or not -32768 <= v <= 32767 for v in pair):
            raise ValueError('Expected two signed 16-bit fields')
        if any(type(v) is not int or not 0 <= v <= 0xffffffff
               for v in (category, report_state, prior_category, noisy_mode, report_mode)):
            raise ValueError('Expected unsigned 32-bit report category/state')
        self.previous_mode = self.mode
        if not valid or -1 in pair:
            if self.mode == 0:
                if category in (1, 3, 4) and report_state != 7:
                    return False
                self.mode = 1
                self.timestamp_ns = clock()
                return True  # Clear the two three-element history tuples.
            if self.mode == 1:
                now = clock()
                if category == 2:
                    return False
                if prior_category == 2:
                    self.timestamp_ns = clock()
                elif float(now - self.timestamp_ns) / 1e9 > 2.0:
                    self.mode = 2
            return False
        if noisy_mode == 1 or report_mode == 3:
            self.mode = 2
        elif category in (1, 3):
            self.mode = 0
        elif self.mode != 0:
            if self.mode == 1 and prior_category in (2, 5) and category not in (2, 5):
                self.timestamp_ns = clock()
            elif category in (2, 5) and not (prior_category in (2, 5) and hold):
                self.mode = 0
        return False
