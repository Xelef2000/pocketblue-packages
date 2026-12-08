"""Independent bounded legacy pen button decision and hysteresis stages.

These operate on decoded port enums / signed signal components, not raw HID.
Port numbers and mapping bytes intentionally retain neutral names.
"""


def analyze_button(first, second, a, b, c, d):
    if first not in (0, 1) or second not in (0, 1):
        raise ValueError('Flags must be binary')
    if not all(isinstance(v, int) and -32768 <= v <= 32767 for v in (a, b, c, d)):
        raise ValueError('Signal components must be signed 16-bit')
    dot = (a >> 4) * (c >> 4) + (b >> 4) * (d >> 4)
    return (1 if dot > 0 else first, 1 if dot < 0 else second)


def combine_port(port, previous, first, second, mapping_first=8, mapping_second=4):
    if port not in range(3) or previous not in range(3):
        raise ValueError('Unmodeled port')
    if first not in (0, 1) or second not in (0, 1):
        raise ValueError('Flags must be binary')
    eraser_first, eraser_second = mapping_first == 8, mapping_second == 8
    if port == 2 and previous == 1:
        if (first and eraser_first) or (second and eraser_second):
            port = 1
        if (first and not eraser_first) or (second and not eraser_second):
            return 1, int(eraser_first), int(eraser_second)
    elif port == 2 and previous == 0:
        if (first and eraser_first) or (second and eraser_second):
            port, first, second = 0, 0, 0
        if (first and not eraser_first) or (second and not eraser_second):
            port = 0
    elif port == 1:
        if (first and not eraser_first) or (second and not eraser_second):
            port = 0
    return port, first, second


class LegacyHysteresis:
    def __init__(self):
        self.count_zero = self.count_one = 0
        self.valid = False
        self.previous = 0

    def update(self, port, mode, first, second, mapping_first=8, mapping_second=4):
        if port not in range(3) or self.previous not in range(3):
            raise ValueError('Unmodeled port')
        if first not in (0, 1) or second not in (0, 1) or mode not in range(256):
            raise ValueError('Invalid decoded flags or mode')
        if not all(isinstance(v, int) and 0 <= v <= 255
                   for v in (self.count_zero, self.count_one)):
            raise ValueError('Counters must be bytes')
        if mode != 3:
            self.count_zero = self.count_one = 0
            self.valid, self.previous = False, port
            return first, second
        if port == 0:
            self.count_one = 0
            self.count_zero = (self.count_zero + 1) & 255
            if self.count_zero >= 3:
                self.count_zero = 3
                self.valid, self.previous = True, 0
        elif port == 1:
            self.count_zero = 0
            self.count_one = (self.count_one + 1) & 255
            if self.count_one >= 3:
                self.count_one = 3
                self.valid, self.previous = True, 1
        else:
            self.previous = port
        if not self.valid:
            self.previous = port
        elif self.previous != port:
            if self.previous == 1:
                first, second = int(mapping_first == 8), int(mapping_second == 8)
            elif self.previous == 0:
                first = 0 if mapping_first == 8 else first
                second = 0 if mapping_second == 8 else second
        return first, second
