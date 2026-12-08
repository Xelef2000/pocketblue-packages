#!/usr/bin/env python3
"""Convert Microsoft D6 heat frames into two Linux MT uinput devices."""

import argparse
from collections import deque
import fcntl
import os
import select
from statistics import median
import struct
import time


PANELS = {0x0A: "right", 0x3C: "left"}
OUTER_LENGTH = 776
HEAT_LENGTH = 646
MATRIX_LENGTH = 630
MATRIX_OFFSET = 26
AUX_OFFSET = 656

EV_SYN = 0x00
EV_KEY = 0x01
EV_ABS = 0x03
SYN_REPORT = 0
BTN_TOUCH = 0x14A
BTN_TOOL_FINGER = 0x145
ABS_X = 0x00
ABS_Y = 0x01
ABS_MT_SLOT = 0x2F
ABS_MT_TOUCH_MAJOR = 0x30
ABS_MT_POSITION_X = 0x35
ABS_MT_POSITION_Y = 0x36
ABS_MT_TRACKING_ID = 0x39
INPUT_PROP_DIRECT = 0x01
BUS_SPI = 0x1C

IOC_NRBITS = 8
IOC_TYPEBITS = 8
IOC_SIZEBITS = 14
IOC_NRSHIFT = 0
IOC_TYPESHIFT = IOC_NRSHIFT + IOC_NRBITS
IOC_SIZESHIFT = IOC_TYPESHIFT + IOC_TYPEBITS
IOC_DIRSHIFT = IOC_SIZESHIFT + IOC_SIZEBITS
IOC_WRITE = 1
IOC_READ = 2


def ioc(direction, kind, number, size):
    return (
        (direction << IOC_DIRSHIFT)
        | (ord(kind) << IOC_TYPESHIFT)
        | (number << IOC_NRSHIFT)
        | (size << IOC_SIZESHIFT)
    )


def io(kind, number):
    return ioc(0, kind, number, 0)


def iow(kind, number, size):
    return ioc(IOC_WRITE, kind, number, size)


UI_DEV_CREATE = io("U", 1)
UI_DEV_DESTROY = io("U", 2)
UI_DEV_SETUP = iow("U", 3, 92)
UI_ABS_SETUP = iow("U", 4, 28)
UI_SET_EVBIT = iow("U", 100, 4)
UI_SET_KEYBIT = iow("U", 101, 4)
UI_SET_ABSBIT = iow("U", 103, 4)
UI_SET_PROPBIT = iow("U", 110, 4)


def feature_ioctl(number, size):
    return ioc(IOC_READ | IOC_WRITE, "H", number, size)


def parse_frame(data):
    if len(data) < AUX_OFFSET + 25 or data[0] not in PANELS:
        return None
    if int.from_bytes(data[3:5], "little") != OUTER_LENGTH:
        return None
    if int.from_bytes(data[10:12], "little") != HEAT_LENGTH:
        return None
    if int.from_bytes(data[22:24], "little") != MATRIX_LENGTH:
        return None
    width = data[AUX_OFFSET + 23]
    height = data[AUX_OFFSET + 24]
    if width * height != MATRIX_LENGTH:
        return None
    return (
        PANELS[data[0]],
        width,
        height,
        data[MATRIX_OFFSET : MATRIX_OFFSET + MATRIX_LENGTH],
    )


def find_contacts(matrix, width, height, threshold, minimum_weight):
    baseline = int(median(matrix))
    strength = [max(0, baseline - value) for value in matrix]
    active = {index for index, value in enumerate(strength) if value >= threshold}
    found = []
    while active:
        seed = active.pop()
        queue = deque([seed])
        component = [seed]
        while queue:
            index = queue.popleft()
            x, y = divmod(index, height)
            for nx in range(max(0, x - 1), min(width, x + 2)):
                for ny in range(max(0, y - 1), min(height, y + 2)):
                    neighbor = nx * height + ny
                    if neighbor in active:
                        active.remove(neighbor)
                        queue.append(neighbor)
                        component.append(neighbor)
        # A low saddle often joins nearby fingertips into one connected blob.
        # Split such blobs around well-separated local maxima, then calculate
        # one weighted centroid per basin.
        component_peak = max(strength[index] for index in component)
        peak_floor = max(threshold + 8, round(component_peak * 0.55))
        candidates = []
        component_set = set(component)
        for index in component:
            if strength[index] < peak_floor:
                continue
            x, y = divmod(index, height)
            neighbors = (
                nx * height + ny
                for nx in range(max(0, x - 1), min(width, x + 2))
                for ny in range(max(0, y - 1), min(height, y + 2))
                if nx != x or ny != y
            )
            if all(
                neighbor not in component_set
                or strength[index] >= strength[neighbor]
                for neighbor in neighbors
            ):
                candidates.append(index)

        peaks = []
        for index in sorted(candidates, key=strength.__getitem__, reverse=True):
            x, y = divmod(index, height)
            if all(
                (x - px) ** 2 + (y - py) ** 2 >= 9
                for px, py in (divmod(peak, height) for peak in peaks)
            ):
                peaks.append(index)
        if not peaks:
            peaks = [max(component, key=strength.__getitem__)]

        basins = {peak: [] for peak in peaks[:10]}
        for index in component:
            x, y = divmod(index, height)
            closest = min(
                basins,
                key=lambda peak: (x - peak // height) ** 2
                + (y - peak % height) ** 2,
            )
            basins[closest].append(index)

        for peak_index, basin in basins.items():
            weight = sum(strength[index] for index in basin)
            if weight < minimum_weight:
                continue
            x = sum((index // height) * strength[index] for index in basin) / weight
            y = sum((index % height) * strength[index] for index in basin) / weight
            found.append(
                (x / (width - 1), y / (height - 1), strength[peak_index])
            )
    found.sort(key=lambda contact: contact[2], reverse=True)
    return found[:10]


class UInputPanel:
    def __init__(self, panel, width, height):
        self.panel = panel
        self.width = width
        self.height = height
        self.fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
        self.slots = {}
        self.misses = {}
        self.next_tracking_id = 1

        for event_type in (EV_KEY, EV_ABS):
            fcntl.ioctl(self.fd, UI_SET_EVBIT, event_type)
        for key in (BTN_TOUCH, BTN_TOOL_FINGER):
            fcntl.ioctl(self.fd, UI_SET_KEYBIT, key)
        fcntl.ioctl(self.fd, UI_SET_PROPBIT, INPUT_PROP_DIRECT)
        # The 5.8-inch 1344x1892 panel is approximately 16 pixels/mm. Keep
        # non-positional axes at zero resolution so udev does not interpret
        # slot IDs or pressure-derived touch size as physical distances.
        for code, maximum, resolution in (
            (ABS_X, width - 1, 16),
            (ABS_Y, height - 1, 16),
            (ABS_MT_SLOT, 9, 0),
            (ABS_MT_TOUCH_MAJOR, 255, 0),
            (ABS_MT_POSITION_X, width - 1, 16),
            (ABS_MT_POSITION_Y, height - 1, 16),
            (ABS_MT_TRACKING_ID, 65535, 0),
        ):
            setup = struct.pack(
                "<H2xiiiiii", code, 0, 0, maximum, 0, 0, resolution
            )
            fcntl.ioctl(self.fd, UI_ABS_SETUP, setup)

        name = f"Microsoft D6 {panel} touchscreen".encode()[:79]
        # Give the panels distinct product IDs. Mutter keys touchscreen
        # configuration by hardware identity; two otherwise identical uinput
        # devices can collapse into a single logical touchscreen.
        product = 0x0C1E if panel == "left" else 0x0C1F
        setup = struct.pack(
            "<HHHH80sI", BUS_SPI, 0x045E, product, 1, name.ljust(80, b"\0"), 0
        )
        fcntl.ioctl(self.fd, UI_DEV_SETUP, setup)
        fcntl.ioctl(self.fd, UI_DEV_CREATE)

    def emit(self, event_type, code, value):
        os.write(self.fd, struct.pack("llHHi", 0, 0, event_type, code, value))

    def update(self, contacts):
        candidates = list(enumerate(contacts))
        assignments = {}
        # Preserve slots by nearest normalized centroid between adjacent frames.
        pairs = []
        for slot, old in self.slots.items():
            for index, new in candidates:
                distance = (old[0] - new[0]) ** 2 + (old[1] - new[1]) ** 2
                pairs.append((distance, slot, index))
        used_slots = set()
        used_contacts = set()
        for distance, slot, index in sorted(pairs):
            if distance > 0.08 or slot in used_slots or index in used_contacts:
                continue
            assignments[slot] = contacts[index]
            used_slots.add(slot)
            used_contacts.add(index)

        # A slot released in this frame may immediately be reused for a new
        # contact; only slots already assigned are unavailable.
        free_slots = [slot for slot in range(10) if slot not in assignments]
        for index, contact in candidates:
            if index in used_contacts or not free_slots:
                continue
            slot = free_slots.pop(0)
            assignments[slot] = contact

        # Do not tear down a contact because one noisy heat frame missed it.
        # Fragmented contacts prevent click synthesis and multi-finger gesture
        # recognition in applications and the compositor.
        next_misses = {}
        for slot, old in self.slots.items():
            if slot in assignments:
                next_misses[slot] = 0
                continue
            missed = self.misses.get(slot, 0) + 1
            if missed <= 2:
                assignments[slot] = old
                next_misses[slot] = missed

        # Suppress small centroid jitter while retaining deliberate motion.
        for slot, contact in list(assignments.items()):
            if slot not in self.slots or next_misses.get(slot, 0):
                continue
            old = self.slots[slot]
            distance = (old[0] - contact[0]) ** 2 + (old[1] - contact[1]) ** 2
            if distance < 0.0001:
                assignments[slot] = (old[0], old[1], contact[2])
            else:
                assignments[slot] = (
                    old[0] * 0.35 + contact[0] * 0.65,
                    old[1] * 0.35 + contact[1] * 0.65,
                    contact[2],
                )

        for slot in sorted(set(self.slots) - set(assignments)):
            self.emit(EV_ABS, ABS_MT_SLOT, slot)
            self.emit(EV_ABS, ABS_MT_TRACKING_ID, -1)

        for slot, contact in sorted(assignments.items()):
            is_new = slot not in self.slots
            self.emit(EV_ABS, ABS_MT_SLOT, slot)
            if is_new:
                self.emit(EV_ABS, ABS_MT_TRACKING_ID, self.next_tracking_id)
                self.next_tracking_id += 1
            x = round(contact[0] * (self.width - 1))
            y = round(contact[1] * (self.height - 1))
            self.emit(EV_ABS, ABS_MT_POSITION_X, x)
            self.emit(EV_ABS, ABS_MT_POSITION_Y, y)
            self.emit(EV_ABS, ABS_MT_TOUCH_MAJOR, min(255, contact[2]))

        if assignments:
            primary = next(iter(assignments.values()))
            self.emit(EV_ABS, ABS_X, round(primary[0] * (self.width - 1)))
            self.emit(EV_ABS, ABS_Y, round(primary[1] * (self.height - 1)))
        touching = int(bool(assignments))
        self.emit(EV_KEY, BTN_TOUCH, touching)
        self.emit(EV_KEY, BTN_TOOL_FINGER, touching)
        self.emit(EV_SYN, SYN_REPORT, 0)
        self.slots = assignments
        self.misses = next_misses

    def close(self):
        try:
            self.update([])
            fcntl.ioctl(self.fd, UI_DEV_DESTROY)
        finally:
            os.close(self.fd)


def activate_scanning(fd):
    # Firmware only starts a new heat stream on a mode transition. Re-arm both
    # panels first so restarting this process works without rebooting D6.
    for value, length in ((2, 2), (1, 186)):
        for report_id in (0x05, 0x41):
            report = bytearray(length)
            report[0:2] = bytes([report_id, value])
            result = fcntl.ioctl(fd, feature_ioctl(0x06, len(report)), report, True)
            if result != len(report):
                raise OSError(
                    f"short feature write for 0x{report_id:02x}: {result}"
                )
            time.sleep(2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("device", nargs="?", default="/dev/hidraw0")
    parser.add_argument("--seconds", type=float, default=0, help="0 runs forever")
    parser.add_argument("--threshold", type=int, default=12)
    parser.add_argument("--minimum-weight", type=int, default=60)
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()

    panels = {
        name: UInputPanel(name, 1344, 1892) for name in ("left", "right")
    }
    fd = os.open(args.device, os.O_RDWR | os.O_NONBLOCK)
    try:
        activate_scanning(fd)
        print("D6 scanning active; uinput devices ready", flush=True)
        deadline = time.monotonic() + args.seconds if args.seconds else None
        while deadline is None or time.monotonic() < deadline:
            timeout = None if deadline is None else max(0, deadline - time.monotonic())
            readable, _, _ = select.select([fd], [], [], timeout)
            if not readable:
                break
            parsed = parse_frame(os.read(fd, 8192))
            if parsed is None:
                continue
            panel, width, height, matrix = parsed
            detected = find_contacts(
                matrix, width, height, args.threshold, args.minimum_weight
            )
            panels[panel].update(detected)
            if args.verbose:
                coords = " ".join(
                    f"({x:.3f},{y:.3f},p={peak})" for x, y, peak in detected
                )
                print(f"{panel}: {len(detected)} {coords}", flush=True)
    finally:
        os.close(fd)
        for panel in panels.values():
            panel.close()


if __name__ == "__main__":
    main()
