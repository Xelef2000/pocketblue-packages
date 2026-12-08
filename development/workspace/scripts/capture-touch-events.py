#!/usr/bin/env python3
"""Summarize multitouch contact lifetimes from the active IPTSD devices."""

import glob
import math
import os
import selectors
import struct
import time


EVENT = struct.Struct("@llHHi")
EV_ABS = 0x03
ABS_MT_SLOT = 0x2F
ABS_MT_POSITION_X = 0x35
ABS_MT_POSITION_Y = 0x36
ABS_MT_TRACKING_ID = 0x39


def iptsd_devices():
    devices = []
    for path in glob.glob("/sys/class/input/event*"):
        try:
            with open(f"{path}/device/name", encoding="utf-8") as file:
                name = file.read().strip()
        except OSError:
            continue
        if "IPTSD Virtual Microsoft D6" in name:
            devices.append((f"/dev/input/{os.path.basename(path)}", name))
    return devices


selector = selectors.DefaultSelector()
states = {}

for device, name in iptsd_devices():
    stream = open(device, "rb", buffering=0)
    selector.register(stream, selectors.EVENT_READ, (device, name))
    states[device] = {"slot": 0, "contacts": {}}
    print(f"monitoring {device}: {name}", flush=True)

if not states:
    raise SystemExit("no Duo 2 IPTSD input devices found")

print("capture armed; press Ctrl-C to stop", flush=True)

try:
    while True:
        for key, _ in selector.select():
            device, name = key.data
            data = key.fileobj.read(EVENT.size)
            if len(data) != EVENT.size:
                continue
            sec, usec, event_type, code, value = EVENT.unpack(data)
            if event_type != EV_ABS:
                continue

            state = states[device]
            if code == ABS_MT_SLOT:
                state["slot"] = value
                continue

            slot = state["slot"]
            contacts = state["contacts"]
            contact = contacts.get(slot)

            if code == ABS_MT_TRACKING_ID and value >= 0:
                # IPTSD emits the active tracking ID in every report.  A
                # repeated ID keeps the existing contact alive; only a new ID
                # starts a new contact lifetime.
                if contact is None or contact["id"] != value:
                    contacts[slot] = {
                        "id": value,
                        "started": time.monotonic(),
                        "samples": 0,
                        "start": None,
                        "last": None,
                        "max_move": 0.0,
                        "point_count": 0,
                        "sum_x": 0,
                        "sum_y": 0,
                        "seen_x": False,
                    }
            elif code == ABS_MT_TRACKING_ID and value < 0:
                if contact is None:
                    continue
                duration = 1000 * (time.monotonic() - contact["started"])
                start = contact["start"] or (0, 0)
                last = contact["last"] or start
                if contact["point_count"]:
                    average = (
                        round(contact["sum_x"] / contact["point_count"]),
                        round(contact["sum_y"] / contact["point_count"]),
                    )
                else:
                    average = (0, 0)
                panel = "right" if " right " in f" {name} " else "left"
                print(
                    f"{panel} id={contact['id']} "
                    f"duration={duration:.0f}ms samples={contact['samples']} "
                    f"start={start} end={last} avg={average} "
                    f"max-move={contact['max_move']:.0f}",
                    flush=True,
                )
                del contacts[slot]
            elif contact is not None and code in (ABS_MT_POSITION_X, ABS_MT_POSITION_Y):
                last = list(contact["last"] or (0, 0))
                last[0 if code == ABS_MT_POSITION_X else 1] = value
                point = tuple(last)
                if code == ABS_MT_POSITION_X:
                    contact["seen_x"] = True
                contact["last"] = point
                contact["samples"] += 1
                if code == ABS_MT_POSITION_Y and contact["seen_x"]:
                    if contact["start"] is None:
                        contact["start"] = point
                    contact["point_count"] += 1
                    contact["sum_x"] += point[0]
                    contact["sum_y"] += point[1]
                if contact["start"] is not None:
                    dx = point[0] - contact["start"][0]
                    dy = point[1] - contact["start"][1]
                    contact["max_move"] = max(contact["max_move"], math.hypot(dx, dy))
except KeyboardInterrupt:
    pass
