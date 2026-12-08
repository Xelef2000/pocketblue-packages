"""Independent bounded tilt/azimuth median, hold and circular IIR stage."""

from collections import deque
from pen_pressure import f32


class AngleSmoother:
    def __init__(self):
        self.remaining = 0
        self.previous_unwrapped = 65535.0
        self.previous_output = 65535
        self.history = deque(maxlen=79)

    def update(self, value, state, threshold):
        if not isinstance(value, int) or not (0 <= value < 36000 or value == 65535):
            raise ValueError("Expected angle in [0, 36000) or invalid sentinel")
        if (
            state not in range(6)
            or not isinstance(threshold, int)
            or not 0 <= threshold <= 65535
        ):
            raise ValueError("Unmodeled state or threshold")
        if value == 65535:
            if state == 1 or self.remaining == 0:
                self.previous_output = 65535
                self.previous_unwrapped = 65535.0
                self.history.clear()
                return value
            self.remaining -= 1
            return self.previous_output
        self.remaining = 80
        unwrapped = float(value)
        if (
            self.previous_unwrapped != 65535.0
            and int(abs(unwrapped - self.previous_unwrapped)) > 20000
        ):
            unwrapped += -36000.0 if unwrapped > self.previous_unwrapped else 36000.0
        self.previous_unwrapped = unwrapped
        self.history.append(unwrapped)
        ordered = sorted(self.history)
        mid = len(ordered) // 2
        median = (
            ordered[mid]
            if len(ordered) % 2
            else (ordered[mid - 1] + ordered[mid]) * 0.5
        )
        if self.previous_output == 65535:
            output = int(median)
        else:
            output = self.previous_output
            if int(abs(median - output)) > 20000:
                median += -36000.0 if median > output else 36000.0
            if int(abs(median - output)) >= threshold:
                output = int(
                    f32(f32(f32(output) * f32(0.9)) + f32(f32(median) * f32(0.1)))
                )
        self.previous_output = output % 36000
        return self.previous_output
