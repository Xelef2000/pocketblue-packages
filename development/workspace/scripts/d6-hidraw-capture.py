#!/usr/bin/env python3
"""Capture complete D6 right/left heat-map HID reports from hidraw."""

import argparse
from collections import Counter
import os
from pathlib import Path
import select
import time


HEAT_REPORTS = {0x0A: "right", 0x3C: "left"}
HEAT_OUTER_LENGTH = 776


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("device", help="D6 /dev/hidrawN device")
    parser.add_argument("output", type=Path, help="new output directory")
    parser.add_argument("--seconds", type=float, default=30.0)
    parser.add_argument("--max-per-panel", type=int, default=20)
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    args.output.mkdir(parents=True, exist_ok=False)
    counts = {report_id: 0 for report_id in HEAT_REPORTS}
    ignored_lengths = Counter()
    deadline = time.monotonic() + args.seconds

    fd = os.open(args.device, os.O_RDONLY | os.O_NONBLOCK)
    try:
        while time.monotonic() < deadline:
            readable, _, _ = select.select([fd], [], [], deadline - time.monotonic())
            if not readable:
                break
            report = os.read(fd, 8192)
            if not report or report[0] not in HEAT_REPORTS:
                continue

            report_id = report[0]
            outer_length = (
                int.from_bytes(report[3:5], "little") if len(report) >= 5 else -1
            )
            if outer_length != HEAT_OUTER_LENGTH:
                ignored_lengths[(report_id, outer_length)] += 1
                continue
            if counts[report_id] >= args.max_per_panel:
                continue
            counts[report_id] += 1
            panel = HEAT_REPORTS[report_id]
            path = args.output / f"{panel}-{counts[report_id]:03d}.bin"
            path.write_bytes(report)
            if not args.quiet:
                print(
                    f"{panel} frame={counts[report_id]} bytes={len(report)} "
                    f"prefix={report[:17].hex(' ')}",
                    flush=True,
                )

            if all(count >= args.max_per_panel for count in counts.values()):
                break
    finally:
        os.close(fd)

    print(
        "captured "
        + " ".join(
            f"{HEAT_REPORTS[report_id]}={counts[report_id]}"
            for report_id in sorted(counts)
        )
    )
    if ignored_lengths:
        print(
            "ignored non-heat subtypes "
            + " ".join(
                f"0x{report_id:02x}/len={length}:{count}"
                for (report_id, length), count in sorted(ignored_lengths.items())
            )
        )
    return 0 if all(counts.values()) else 2


if __name__ == "__main__":
    raise SystemExit(main())
