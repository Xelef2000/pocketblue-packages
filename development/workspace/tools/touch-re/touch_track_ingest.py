"""Report ingestion before motion processing; finite arithmetic, raw metadata copies."""
import struct
from touch_geometry import f32


def ingest(previous, report, size_limit, streak_limit, weight, smooth):
    out, incoming = bytearray(previous), bytearray(report)
    out[0x30:0x38] = previous[0x28:0x30]
    out[0x28:0x30] = previous[0x38:0x40]
    out[0x38:0x48] = report[:16]
    out[0x156] = report[0x30]
    out[0x109] = 0
    size = struct.unpack_from('<H', report, 0x22)[0]
    if size > size_limit:
        out[0x10a] = 0
        small_path = 'reset'
    else:
        out[0x10a] = min(previous[0x10a]+1, 255)
        out[0x109] = int(previous[0x10a] == 255 or out[0x10a] >= streak_limit)
        small_path = 'saturated' if previous[0x10a] == 255 else 'increment'
    incoming[0x2c] = 1
    out[0x108] = 1
    out[0x143] = report[0x2a]
    shape_path = 'unchanged'
    if report[0x30] == 1:
        left, top, right, bottom = struct.unpack_from('<4H', report, 0x18)
        sizes = ((right-left+1)&65535, (bottom-top+1)&65535)
        if smooth:
            old = struct.unpack_from('<2f', previous, 0x50)
            inverse = f32(1.-weight)
            sizes = tuple(f32(f32(new*weight)+f32(value*inverse)) for new,value in zip(sizes,old))
        struct.pack_into('<2f', out, 0x50, *sizes)
        shape_path = 'smooth' if smooth else 'direct'
    for offset, axis, minimum in ((0x1d8,0,True),(0x1dc,1,True),(0x1e0,0,False),(0x1e4,1,False)):
        old = struct.unpack_from('<f', previous, offset)[0]
        new = struct.unpack_from('<f', report, axis*4)[0]
        keep = old < new if minimum else old > new
        if not keep:
            out[offset:offset+4] = report[axis*4:axis*4+4]
    out[0x8a:0x8c] = report[0x24:0x26]
    return bytes(out), bytes(incoming), small_path, shape_path
