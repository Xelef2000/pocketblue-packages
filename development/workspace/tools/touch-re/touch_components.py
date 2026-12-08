"""Owned storage for a bounded connected-component scan.

Encoding, lookup tables, neighbor scratch vectors and limits are caller inputs.
This composes scan/grouping/moment primitives without native objects or pointers.
It produces provisional labels and link pairs, not final touch contacts.
"""
from dataclasses import dataclass
import math
from touch_geometry import f32
from touch_blob_labels import resolve_labels
from touch_blob_moments import junction_moments, add_moments, union_bounds
from touch_ccl_scan import scan, sample_cutoff
from touch_cell_grouping import group_cell


@dataclass
class Component:
    moments: tuple
    bounds: tuple
    count: int
    max_count: int
    index: int
    label: int
    minimum: int
    state: int = 4


class ComponentScan:
    def __init__(self, *, heat, heat_stride, parent_labels, parent_roots,
                 label_width, label_height, origin, bounds, target,
                 baseline, signal_table, threshold, encoding_offset,
                 encoding_step, moment_step, moment_floor, diagonals,
                 vectors, max_blobs, pair_capacity, visited=0):
        if not 0 < heat_stride <= 288 or len(heat) % heat_stride:
            raise ValueError('Invalid heat storage')
        if len(parent_labels) != len(heat) or len(parent_roots) != 256:
            raise ValueError('Invalid parent labels')
        if len(signal_table) != 256 or not all(math.isfinite(v) for v in signal_table):
            raise ValueError('Expected 256 finite signal values')
        if not all(math.isfinite(v) for v in (baseline, threshold, moment_step, moment_floor)):
            raise ValueError('Nonfinite component parameters')
        if not 0 < max_blobs < 255 or not 0 < pair_capacity <= 4096:
            raise ValueError('Invalid component capacity')
        if not 0 < label_width <= 288 or not 0 < label_height <= 288:
            raise ValueError('Invalid label storage')
        if len(vectors) != 4 or any(len(vector) != 4 for vector in vectors):
            raise ValueError('Expected four neighbor vectors')
        self.heat, self.heat_stride = bytes(heat), heat_stride
        self.parent_labels, self.parent_roots = bytes(parent_labels), bytes(parent_roots)
        self.label_width, self.label_height = label_width, label_height
        self.origin, self.bounds, self.target = origin, bounds, target
        self.baseline, self.signal_table, self.threshold = f32(baseline), tuple(f32(value) for value in signal_table), f32(threshold)
        self.encoding_offset, self.encoding_step = encoding_offset, encoding_step
        self.moment_step, self.moment_floor = moment_step, moment_floor
        self.diagonals, self.vectors = diagonals, [list(vector) for vector in vectors]
        self.max_blobs, self.pair_capacity = max_blobs, pair_capacity
        self.labels = bytearray(label_width*label_height)
        self.components, self.pairs = [], []
        self.pair_count = 0
        self.visited, self.last_index, self.last_label = visited, -1, 0
        self.finished = False
        self.finalized = False
        self.status = None
        self.roots = bytes(256)
        self.active_count = 0
        self.maximum_cells = 0

    def _heat_offset(self, x, y):
        if not 0 <= x < self.heat_stride or not 0 <= y < len(self.heat)//self.heat_stride:
            raise ValueError('Neighbor outside heat storage')
        return y*self.heat_stride+x

    def _label_offset(self, x, y):
        u, v = x-self.origin[0], y-self.origin[1]
        # Native neighbor indexing is linear: a column just past a narrow
        # row can alias the next row's first cell. Bound storage, not x alone.
        offset = v*self.label_width+u
        if not 0 <= offset < len(self.labels):
            raise ValueError('Neighbor outside label storage')
        return offset

    def _signal(self, x, y):
        return self.signal_table[self.heat[self._heat_offset(x, y)]]

    def run(self):
        if self.finished:
            raise ValueError('A scan instance can only run once')
        self.finished = True
        # Empty outer loops do not evaluate the encoding cutoff.
        if self.bounds[1] > self.bounds[3]:
            self.status = 0
            return 0
        cutoff = sample_cutoff(self.baseline, self.encoding_offset, self.encoding_step)
        def clear(x, y):
            self.labels[self._label_offset(x, y)] = 0
        def visit(x, y, sample):
            self.visited = (self.visited+1) & 65535
            def join(label):
                if not 1 <= label <= len(self.components):
                    raise ValueError('Invalid provisional label')
                blob = self.components[label-1]
                delta = junction_moments(self.signal_table[sample], self.baseline,
                    self.moment_step, x, y, self.moment_floor)
                blob.moments = add_moments(blob.moments, delta)
                blob.bounds = union_bounds(blob.bounds, (x, y, x, y))
                blob.count = (blob.count+1) & 65535
                blob.max_count = max(blob.max_count, blob.count)
                blob.minimum = min(blob.minimum, sample)
                self.labels[self._label_offset(x, y)] = label
            def link(first, second):
                self.pairs.append((first, second))
                self.pair_count += 1
                if self.pair_count >= self.pair_capacity:
                    self.pair_count = self.pair_capacity-1
                    return 0xffffffff
                return 0
            def create():
                self.last_index += 1
                if self.last_index >= self.max_blobs:
                    return 0xffffffff
                self.last_label += 1
                self.labels[self._label_offset(x, y)] = self.last_label
                self.components.append(Component(junction_moments(self.signal_table[sample],
                    self.baseline, self.moment_step, x, y), (x, y, x, y),
                    1, 1, self.last_index, self.last_label, sample))
                return 0
            return group_cell(x, y, self.bounds, *self.vectors, self.diagonals,
                self._signal, self.threshold,
                lambda u, v: self.labels[self._label_offset(u, v)], join, link, create,
                current_signal=self.signal_table[sample])
        self.status = scan(self.bounds, cutoff, self.target, clear,
            lambda x, y: self.parent_roots[self.parent_labels[self._heat_offset(x, y)]],
            lambda x, y: self.heat[self._heat_offset(x, y)], visit)

        return self.status

    def finalize(self, *, signal_threshold, roots=None, maximum_cells=0):
        """Resolve provisional links, merge moments and mark eligible blobs."""
        if self.status != 0 or self.finalized:
            raise ValueError('Only a successful, unfinalized scan can be finalized')
        if not math.isfinite(signal_threshold):
            raise ValueError('Nonfinite eligibility threshold')
        threshold = f32(signal_threshold)
        table = bytearray(resolve_labels(self.roots if roots is None else roots,
            self.pairs[:self.pair_count], self.last_index))
        # Reject invalid caller roots before changing any component.
        if any(root > len(self.components) for root in table[:self.last_label+1]):
            raise ValueError('Root exceeds available components')
        for label in range(self.last_label+1):
            root = table[label]
            if root in (0, label):
                table[label] = label
            else:
                if label == 0:
                    raise ValueError('Zero cannot name a component')
                source, target = self.components[label-1], self.components[root-1]
                target.moments = add_moments(source.moments, target.moments)
                target.bounds = union_bounds(source.bounds, target.bounds)
                target.minimum = min(source.minimum, target.minimum)
                source.state, source.label = 4, 0
                target.count = (target.count+source.count) & 65535
        self.pairs.clear()
        self.pair_count = 0
        self.maximum_cells = maximum_cells
        for blob in self.components:
            if blob.label == 0:
                blob.state = 4
            elif blob.count > 2 or threshold < self.signal_table[blob.minimum]:
                blob.state = 1
                self.active_count = (self.active_count+1) & 255
                self.maximum_cells = max(self.maximum_cells, blob.count)
            else:
                blob.state, blob.label = 4, 0
        self.roots = bytes(table)
        self.finalized = True
