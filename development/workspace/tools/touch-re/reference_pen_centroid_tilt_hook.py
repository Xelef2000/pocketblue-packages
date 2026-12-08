"""Centroid tilt/azimuth flow; asin follows the replay host-libm convention."""

import math
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_pressure import f32
from pen_trig import bearing
from reference_pen_ring_centroid_hook import run_ring_centroid


def run_centroid_tilt(r, obj, out, peaks, x, y):
    get = lambda p, fmt: r.read(p, fmt)[0]
    if any(abs(v) >= 3 for v in r.read(obj + 0x26C, "<2b")):
        r.write(obj + 0x9E0, "<2d", -1.0, -1.0)
        return
    cfg = get(obj + 0x110, "<Q")
    ring_margin, tip_margin = r.read(cfg + 0x4CC, "<2f")
    for axis in range(2):
        run_ring_centroid(r, obj, axis, get(peaks + axis, "<B"))
    ring = r.read(obj + 0x9E0, "<2d")
    if -1.0 in ring:
        return
    bounds = r.read(obj + 0xD4, "<4B")
    if any(
        value <= f32(bounds[axis * 2] + ring_margin)
        or not value < f32(bounds[axis * 2 + 1] - ring_margin)
        for axis, value in enumerate(ring)
    ):
        if any(
            not f32(bounds[axis * 2] + tip_margin) < value
            or f32(bounds[axis * 2 + 1] - tip_margin) <= value
            for axis, value in enumerate((x, y))
        ):
            return
    scale = r.read(get(obj + 0x108, "<Q") + 0x58, "<2f")
    dx, dy = (ring[0] - x) * scale[0], (ring[1] - y) * scale[1]
    distance = math.sqrt(dx * dx + dy * dy)
    epsilon = get(0x7E648, "<d")
    if math.isnan(distance) or distance < epsilon:
        distance = epsilon
    argument = distance * get(obj + 0x18, "<f")
    if argument <= 1:
        # Match the harness's math.asin domain, rather than hiding malformed input.
        angle = math.asin(argument) * get(0x12A668, "<d")
        tilt = int(min(80.0, angle) * 100.0) if angle >= 0 else 0
    else:
        tilt = 8000
    r.write(out + 0x60, "<H", tilt & 65535)
    if get(obj + 0xB6E, "<B"):
        dx = -dx
    if not get(obj + 0xB6F, "<B"):
        dy = -dy
    azimuth = int(f32(bearing(f32(dx), f32(dy)) * 100.0))
    r.write(out + 0x62, "<H", azimuth & 65535)


def install_reference_pen_centroid_tilt(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        import struct

        xy = [
            struct.unpack("<d", struct.pack("<Q", uc.reg_read(reg)))[0]
            for reg in (arm.UC_ARM64_REG_D0, arm.UC_ARM64_REG_D1)
        ]
        run_centroid_tilt(
            r,
            *(uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(3)),
            *xy,
        )
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x680458, end=0x680458)
    return stats
