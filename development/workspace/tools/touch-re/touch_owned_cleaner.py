"""Uncertain-class cleanup on owned detection records and caller palm lookup."""
from dataclasses import dataclass
import struct
from touch_detection_cleaner import candidate,forced_type
from touch_geometry import f32


@dataclass(frozen=True)
class CleanerProfile:
    posture_extra: int
    min_age: int
    max_age: int
    evidence_threshold: float
    pen_evidence_threshold: float
    distance_limit: float
    contrast_blob: int
    contrast_normal: int
    contrast_posture: int
    contrast_pen: int
    minimum_area: int
    low_threshold: int
    streak_limit: int
    age_limit: int


def clean_track(store,index,blob,*,profile,posture,frame_flag,frame_position,signals,palm_lookup):
    record=store.records[index];ring=record[0x259];slot=0x78+ring*0x30
    kind=struct.unpack_from('<I',record,slot)[0];age=struct.unpack_from('<H',record,0x2c)[0]
    values=[struct.unpack_from('<4f',record,0x68+((ring+10-i)%10)*0x30) for i in range(10)]
    threshold=profile.contrast_blob if blob[0x49]==1 else profile.contrast_pen if frame_flag else profile.contrast_posture if posture==1 else profile.contrast_normal
    accepted,reason=candidate(dict(kind=kind,age=age,posture=posture,posture_extra=profile.posture_extra,
        min_age=profile.min_age,max_age=profile.max_age,history=values,
        evidence_threshold=profile.pen_evidence_threshold if frame_flag else profile.evidence_threshold,
        frame_flag=frame_flag,frame_position=frame_position,position=struct.unpack_from('<2f',record),
        distance_limit=profile.distance_limit,contrast_threshold=threshold,
        peak_sum=struct.unpack_from('<f',record,0x50)[0],area=struct.unpack_from('<H',record,0x254)[0],minimum_area=profile.minimum_area))
    result=bytearray(record)
    if accepted and not palm_lookup(record) and struct.unpack_from('<f',record,0x54)[0]<=4. and signals[record[0x36]]>=f32(.12):
        struct.pack_into('<I',result,slot,2)
    forced,override=forced_type(kind,age,values[0],values[1],profile.low_threshold,
        struct.unpack_from('<H',record,0x250)[0],profile.streak_limit,profile.age_limit)
    if forced is not None:struct.pack_into('<I',result,slot,forced)
    store.records[index]=bytes(result)
    return reason,override
