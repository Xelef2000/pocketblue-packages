"""Owned detector class pass; caller supplies profiles and palm-map operations."""
from dataclasses import dataclass
import struct
from touch_detection_evidence import refresh_rectangle,relief_evidence,transition
from touch_owned_cleaner import clean_track
from touch_detection_classify_input import eligible,ready,nearby,adjust,strongest
from touch_detection_classify_policy import apply_candidate


@dataclass(frozen=True)
class ClassPolicy:
    transitions: tuple
    relief: tuple
    cleaner: object
    delay: int
    initial_area: int
    initial_strength: float
    pen_offsets: tuple
    history_offsets: tuple
    area_ranges: tuple
    single_mode: int
    strength_limit: float
    age_limit: int
    posture_offset: int
    pen_distance: int
    pen_override: int
    pen_age: int
    posture_gate: int


def classify_tracks(store,blobs,*,profile,signals,posture,high_noise,frame_flag,frame_position,
                    detection_count,virtual_region=None,palm_lookup,palm_write):
    target=4
    for index in range(48):
        if not store.status(index):continue
        record=store.records[index];blob_index=struct.unpack_from('<H',record,0x30)[0]
        blob=blobs[blob_index];current=store.snapshot(index).kind;age=store.snapshot(index).age
        refresh_rectangle(store,index,blob,profiles=profile.relief)
        record=store.records[index];strength=signals[record[0x36]]
        if store.status(index)!=1 or not eligible(record[0x44],age,strength):continue
        relief_evidence(store,index,blob,profiles=profile.relief);record=store.records[index]
        if not ready(record[0x43],age,profile.delay,struct.unpack_from('<f',record,8)[0]):continue
        ring=record[0x259];slot=0x68+ring*0x30
        values=struct.unpack_from('<4f',record,slot)
        near=frame_flag and nearby(frame_position,struct.unpack_from('<2f',record),profile.pen_distance)
        if near:values=adjust(values,profile.pen_offsets)
        if age>1 and record[0x40]==1 and current<4 and current!=1:values=adjust(values,profile.history_offsets)
        updated=bytearray(record);struct.pack_into('<4f',updated,slot,*values);store.records[index]=bytes(updated)
        accepted=False
        if age==1:
            if struct.unpack_from('<H',record,0x2e)[0]>profile.initial_area and strength>profile.initial_strength:
                target=strongest(struct.unpack_from('<4f',record,8))
                accepted=transition(store.records[index],blob,target,profile=profile.transitions[current][target],
                    posture=posture,posture_offset=profile.posture_offset,virtual_region=virtual_region)
        else:
            target=strongest(values);selected=profile.transitions[current][target]
            if age<=selected.direct_age:
                accepted=transition(store.records[index],blob,target,profile=selected,posture=posture,
                    posture_offset=profile.posture_offset,virtual_region=virtual_region)
            if not accepted:
                accepted=transition(store.records[index],blob,target,profile=selected,posture=posture,
                    posture_offset=profile.posture_offset,virtual_region=virtual_region,use_history=True)
        mode=int(not(profile.single_mode and store.active<=1 and record[0x42] and detection_count==0))
        accepted,_=apply_candidate(int(accepted),target,current,area=struct.unpack_from('<H',record,0x2e)[0],
            area_range=profile.area_ranges[target],age=age,mode=mode,strength=strength,strength_limit=profile.strength_limit,
            age_limit=profile.age_limit,posture=posture,maximum_area=struct.unpack_from('<H',record,0x254)[0])
        if accepted:store.set_kind(index,target)
        else:
            if age>1:store.set_kind(index,current)
            clean_track(store,index,blob,profile=profile.cleaner,posture=posture,frame_flag=frame_flag,
                frame_position=frame_position,signals=signals,palm_lookup=palm_lookup)
        if (profile.pen_override==1 and near and age<profile.pen_age) or blob[0x43]==1:store.set_kind(index,1)
        if target!=current:refresh_rectangle(store,index,blob,profiles=profile.relief)
        kind=store.snapshot(index).kind
        if kind==3 and (high_noise==1 or (profile.posture_gate and posture==1)):
            store.set_kind(index,4);kind=4
        if kind==1:palm_write(blob,store.records[index][0x25a])
