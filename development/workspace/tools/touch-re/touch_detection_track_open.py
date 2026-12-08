"""Detection-track admission, free-slot choice and initial field values."""
import struct


def free_slot(statuses):
    return next((i for i, status in enumerate(statuses) if status == 0), None)


def eligible(strength, threshold, kind):
    return strength > threshold and kind != 5


def initialize(track, blob, detection_count, frame_flags):
    t = bytearray(track)
    def put(off, fmt, value):
        struct.pack_into('<'+fmt, t, off, value)
    def copy(dst, src, size):
        t[dst:dst+size] = blob[src:src+size]
    for off in (0x252, 0x34, 0x40):
        put(off, 'H', 0)
    for off in (0x250, 0x2c):
        put(off, 'H', 1)
    for off in (0x1c, 0x20, 0x48, 0x5c):
        put(off, 'I', 0)
    for off in (0x259, 0x46, 0x4c, 0x58):
        t[off] = 0
    t[0x47] = 1
    t[0x25a] = frame_flags
    for off in (0, 0x240, 0x248, 0x60):
        copy(off, 0x24, 8)
    copy(0x24, 0x30, 8)
    for off, src in ((0x254, 0x38), (0x30, 0x3c), (0x2e, 0x38), (0x32, 0x3e), (0x7c, 0x38)):
        copy(off, src, 2)
    t[0x37] = blob[0x41]
    t[0x43] = blob[0x48]
    t[0x44] = int(struct.unpack_from('<H', blob, 0x38)[0] == 1)
    t[0x42] = int(detection_count < 2)
    t[0x256] = blob[0x49]
    t[0x257] = blob[0x4a]
    t[0x258] = int(blob[0x49] != 1)
    for off in (0x50, 0x54):
        put(off, 'f', float(blob[0x4e]))
    for off in (8, 0x68):
        copy(off, 0xa0, 16)
    t[0x80:0x90] = bytes(16)
    put(0x78, 'I', 4)
    t[0x36] = blob[0x4c]
    copy(0x18, 0x2c, 4)
    return bytes(t)
