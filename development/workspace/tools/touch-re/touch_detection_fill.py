"""Decision rules for assembling detector tracks into tracker input."""
import struct
from touch_geometry import f32
from touch_detection_palm_map import unsigned_coordinate


def terminal_contact(flag, age, limit):
    return flag==1 and age<limit


def history_evidence_route(evidence,kind):
    # ARM B.PL after FCMP also accepts unordered values.
    if all(value < -200. for value in evidence):
        return 'close'
    return 'report' if kind<4 and kind!=1 else 'activate'


def history_delay(consecutive, configured):
    return (configured-1)&255 if consecutive>=3 else 0


def consume_history(remaining, delay):
    return (remaining-delay)&255 if remaining-1>delay else None


def has_weak_neighbor(position, dimensions, threshold, heat):
    x,y=(unsigned_coordinate(f32(v+.5)) for v in position)
    if x&0x80000000:
        x-=1<<32
    # Native zero-extends converted y before using a 64-bit row loop.
    width,height=dimensions
    minus_point_six=struct.unpack('<f',struct.pack('<I',0xbf19999a))[0]
    step=struct.unpack('<f',struct.pack('<I',0x3b11835d))[0]
    cutoff=unsigned_coordinate(f32(f32(f32(f32(1.-threshold)+minus_point_six)/step)+.5))
    for row in range(y-1,y+2):
        if not 0<=row<height:
            continue
        for col in range(x-1,x+2):
            if 0<=col<width and heat[row*288+col]<cutoff:
                return True
    return False
