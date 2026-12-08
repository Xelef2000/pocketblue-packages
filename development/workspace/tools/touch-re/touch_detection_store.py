"""Owned detection-track storage and explicit lifecycle operations.

The existing byte-record helpers retain their recovered record schema, but all
storage is owned here: there are no pointers, native calls or emulator objects.
Matching, class-transition policy and frame scheduling remain caller operations.
"""
from dataclasses import dataclass
import struct
from touch_detection_track_open import free_slot,eligible,initialize
from touch_detection_track_update import update_track
from touch_detection_lifecycle import change_status,update_counters
from touch_detection_otfc import update_policy


@dataclass
class OtfcContext:
    enabled: bool
    threshold: float
    delay: int
    limits: tuple
    quality_limit: int
    aggregate: tuple=(65535,0,65535,0)
    allowed: tuple=(1,1,1)


@dataclass(frozen=True)
class DetectionSnapshot:
    position: tuple
    radius: float
    bounds: tuple
    age: int
    status: int
    kind: int
    history_index: int
    maximum_area: int


class DetectionStore:
    def __init__(self):
        self.records=[bytes(0x25c) for _ in range(48)]
        self.active=0
        self.allocated=0

    def status(self,index):
        self._check_index(index)
        return struct.unpack_from('<I',self.records[index],0x3c)[0]

    def snapshot(self,index):
        self._check_index(index)
        record=self.records[index];ring=record[0x259]
        return DetectionSnapshot(struct.unpack_from('<2f',record,0),
            struct.unpack_from('<f',record,0x18)[0],struct.unpack_from('<4H',record,0x24),
            struct.unpack_from('<H',record,0x2c)[0],self.status(index),
            struct.unpack_from('<I',record,0x78+ring*0x30)[0],ring,
            struct.unpack_from('<H',record,0x254)[0])

    def _check_index(self,index):
        if not 0<=index<len(self.records):raise ValueError('Invalid detection slot')

    def set_status(self,index,status):
        self._check_index(index)
        state,active,allocated=change_status(self.status(index),status,self.active,self.allocated)
        record=bytearray(self.records[index]);struct.pack_into('<I',record,0x3c,state)
        self.records[index]=bytes(record);self.active,self.allocated=active,allocated

    def open(self,blob,*,strength,threshold,detection_count,frame_flags):
        if len(blob)!=0xb0:raise ValueError('Expected a complete blob record')
        slot=free_slot([self.status(index) for index in range(48)])
        if slot is None or not eligible(strength,threshold,blob[0x40]):return None
        self.set_status(slot,1)
        self.records[slot]=initialize(self.records[slot],blob,detection_count,frame_flags)
        return slot

    def update(self,index,blob,*,detection_count,weight,frame_flags,otfc):
        self._check_index(index)
        if len(blob)!=0xb0:raise ValueError('Expected a complete blob record')
        record,path=update_track(self.records[index],blob,detection_count,weight,frame_flags)
        if otfc.enabled:
            state,streak,aggregate,allowed,_=update_policy(True,otfc.threshold,otfc.delay,otfc.limits,
                struct.unpack_from('<2f',record,0x1c),struct.unpack_from('<I',record,0x48)[0],record[0x4c],
                record[0x36],otfc.quality_limit,struct.unpack_from('<4H',record,0x24),otfc.aggregate,otfc.allowed)
            record=bytearray(record);struct.pack_into('<I',record,0x48,state);record[0x4c]=streak
            record=bytes(record);otfc.aggregate,otfc.allowed=aggregate,allowed
        self.records[index]=record
        return path

    def set_kind(self,index,kind):
        self._check_index(index)
        record=bytearray(self.records[index]);slot=0x78+record[0x259]*0x30
        struct.pack_into('<I',record,slot,kind&0xffffffff)
        self.records[index]=bytes(record)

    def tick_counters(self,index,flag):
        self._check_index(index)
        record=bytearray(self.records[index]);slot=0x78+record[0x259]*0x30
        first,second,consecutive=update_counters(struct.unpack_from('<I',record,slot)[0],
            *struct.unpack_from('<2H',record,0x250),struct.unpack_from('<H',record,0x34)[0],flag&255)
        struct.pack_into('<2H',record,0x250,first,second);struct.pack_into('<H',record,0x34,consecutive)
        self.records[index]=bytes(record)


def encode_detection_blob(feature,scores):
    """Encode owned feature/score values for the recovered track-record helpers."""
    blob=feature.component
    if len(feature.peaks)>10 or len(scores)!=4:
        raise ValueError('Unsupported peak/score count')
    out=bytearray(0xb0)
    struct.pack_into('<8f',out,0,*blob.moments)
    struct.pack_into('<f2ff',out,0x20,feature.halo_sum,*feature.position,feature.radius)
    struct.pack_into('<4H3Hh',out,0x30,*blob.bounds,blob.count,blob.max_count,blob.index,feature.angle)
    struct.pack_into('<4B',out,0x40,blob.state,blob.label,blob.index+1,feature.forced)
    struct.pack_into('<I4B',out,0x44,feature.border,*feature.flags)
    struct.pack_into('<4B',out,0x4c,blob.minimum,len(feature.peaks),feature.active_peaks,feature.pen_rejected)
    for index,peak in enumerate(feature.peaks):struct.pack_into('<2HB',out,0x50+index*6,*peak)
    struct.pack_into('<3f',out,0x8c,*feature.shape,feature.halo)
    struct.pack_into('<6BH',out,0x98,*(value for pair in feature.topography for value in pair),feature.area)
    struct.pack_into('<4f',out,0xa0,*scores)
    return bytes(out)
