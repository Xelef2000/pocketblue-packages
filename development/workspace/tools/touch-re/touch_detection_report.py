"""Detection-to-tracker report field construction."""
import struct
from touch_geometry import f32
from touch_detection_palm_map import unsigned_coordinate


def signed_coordinate(value):
    value=unsigned_coordinate(value)
    return value-(1<<32) if value&(1<<31) else value


def build_report(previous, track, position, *, dimensions, strength_index, strength,
                 area, split, valid, peak_count, track_index, row_value, inside,
                 observed_count, delay, source, threshold, alternate_threshold, match_threshold):
    out=bytearray(previous)
    def read(off,fmt):
        return struct.unpack_from('<'+fmt,track,off)[0]
    def put(off,fmt,value):
        struct.pack_into('<'+fmt,out,off,value)
    if split==0:
        out[0x18:0x20]=track[0x24:0x2c]
        out[0x10:0x14]=track[0x18:0x1c]
        kind=1
    else:
        coords=[signed_coordinate(v) for v in position]
        low=[(v-1)&65535 if v else 0 for v in coords]
        high=[(v if ((v+1)&0xffffffff)==limit else v+1)&65535 for v,limit in zip(coords,dimensions)]
        struct.pack_into('<4H',out,0x18,low[0],low[1],high[0],high[1])
        put(0x10,'f',4.5)
        kind=3
    struct.pack_into('<2f',out,0,*position)
    put(0x14,'I',strength_index)
    put(0x20,'H',read(0x2e,'H'))
    put(0x22,'H',area)
    put(0x24,'H',read(0x32,'H'))
    out[0x26]=kind
    out[0x27]=out[0x28]=track[0x37]
    if observed_count<=delay:
        if inside:
            threshold=f32(.075)
        elif source==1:
            threshold=alternate_threshold
    out[0x29]=int(strength>threshold)
    out[0x2a]=row_value
    out[0x2c]=0
    out[0x2d]=int(read(0x34,'H')<4 or strength>match_threshold)
    out[0x2e]=split
    out[0x2f]=track_index
    out[0x30]=valid
    out[0x31]=peak_count
    out[0x32]=track[0x43]
    return bytes(out)
