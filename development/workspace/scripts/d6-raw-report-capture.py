#!/usr/bin/env python3
"""Capture complete Microsoft D6 hidraw reports without changing device mode."""

import argparse
import os
import select
import time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("device", nargs="?", default="/dev/hidraw0")
    parser.add_argument("--seconds", type=float, default=20)
    parser.add_argument(
        "--full",
        action="store_true",
        help="print each complete report rather than only its first 64 bytes",
    )
    args = parser.parse_args()

    fd = os.open(args.device, os.O_RDONLY | os.O_NONBLOCK)
    started = time.monotonic()
    deadline = started + args.seconds
    sequence = 0
    try:
        while time.monotonic() < deadline:
            readable, _, _ = select.select([fd], [], [], deadline - time.monotonic())
            if not readable:
                break
            data = os.read(fd, 8192)
            if not data:
                continue
            sequence += 1
            shown = data if args.full else data[:64]
            suffix = "" if len(shown) == len(data) else "..."
            print(
                f"{time.monotonic() - started:9.6f} seq={sequence:06d} "
                f"id=0x{data[0]:02x} len={len(data):4d} "
                f"data={shown.hex()}{suffix}",
                flush=True,
            )
    finally:
        os.close(fd)


if __name__ == "__main__":
    main()
