"""Detection-track statistics and ten-entry history update, independent of ARM64."""
import struct
from touch_geometry import f32


def update_track(track, blob, detection_count, weight, frame_flags):
    t = bytearray(track)
    def read(data, off, fmt):
        return struct.unpack_from('<'+fmt, data, off)[0]
    def put(off, fmt, value):
        struct.pack_into('<'+fmt, t, off, value)
    def copy(dst, src, size):
        t[dst:dst+size] = blob[src:src+size]
    age = read(t, 0x2c, 'H')+1
    put(0x2c, 'H', age & 65535)
    t[0x47] = 1
    copy(0x30, 0x3c, 2)
    for axis in range(2):
        pos = read(blob, 0x24+4*axis, 'f')
        low = read(t, 0x240+4*axis, 'f')
        high = read(t, 0x248+4*axis, 'f')
        put(0x240+4*axis, 'f', low if low < pos else pos)
        put(0x248+4*axis, 'f', high if high > pos else pos)
        put(0x1c+4*axis, 'f', f32(pos-read(t, 4*axis, 'f')))
        copy(4*axis, 0x24+4*axis, 4)
    copy(0x24, 0x30, 8)
    copy(0x2e, 0x38, 2)
    area = read(blob, 0x38, 'H')
    put(0x254, 'H', max(read(t, 0x254, 'H'), area))
    t[0x37] = blob[0x41]
    t[0x43] &= blob[0x48]
    t[0x42] &= int(detection_count < 2)
    t[0x44] &= int(area == 1)
    peak = float(blob[0x4e])
    old_peak = read(t, 0x54, 'f')
    put(0x54, 'f', old_peak if old_peak > peak else peak)
    put(0x50, 'f', f32(read(t, 0x50, 'f')+peak))
    if age == 2:
        t[0x256] &= blob[0x49]
        t[0x257] &= blob[0x4a]
    path = 'hold'
    if blob[0x49] == 0 or t[0x258] == 0:
        if read(t, 0x252, 'H') == 0:
            copy(0x18, 0x2c, 4)
            path = 'direct'
        else:
            put(0x18, 'f', f32(f32(weight*read(blob, 0x2c, 'f'))+
                               f32(f32(1.-weight)*read(t, 0x18, 'f'))))
            path = 'smooth'
    if t[0x258] == 0:
        t[0x258] = int(blob[0x49] != 1)
    old = t[0x259]
    new = ((old+1)&255) % 10
    t[0x259] = new
    dst, src = 0x60+new*0x30, 0x60+old*0x30
    t[dst+0x18:dst+0x1c] = t[src+0x18:src+0x1c]
    copy(dst+8, 0xa0, 16)
    copy(8, 0xa0, 16)
    copy(dst, 0x24, 8)
    copy(dst+0x1c, 0x38, 2)
    t[0x25a] |= frame_flags
    t[0x36] = min(t[0x36], blob[0x4c])
    copy(0x32, 0x3e, 2)
    return bytes(t), path
