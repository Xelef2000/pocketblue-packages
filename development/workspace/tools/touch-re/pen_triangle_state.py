"""Pen position-method transitions and retained triangle correction.

Candidate geometry and tuning are supplied by the caller. Statistics are four
wrapping counters, ordered 3→6, 6→3, 6→7, 7→6. No private model data is embedded.
"""
from dataclasses import dataclass
from pen_interpolation_correction import signed32
from pen_triangle_correction import triangle_correction


@dataclass
class TriangleState:
    methods: tuple
    candidates: tuple
    delta: tuple = (0, 0)
    active: int = 0

    def remember(self, methods, candidates):
        self.methods = tuple(methods)
        self.candidates = tuple(tuple(p) for p in candidates)

    def select(self, *, enabled, methods, candidates, statistics):
        if len(methods) != 2 or len(self.methods) != 2 or any(
                type(m) is not int or not 0 <= m <= 10 for m in (*methods, *self.methods)):
            raise ValueError('Unsupported position method')
        if len(candidates) != 10 or len(self.candidates) != 10:
            raise ValueError('Expected ten position candidates')
        if len(statistics) != 4:
            raise ValueError('Expected four transition counters')
        old = self.methods
        if not enabled or 10 in (*old, *methods) or (old == tuple(methods) and not self.active):
            self.remember(methods, candidates)
            self.delta = (0, 0)
            return False, tuple(statistics)
        if old == tuple(methods):
            return True, tuple(statistics)
        retain_x = (old[0] == 6 and (methods[0] in (3, 7) or methods[1] == 7)
                    or old[0] == 3 and methods[0] not in (3, 6))
        retain_y = (old[1] == 6 and (methods[1] in (3, 7) or methods[0] == 7)
                    or old[1] == 3 and methods[1] not in (3, 6))
        delta = []
        for axis, retained in enumerate((retain_x, retain_y)):
            table = self.candidates if retained else candidates
            delta.append(signed32(table[old[axis]][axis] - table[methods[axis]][axis] + self.delta[axis]))
        self.delta = tuple(delta)
        statistics = list(statistics)
        for i, (a, b) in enumerate(((3, 6), (6, 3), (6, 7), (7, 6))):
            if a in old and b in methods:
                statistics[i] = (statistics[i] + 1) & 0xffffffff
                break
        return True, tuple(statistics)

    def update(self, xy, *, report_state, enabled, methods, candidates,
               previous_xy, current_xy, weight, statistics):
        if report_state not in (7, 8):
            return tuple(xy), tuple(statistics)
        selected, statistics = self.select(enabled=enabled, methods=methods,
            candidates=candidates, statistics=statistics)
        if not selected:
            return tuple(xy), statistics
        correction = triangle_correction(self.delta, previous_xy, current_xy, weight, True)
        self.active = int(correction is not None)
        self.remember(methods, candidates)
        self.delta = (0, 0) if correction is None else correction
        return tuple(signed32(a+b) for a, b in zip(xy, self.delta)), statistics
