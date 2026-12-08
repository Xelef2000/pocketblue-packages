#!/usr/bin/env python3
"""Read-only pen evdev capture, including pressure and contact transitions."""
import argparse
import glob
import json
import os
import select
import signal
import struct
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output')
    parser.add_argument('--seconds', type=float, default=180)
    args = parser.parse_args()
    devices = []
    for path in glob.glob('/sys/class/input/event*/device/name'):
        with open(path, encoding='utf-8') as stream:
            if 'Surface Duo 2 Pen' in stream.read():
                devices.append('/dev/input/' + path.split('/')[-3])
    if len(devices) != 1:
        raise SystemExit(f'Expected one pen: {devices}')
    stop = False
    def stopping(_sig, _frame):
        nonlocal stop
        stop = True
    signal.signal(signal.SIGTERM, stopping)
    signal.signal(signal.SIGINT, stopping)
    event = struct.Struct('@llHHi')
    deadline = time.monotonic() + args.seconds
    fd = os.open(devices[0], os.O_RDONLY | os.O_NONBLOCK)
    try:
        with open(args.output, 'x', encoding='utf-8') as output:
            print(f'Reading {devices[0]} without grabbing input', flush=True)
            while not stop and time.monotonic() < deadline:
                if not select.select([fd], [], [], 0.5)[0]:
                    continue
                data = os.read(fd, event.size * 64)
                for offset in range(0, len(data), event.size):
                    values = event.unpack_from(data, offset)
                    output.write(json.dumps([time.time_ns(), *values]) + '\n')
    finally:
        os.close(fd)


if __name__ == '__main__':
    main()
