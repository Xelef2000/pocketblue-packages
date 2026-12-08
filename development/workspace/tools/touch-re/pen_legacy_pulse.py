"""Independent legacy pulse selection; neutral enums, uint32 magnitudes.

The weighted comparisons use binary64 and ARM64's saturating float-to-uint32
conversion, not overflowing integer multiplication. Caller initializes pulse.
"""


def maximum_pulse(a, b, c):
    if not all(isinstance(v, int) and 0 <= v <= 0xffffffff for v in (a, b, c)):
        raise ValueError('Magnitudes must be uint32')
    magnitudes = [min(int(v * gain), 0xffffffff)
                  for v, gain in zip((a, b, c), (1.14, 0.62, 0.57))]
    index = max(range(3), key=magnitudes.__getitem__)
    return index + 2, magnitudes[index]


class PulseSelector:
    def __init__(self):
        self.count = 0
        self.enabled = False

    def update(self, reference, a, b, c, threshold, pulse=0):
        if not all(isinstance(v, int) and 0 <= v <= 0xffffffff
                   for v in (reference, threshold)):
            raise ValueError('Reference and threshold must be uint32')
        if pulse not in range(5) or self.count not in range(256):
            raise ValueError('Unmodeled pulse or counter')
        selected, magnitude = maximum_pulse(a, b, c)
        if magnitude < reference * 0.8:
            port, pulse = 1, 1
        elif magnitude <= reference * 1.2:
            port, pulse = 2, 1
        else:
            port = 0
        if pulse == 1:
            if self.count == 0:
                self.count, self.enabled = 1, True
            elif not self.enabled:
                return False, 0, port
            return True, 1, port
        if self.count:
            self.count -= 1
            if self.count == 0:
                self.enabled = False
        return threshold * reference <= magnitude * 100, selected, port
