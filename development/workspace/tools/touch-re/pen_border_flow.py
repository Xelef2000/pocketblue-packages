"""Owned border prediction and cropping over an explicit report graph.

Node tokens preserve ABI storage bytes but are never dereferenced. The caller
supplies allocation/free operations and the initial graph.
"""

import math
import struct
from pen_pressure import f32
from pen_boundary_crop import crop_boundary, i32, quotient


def get(data, off, fmt="I"):
    return struct.unpack_from("<" + fmt, data, off)[0]


def put(data, off, value, fmt="I"):
    struct.pack_into("<" + fmt, data, off, value)


def integer(v):
    if math.isnan(v):
        return 0
    if not math.isfinite(v):
        return -(2**31) if v < 0 else 2**31 - 1
    return min(2**31 - 1, max(-(2**31), int(v)))


def divide(a, b):
    if b:
        return f32(a / b)
    return float("nan") if not a else math.copysign(float("inf"), a)


def norm(x, y):
    return f32(math.sqrt(f32(f32(x * x) + f32(y * y))))


def xy(data, off=0):
    return struct.unpack_from("<2i", data, off)


def set_xy(data, pair):
    struct.pack_into("<2i", data, 0, *pair)


def bitmap(point, bounds, margin=0):
    x, y = point
    a, b, c, d = bounds
    return (1 if x < a + margin else 4 if b - x < margin else 0) | (
        2 if y < c + margin else 8 if d - y < margin else 0
    )


def intersection(point, previous, bounds, mask):
    x, y = point
    px, py = previous
    lo_x, hi_x, lo_y, hi_y = bounds
    ox, oy = x, -1
    if mask & 5:
        ox = lo_x if mask & 1 else hi_x
        oy = (
            y if x == px else i32(py + quotient(i32((ox - px) * (y - py)), i32(x - px)))
        )
        if oy < lo_y:
            mask = 2
        if oy > hi_y:
            oy = -1
    if oy < lo_y:
        oy = lo_y if mask & 2 else hi_y
        ox = x if y == py else quotient(i32((oy - y) * px - (oy - py) * x), i32(py - y))
    return ox, oy


class Node:
    def __init__(self, token, data):
        self.token = token
        self.data = bytearray(data)
        self.next = None

    def link(self, node):
        self.next = node
        put(self.data, 0x18, node.token if node else 0, "Q")


class BorderFlow:
    def __init__(self, data, config, first, second, allocate, free):
        self.data = bytearray(data)
        self.config = bytes(config)
        self.first, self.second = first, second
        self.allocate, self.free = allocate, free

    def save(self, which, node):
        setattr(self, which, node)
        put(
            self.data,
            0x10 if which == "first" else 0x18,
            node.token if node else 0,
            "Q",
        )

    def release(self, node):
        if self.data[0x25] > 1:
            self.second.link(node)
            node = self.second
        self.first.link(node)
        self.data[0x25] = 0
        return self.first

    def reduce_distance(self):
        distance = integer(f32(f32(get(self.data, 0x20, "h")) * f32(0.6)))
        put(self.data, 0x20, ((distance + 32768) & 65535) - 32768, "h")

    def backward(self, node, acquisition, bounds):
        d, cfg, report = self.data, self.config, node.data
        category = get(report, 0xA8)
        if category == 0:
            d[0x22] = 0
            return self.release(node) if d[0x25] else node
        if not d[0x23]:
            if not 0 <= acquisition <= 4:
                raise ValueError("Unsupported acquisition profile index")
            d[0x20:0x22] = cfg[4 + acquisition * 2 : 6 + acquisition * 2]
            mask = bitmap(xy(report), bounds)
            if not mask:
                if d[0x24]:
                    d[0x24:0x26] = bytes(2)
                    if category in (2, 5):
                        set_xy(
                            self.first.data,
                            intersection(
                                xy(report), xy(self.first.data), bounds, get(d, 0x28)
                            ),
                        )
                        self.first.link(node)
                        d[0x22] = 1
                        return self.first
                    self.free(self.first)
                if get(report, 0x98) == 0:
                    self.reduce_distance()
                margin = integer(f32(get(d, 0x2C, "f") * f32(get(d, 0x20, "h"))))
                mask = bitmap(xy(report, 0x2C), bounds, margin)
                put(d, 0x28, mask)
                if not mask:
                    d[0x22] = 1
                    return node
                self.save("first", node)
                d[0x23] = d[0x25] = 1
            elif category in (2, 5):
                put(d, 0x28, mask)
                if d[0x25]:
                    self.free(self.first)
                self.save("first", node)
                d[0x24] = d[0x25] = 1
            else:
                if d[0x24]:
                    self.free(self.first)
                    d[0x24:0x26] = bytes(2)
                self.free(node)
            return None
        if d[0x25] == 1:
            if get(report, 0x98) == 0:
                self.reduce_distance()
            self.save("second", node)
            d[0x25] = 2
            return None
        if get(report, 0x98):
            first = self.first.data
            mask = get(d, 0x28)
            threshold = 10 if get(first, 0x98) else 45
            dt = (report[8] - first[8]) & 255
            valid_mask = 0
            for axis, pair in ((0, 5), (1, 10)):
                side = mask & pair
                delta = i32(
                    get(report, 0x2C + 4 * axis, "i") - get(first, 0x2C + 4 * axis, "i")
                )
                inward = (
                    delta
                    if side == (1 << axis)
                    else i32(-delta)
                    if side == (4 << axis)
                    else 0
                )
                if side and quotient(inward, dt) >= threshold:
                    valid_mask |= side
            if valid_mask:
                point = intersection(
                    xy(report), xy(self.second.data), bounds, valid_mask
                )
                raw = xy(first, 0x2C)
                displacement = norm(
                    *(f32(i32(v - p)) for v, p in zip(xy(report, 0x2C), raw))
                )
                speed = divide(displacement, f32(f32(dt) * f32(3.75)))
                limit = get(d, 0x2C, "f")
                speed = limit if limit <= speed else speed
                distance = norm(*(f32(i32(v - p)) for v, p in zip(raw, point)))
                if distance < f32(speed * f32(get(d, 0x20, "h"))):
                    set_xy(first, point)
                    for target, source in (
                        (self.second.data, report),
                        (first, self.second.data),
                    ):
                        if get(target, 0x98) == 0:
                            target[0x84:0x8A] = source[0x84:0x8A]
                            target[0x98:0x9C] = source[0x98:0x9C]
        d[0x22] = 1
        return self.release(node)

    def crop(self, node, bounds):
        d, cfg, report = self.data, self.config, node.data
        point, category, mask, clear = crop_boundary(
            xy(report),
            xy(d, 0x30),
            bounds,
            get(report, 0xA8),
            get(cfg, 0x10, "h"),
            get(cfg, 0xE, "h"),
            started=bool(d[0x22]),
            prediction_enabled=bool(cfg[0x1C]),
            previous_valid=bool(d[0x109]),
        )
        set_xy(report, point)
        put(report, 0xA8, category)
        if clear:
            d[0x22:0x24] = bytes(2)
        return mask

    def forward(self, node, mask, bounds):
        d, cfg, report = self.data, self.config, node.data
        if get(report, 0xA8) or not d[0x10A]:
            return node
        if not mask:
            raw = xy(d, 0x5C)
            mask = bitmap(raw, bounds)
            # Native high-Y branch reaches prediction without adding bit 8.
            if raw[1] > bounds[3]:
                mask &= ~8
            if not mask and raw[1] <= bounds[3]:
                dt = (report[8] - d[0x38]) & 255
                old_dt = (d[0x38] - d[0x108]) & 255
                older_raw = xy(d, 0x100)
                point = tuple(
                    i32(
                        v + integer(f32(divide(f32(i32(v - p)), f32(old_dt)) * f32(dt)))
                    )
                    for v, p in zip(raw, older_raw)
                )
                mask = bitmap(point, bounds)
                if point[1] > bounds[3]:
                    mask &= ~8
                if not mask and point[1] <= bounds[3]:
                    margin = get(cfg, 0x16 if report[0xBB] else 0x12, "h")
                    near = bitmap(point, bounds, margin)
                    if not near:
                        return node
                    threshold = get(cfg, 0x18 if report[0xBB] else 0x14, "H")
                    for axis, pair in ((0, 5), (1, 10)):
                        side = near & pair
                        delta = i32(raw[axis] - older_raw[axis])
                        outward = (
                            i32(-delta)
                            if side == (1 << axis)
                            else delta
                            if side == (4 << axis)
                            else 0
                        )
                        if side and quotient(outward, old_dt) >= threshold:
                            mask |= side
                    if not mask:
                        return node
        allocated = self.allocate()
        if allocated is not None:
            allocated.data[:] = report
            put(allocated.data, 0x98, 1)
            allocated.next = node.next
            report[:] = d[0x30:0xF8]
            set_xy(report, intersection(xy(d, 0x30), xy(d, 0xF8), bounds, mask))
            node.link(allocated)
            node = allocated
        d[0x109:0x10B] = bytes(2)
        return node

    def update(self, head, acquisition, bounds):
        d, cfg = self.data, self.config
        result = head
        if not d[0x22] and head is not None and cfg[0x1C]:
            node = head
            while node is not None and not d[0x22]:
                following = node.next
                result = self.backward(node, acquisition, bounds)
                node = following
        node = result
        seen = set()
        while node is not None:
            if node.token in seen:
                raise ValueError("Cyclic border report chain")
            seen.add(node.token)
            mask = self.crop(node, bounds)
            if cfg[0x1C]:
                node = self.forward(node, mask, bounds)
            category = get(node.data, 0xA8)
            if not category:
                d[0x109:0x10B] = bytes(2)
            else:
                valid = d[0x109] and category not in (1, 4)
                if valid:
                    d[0xF8:0x100] = d[0x30:0x38]
                    d[0x100:0x108] = d[0x5C:0x64]
                    d[0x108] = d[0x38]
                d[0x10A] = int(bool(valid))
                d[0x30:0xF8] = node.data
                d[0x109] = 1
            node = node.next
        return result
