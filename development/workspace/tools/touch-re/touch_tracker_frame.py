"""Pointer-free tracker preparation/matching records from explicit frame metadata."""
import struct
from touch_geometry import f32


def tracking_inputs(general, *, report_count, gate, current_source, previous_source,
                    irregular, regional_count, blocked_threshold):
    if not 0<=regional_count<=255:
        raise ValueError('Regional count must fit in a byte')
    if len(general)<max(0x43,0x20+regional_count*2):
        raise ValueError('Incomplete general frame metadata/noise values')
    preparation=bytearray(32)
    matching=bytearray(48)
    interval_us=struct.unpack_from('<I',general,8 if irregular==1 else 16)[0]
    interval=f32(f32(interval_us)*f32(1e-6))
    single=int(current_source==1)
    matching[0:4]=bytes((single,general[6],current_source&255,previous_source&255))
    matching[0x20]=general[0x1f]
    struct.pack_into('<f',matching,0x24,interval)
    matching[0x28]=general[0x40]
    matching[0x2b]=gate
    matching[0x2c:0x2e]=general[4:6]
    preparation[0x10]=report_count
    struct.pack_into('<f',preparation,0x14,interval)
    preparation[0x18:0x1b]=bytes((single,general[0x41],general[0x42]))
    first=struct.unpack_from('<H',general,0x20)[0]
    # Count zero deliberately reads the preceding metadata word, as stock does.
    last=struct.unpack_from('<H',general,0x20+regional_count*2-2)[0]
    preparation[0x1b:0x1d]=bytes((int(first>=blocked_threshold),int(last>=blocked_threshold)))
    return bytes(preparation),bytes(matching)
