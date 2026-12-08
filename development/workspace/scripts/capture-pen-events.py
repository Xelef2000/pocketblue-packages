#!/usr/bin/env python3
"""Capture Surface Duo 2 pen contact coordinates from its evdev device."""

import fcntl
import glob
import os
import struct
import time


EVENT = struct.Struct("@llHHi")
ABSINFO = struct.Struct("iiiiii")
EV_KEY = 0x01
EV_ABS = 0x03
EV_SYN = 0x00
ABS_X = 0x00
ABS_Y = 0x01
BTN_TOUCH = 0x14A
BTN_TOOL_PEN = 0x140
EVIOCGABS = 0x80184540


def find_pen():
    for path in glob.glob("/sys/class/input/event*"):
        try:
            with open(f"{path}/device/name", encoding="utf-8") as file:
                name = file.read().strip()
        except OSError:
            continue
        if "Surface Duo 2 Pen" in name:
            return f"/dev/input/{os.path.basename(path)}", name
    raise SystemExit("Surface Duo 2 pen input device not found")


device, name = find_pen()
with open(device, "rb", buffering=0) as stream:
    ranges = {}
    for axis, label in ((ABS_X, "X"), (ABS_Y, "Y")):
        data = bytearray(ABSINFO.size)
        fcntl.ioctl(stream, EVIOCGABS + axis, data)
        value, minimum, maximum, fuzz, flat, resolution = ABSINFO.unpack(data)
        ranges[axis] = (minimum, maximum)
        print(f"{label}: min={minimum} max={maximum} resolution={resolution}")

    print(f"monitoring {device}: {name}")
    print("capture armed; touch each requested target once", flush=True)

    x = y = 0
    contact = None
    in_proximity = False
    last_hover_print = 0.0
    count = 0
    while True:
        data = stream.read(EVENT.size)
        if len(data) != EVENT.size:
            continue
        _sec, _usec, event_type, code, value = EVENT.unpack(data)

        if event_type == EV_ABS and code == ABS_X:
            x = value
        elif event_type == EV_ABS and code == ABS_Y:
            y = value
        elif event_type == EV_KEY and code == BTN_TOOL_PEN:
            in_proximity = bool(value)
        elif event_type == EV_KEY and code == BTN_TOUCH and value and contact is None:
            contact = {
                "started": time.monotonic(),
                "points": [],
            }
        elif event_type == EV_KEY and code == BTN_TOUCH and not value and contact is not None:
            points = contact["points"]
            if points:
                count += 1
                avg_x = round(sum(point[0] for point in points) / len(points))
                avg_y = round(sum(point[1] for point in points) / len(points))
                min_x, max_x = ranges[ABS_X]
                min_y, max_y = ranges[ABS_Y]
                norm_x = (avg_x - min_x) / (max_x - min_x)
                norm_y = (avg_y - min_y) / (max_y - min_y)
                duration = 1000 * (time.monotonic() - contact["started"])
                print(
                    f"tap={count:02d} raw=({avg_x},{avg_y}) "
                    f"normalized=({norm_x:.6f},{norm_y:.6f}) "
                    f"duration={duration:.0f}ms samples={len(points)}",
                    flush=True,
                )
            contact = None

        if event_type == EV_SYN and in_proximity and contact is None:
            now = time.monotonic()
            if now - last_hover_print >= 1.0:
                print(f"hover raw=({x},{y})", flush=True)
                last_hover_print = now

        if contact is not None and event_type == EV_ABS and code in (ABS_X, ABS_Y):
            contact["points"].append((x, y))
