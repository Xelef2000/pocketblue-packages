"""Track initialization fields and small-contact policy; storage lifecycle is external."""
import struct
from touch_geometry import f32


def initial_fields(previous, report, mode, identifier, radius):
    out = bytearray(previous)
    for offset, length in ((0xdb,1),(0x164,4),(0x15a,1),(0x15c,8),(0xd0,1),
            (0x58,8),(0xd8,2),(0x150,4),(0x14c,4),(0x78,16),(0x70,8),
            (0xf2,2),(0x48,8),(0x144,4),(0xda,1),(0x148,1),(0x60,16),
            (0xe4,8),(0xe9,8),(0xf4,4),(0x104,1),(0x10b,1),(0x1d0,4),(0x10d,1)):
        out[offset:offset+length] = bytes(length)
    out[0x155] = int(mode&255 == 0)
    struct.pack_into('<I', out, 0xd4, 1)
    struct.pack_into('<H', out, 0x158, identifier&65535)
    for offset in (0, 0x38, 0x20, 0x18, 0x168):
        out[offset:offset+8] = report[:8]
    out[0x40:0x48] = report[8:16]
    out[0x154] = 1
    out[0x8a:0x8c] = report[0x24:0x26]
    struct.pack_into('<f', out, 0xf8, float(radius))
    out[0x107:0x109] = b'\x01\x01'
    return bytes(out)


def final_fields(previous, report, source, kind, config_byte, irregular, small_limit):
    out = bytearray(previous)
    out[0x141] = int(irregular&255 != 0)
    left, top, right, bottom = struct.unpack_from('<4H', report, 0x18)
    struct.pack_into('<2f', out, 0x50, float(right-left+1), float(bottom-top+1))
    out[0x143] = report[0x2a]
    size = struct.unpack_from('<H', report, 0x22)[0]
    small = size <= small_limit
    # The stock load is an unsigned integer conversion, not a float read.
    strength = struct.unpack_from('<I', report, 0x14)[0]
    measure = f32(1.-f32(f32(f32(float(strength))*0.002220354275777936)+f32(.6)))
    out[0x142] = int(source&255 != 0 or measure < .12 or small)
    out[0x10a] = int(small)
    area = struct.unpack_from('<H', report, 0x20)[0]
    struct.pack_into('<H', out, 0xfc, area)
    struct.pack_into('<f', out, 0x100, float(area))
    out[0x10c] = 0
    struct.pack_into('<Q', out, 0x190, 0)
    out[0x157] = int(kind&255 == 5)
    out[0x1c1] = config_byte&255
    out[0x156] = report[0x30]
    out[0x1d4] = int(report[0x32] != 0)
    out[0x1d8:0x1e0] = report[:8]
    out[0x1e0:0x1e8] = report[:8]
    return bytes(out)
