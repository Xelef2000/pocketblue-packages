#!/usr/bin/env python3
"""Count Microsoft D6 hidraw input reports by ID and observed length."""

import argparse
from collections import Counter
import os
import select
import time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("device", nargs="?", default="/dev/hidraw0")
    parser.add_argument("--seconds", type=float, default=30)
    args = parser.parse_args()

    counts = Counter()
    fd = os.open(args.device, os.O_RDONLY | os.O_NONBLOCK)
    deadline = time.monotonic() + args.seconds
    try:
        while time.monotonic() < deadline:
            readable, _, _ = select.select(
                [fd], [], [], max(0, deadline - time.monotonic())
            )
            if not readable:
                break
            report = os.read(fd, 8192)
            if report:
                counts[(report[0], len(report))] += 1
    finally:
        os.close(fd)

    for (report_id, length), count in sorted(counts.items()):
        print(f"0x{report_id:02x} length={length} count={count}")


if __name__ == "__main__":
    main()
