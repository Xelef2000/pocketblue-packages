"""Independent retained-correction transition; caller supplies scalar state.

Numeric categories/methods retain their observed values. This is not position
interpolation or a timer policy. Integer geometry arithmetic wraps at 32 bits;
distance/weight arithmetic is binary32, with ties rounded away from zero.
"""
from dataclasses import dataclass
import math
from pen_pressure import f32


def signed32(n):
    return ((n + 2**31) % 2**32) - 2**31


def norm32(pair):
    square = signed32(sum(v * v for v in pair))
    return f32(math.sqrt(f32(square))) if square >= 0 else float('nan')


def round_away(n):
    value = math.floor(n + .5) if n >= 0 else math.ceil(n - .5)
    return min(2**31 - 1, max(-2**31, value))


@dataclass
class InterpolationCorrection:
    retained: tuple = (0, 0)
    previous: tuple = (0, 0)
    previous_xy: tuple = (0, 0)
    methods: tuple = (10, 10)

    def update(self, *, category, report_state, valid, hold, xy, correction,
               methods, mode, previous_mode, prior_category, weight):
        pairs = (self.retained, self.previous, self.previous_xy, xy, correction)
        if any(len(p) != 2 or any(type(v) is not int or not -2**31 <= v < 2**31
                                 for v in p) for p in pairs):
            raise ValueError('Expected signed32 geometry pairs')
        if any(len(p) != 2 or any(type(v) is not int or not 0 <= v < 2**32
                                 for v in p) for p in (self.methods, methods)):
            raise ValueError('Expected uint32 method pairs')
        if mode not in (0, 1, 2) or previous_mode not in (0, 1, 2):
            raise ValueError('Unsupported interpolation mode')
        if any(type(v) is not int or not 0 <= v < 2**32
               for v in (category, report_state, prior_category)):
            raise ValueError('Expected uint32 categories')
        if any(type(v) is not int or not 0 <= v <= 255 for v in (valid, hold)):
            raise ValueError('Expected raw byte flags')
        if not math.isfinite(weight) or not 0 <= weight <= 100:
            raise ValueError('Unsupported correction weight')
        if category == 0:
            return correction, valid, hold
        output_valid = 1
        if mode == 1:
            self.retained = self.previous
            hold = 1
        elif mode == 2:
            self.retained = (0, 0)
            output_valid = 0
        elif report_state not in (7, 8):
            output_valid = int(previous_mode != 2)
        elif valid:
            changed = methods != self.methods
            if previous_mode != 0 or changed:
                self.methods = methods
            limit = ((previous_mode == 0 and changed and category in (2, 3)) or
                     (previous_mode != 0 and category == 2 and prior_category != 2))
            result = correction
            if limit:
                delta = tuple(signed32(a-b) for a, b in zip(correction, self.retained))
                distance = norm32(delta)
                # NaN comparisons follow unordered stock behavior: copy input.
                if distance < 300 and distance > 5:
                    movement = norm32(tuple(signed32(a-b) for a, b in zip(xy, self.previous_xy)))
                    allowance = f32(f32(weight) * movement)
                    if allowance < distance:
                        ratio = f32(allowance / distance)
                        result = tuple(signed32(old + round_away(f32(ratio * f32(d))))
                                       for old, d in zip(self.retained, delta))
            self.retained = result
            self.previous_xy = xy
        self.previous = self.retained
        return self.retained, output_valid, hold
