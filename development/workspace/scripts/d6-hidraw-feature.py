#!/usr/bin/env python3
"""Read or deliberately set one-byte Microsoft D6 HID feature reports."""

import argparse
import fcntl
import os
import struct
import sys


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


def feature_ioctl(number, size):
    return ioc(IOC_READ | IOC_WRITE, "H", number, size)


def parse_byte(value):
    parsed = int(value, 0)
    if not 0 <= parsed <= 0xFF:
        raise argparse.ArgumentTypeError("value must fit in one byte")
    return parsed


def main():
    parser = argparse.ArgumentParser(
        description="Read D6 feature 0x05/0x41; writes require explicit --set"
    )
    parser.add_argument("device", help="D6 /dev/hidrawN device")
    parser.add_argument(
        "--report",
        type=parse_byte,
        action="append",
        default=None,
        help="feature report ID (repeatable; default: 0x05 and 0x41)",
    )
    parser.add_argument(
        "--set",
        dest="set_value",
        type=parse_byte,
        help="write this value; omitted means strictly read-only",
    )
    parser.add_argument(
        "--length",
        type=int,
        default=2,
        help="complete numbered HID report length (default: 2)",
    )
    args = parser.parse_args()

    if args.length < 2:
        parser.error("--length must include a report ID and at least one data byte")

    reports = args.report or [0x05, 0x41]
    flags = os.O_RDWR if args.set_value is not None else os.O_RDONLY
    with open(args.device, "rb+" if flags == os.O_RDWR else "rb", buffering=0) as dev:
        for report_id in reports:
            if args.set_value is not None:
                outgoing = bytearray(args.length)
                outgoing[0:2] = bytes([report_id, args.set_value])
                result = fcntl.ioctl(
                    dev, feature_ioctl(0x06, len(outgoing)), outgoing, True
                )
                print(
                    f"SET report=0x{report_id:02x} value=0x{args.set_value:02x} "
                    f"result={result}"
                )

            incoming = bytearray(args.length)
            incoming[0] = report_id
            result = fcntl.ioctl(
                dev, feature_ioctl(0x07, len(incoming)), incoming, True
            )
            print(
                f"GET report=0x{report_id:02x} result={result} "
                f"data={bytes(incoming).hex(' ')}"
            )

    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except OSError as error:
        print(f"error: {error}", file=sys.stderr)
        sys.exit(1)
