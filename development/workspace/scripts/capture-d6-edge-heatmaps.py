#!/usr/bin/env python3
"""Read-only bounded D6 heatmap capture; never change reporting mode.

Output: repeated little-endian <QH headers (epoch nanoseconds, report length),
followed by complete reports. Open output exclusively to preserve old captures.
"""
import argparse
import glob
import os
import select
import signal
import struct
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output')
    parser.add_argument('--seconds', type=float, default=600)
    parser.add_argument('--pen', action='store_true', help='Capture DFT reports instead of touch heatmaps')
    parser.add_argument('--max-mib', type=int, default=32)
    args = parser.parse_args()
    if not 1 <= args.max_mib <= 256:
        parser.error('--max-mib must be between 1 and 256')
    devices = []
    for path in glob.glob('/sys/class/hidraw/hidraw*/device/uevent'):
        with open(path, encoding='utf-8') as stream:
            if 'HID_ID=001C:0000045E:00000C1D' in stream.read():
                devices.append('/dev/' + path.split('/')[-3])
    if len(devices) != 1:
        raise SystemExit(f'Expected one D6 device, found {devices}')
    fd = os.open(devices[0], os.O_RDONLY | os.O_NONBLOCK)
    total = count = 0
    deadline = time.monotonic() + args.seconds
    stopping = False
    def stop(_signum, _frame):
        nonlocal stopping
        stopping = True
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    ids = (0x0b, 0x0d, 0x1a, 0x3d, 0x3f, 0x4c) if args.pen else (0x0a, 0x3c)
    try:
        with open(args.output, 'xb') as output:
            print(f'Capturing {devices[0]}, at most {args.seconds}s / {args.max_mib} MiB', flush=True)
            while not stopping and time.monotonic() < deadline and total < args.max_mib * 1024 * 1024:
                if not select.select([fd], [], [], min(1, max(0, deadline-time.monotonic())))[0]:
                    continue
                data = os.read(fd, 8192)
                if len(data) < 5 or data[0] not in ids:
                    continue
                if not args.pen and int.from_bytes(data[3:5], 'little') != 776:
                    continue
                record = struct.pack('<QH', time.time_ns(), len(data)) + data
                output.write(record)
                total += len(record)
                count += 1
    finally:
        os.close(fd)
    print(f'Captured {count} reports / {total} bytes', flush=True)


if __name__ == '__main__':
    main()
