#!/usr/bin/env python3
"""Send the Microsoft D6 stock-service command that enters MT mode."""

import argparse
import os


REPORT_ID = 0x05
MODE_MULTITOUCH = 0x01
REPORT_LENGTH = 188


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("device", help="D6 /dev/hidrawN device")
    args = parser.parse_args()

    report = bytes([REPORT_ID, MODE_MULTITOUCH]) + bytes(REPORT_LENGTH - 2)
    fd = os.open(args.device, os.O_WRONLY)
    try:
        written = os.write(fd, report)
    finally:
        os.close(fd)

    if written != len(report):
        raise OSError(f"short HID output write: {written}/{len(report)}")
    print(f"sent MT output report id=0x{REPORT_ID:02x} bytes={written}")


if __name__ == "__main__":
    main()
