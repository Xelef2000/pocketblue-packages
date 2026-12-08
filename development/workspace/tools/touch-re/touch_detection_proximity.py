"""Binary32 window and strict-distance policy for palm proximity."""
import struct
from touch_detection_palm_map import unsigned_coordinate


def f32(value):
    return struct.unpack('<f',struct.pack('<f',value))[0]


def window(x,y,radius,bounds):
    xmin,ymin,xmax,ymax=bounds
    def signed(value):
        return value if value<0x80000000 else value-0x100000000
    return (max(signed(unsigned_coordinate(f32(x-radius))),xmin),
            max(signed(unsigned_coordinate(f32(y-radius))),ymin),
            min(unsigned_coordinate(f32(x+radius)),xmax),
            min(unsigned_coordinate(f32(y+radius)),ymax))


def within(x,y,cx,cy,radius):
    dx,dy=f32(cx-x),f32(cy-y)
    return f32(f32(dy*dy)+f32(dx*dx))<f32(radius*radius)
