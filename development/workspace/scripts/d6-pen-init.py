#!/usr/bin/env python3
"""Reproduce the stock Duo 2 touch HAL's safe pen/BLE-ready reports."""

import fcntl
import os


IOC_NRBITS = 8
IOC_TYPEBITS = 8
IOC_SIZEBITS = 14
IOC_NRSHIFT = 0
IOC_TYPESHIFT = IOC_NRSHIFT + IOC_NRBITS
IOC_SIZESHIFT = IOC_TYPESHIFT + IOC_TYPEBITS
IOC_DIRSHIFT = IOC_SIZESHIFT + IOC_SIZEBITS
IOC_WRITE = 1
IOC_READ = 2


def hidraw_ioctl(number, size):
    return (
        ((IOC_READ | IOC_WRITE) << IOC_DIRSHIFT)
        | (ord("H") << IOC_TYPESHIFT)
        | (number << IOC_NRSHIFT)
        | (size << IOC_SIZESHIFT)
    )


def main():
    fd = os.open("/dev/hidraw0", os.O_RDWR)
    try:
        feature = bytearray((0x70, 0x00))
        result = fcntl.ioctl(fd, hidraw_ioctl(0x07, len(feature)), feature, True)
        print(f"feature 0x70 before: value={feature[1]} length={result}")

        feature[:] = (0x70, 0x01)
        result = fcntl.ioctl(fd, hidraw_ioctl(0x06, len(feature)), feature, True)
        print(f"feature 0x70 enabled: length={result}")

        # Android sends this when HID becomes ready with both the pen and host
        # Bluetooth state false. It does not pair anything or change an address.
        result = os.write(fd, bytes((0x38, 0x00)))
        print(f"output 0x38 BLE-disconnected state: length={result}")
    finally:
        os.close(fd)


if __name__ == "__main__":
    main()
