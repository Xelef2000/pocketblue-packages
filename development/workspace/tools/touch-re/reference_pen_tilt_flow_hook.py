"""Whole tilt flow; initialized private models and replay host libm are inputs."""

import math
import struct
from unicorn import UC_HOOK_CODE, arm64_const as arm
from extract_pen_decision_program import ALL_SUPPORTED, extract_program
from reference_pen_model_presence_hook import find_node
from reference_pen_ring_distance_hook import run_ring_distance
from reference_pen_centroid_tilt_hook import run_centroid_tilt


def run_tilt_flow(r, programs, scratch, obj, source, aux, out, peaks, x, y):
    get = lambda p, fmt: r.read(p, fmt)[0]
    states = r.read(obj + 0xE8, "<2I")
    valid_ring = get(obj + 0xD2F, "<B") and not get(obj + 0xD30, "<B")
    if (
        any(v in (1, 4) for v in states)
        and get(source + 0x2B0, "<B") in (1, 2)
        and valid_ring
    ):
        run_centroid_tilt(r, obj, out, peaks, x, y)
        return
    if states != (2, 2) or not valid_ring:
        r.write(obj + 0x9E0, "<2d", -1.0, -1.0)
        return
    outer = find_node(r, get(get(obj + 0x28, "<Q") + 8, "<Q"), 1, "<i")
    found = outer and find_node(
        r, get(outer + 0x30, "<Q"), get(source + 0x2C8, "<B"), "<B"
    )
    if not get(get(obj + 0x110, "<Q") + 0x4E1, "<B") or not found:
        run_centroid_tilt(r, obj, out, peaks, x, y)
        return
    r.write(scratch, "<2d", 0.0, 0.0)
    if not run_ring_distance(r, programs, obj, source, aux, scratch, scratch + 8):
        return
    dx, dy = r.read(scratch, "<2d")
    sx, sy = r.read(get(obj + 0x108, "<Q") + 0x58, "<2f")
    a, b = dx * sx, dy * sy
    distance = math.sqrt(a * a + b * b)
    epsilon = get(0x7E648, "<d")
    if math.isnan(distance) or distance < epsilon:
        distance = epsilon
    argument = distance * get(obj + 0x18, "<f")
    degrees = get(0x12A668, "<d")
    if argument <= 1:
        angle = math.asin(argument) * degrees
        tilt = min(80.0, angle) if angle >= 0 else 0.0
    else:
        tilt = 80.0
    r.write(out + 0x60, "<H", int(tilt * 100.0 + 0.5) & 65535)
    if dx < 0:
        dx = min(dx, get(0x12A670, "<d"))
    elif dx >= 0 and dx < epsilon:
        dx = epsilon
    if get(obj + 0xB6E, "<B"):
        dx = -dx
    if not get(obj + 0xB6F, "<B"):
        dy = -dy
    angle = math.atan2(dy * sy, dx * sx) * degrees
    if not angle >= 0:
        angle += 360.0
    r.write(out + 0x62, "<H", int(angle * 100.0 + 0.5) & 65535)


def install_reference_pen_tilt_flow(r):
    programs = {a: extract_program(r, a)[0] for a in ALL_SUPPORTED}
    scratch = r.alloc(16)
    stats = dict(calls=0, model_data="private vendor-derived compiled predictor data")

    def replace(uc, address, size, unused):
        xy = [
            struct.unpack("<d", struct.pack("<Q", uc.reg_read(reg)))[0]
            for reg in (arm.UC_ARM64_REG_D0, arm.UC_ARM64_REG_D1)
        ]
        run_tilt_flow(
            r,
            programs,
            scratch,
            *(uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(5)),
            *xy,
        )
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x6702A4, end=0x6702A4)
    return stats
