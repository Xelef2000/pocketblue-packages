"""Owned grip, suspension and padded-center stages for detector postprocessing."""
from dataclasses import dataclass
import struct
from touch_grip import region,update
from touch_detection_suspension import evaluate,apply_policy
from touch_detection_padding import padded_center
from touch_classifier_tree import inside_virtual_area


@dataclass(frozen=True)
class GripProfile:
    enabled: bool
    width: int
    top: int
    short: int
    long: int
    ignored_bottom: int


def reject_grip(store,blob_count,*,profile):
    if not profile.enabled:return
    p=profile
    for index in range(48):
        if not store.status(index):continue
        record=bytearray(store.records[index]);x,y=struct.unpack_from('<2f',record)
        which=region(x,y,p.width,p.top,p.short,p.long,p.ignored_bottom)
        opposite=False
        if which in (0,1):
            for i,other in enumerate(store.records):
                if i==index or not store.status(i):continue
                ox,oy=struct.unpack_from('<2f',other)
                if oy<p.long-p.ignored_bottom-1 and (ox<p.width if which==0 else ox>=p.width and ox>p.short-p.width-1):opposite=True;break
        slot=0x78+record[0x259]*0x30
        initial,counter,kind,_=update(struct.unpack_from('<I',record,slot)[0],*struct.unpack_from('<2H',record,0x2c),
            record[0x58],struct.unpack_from('<I',record,0x5c)[0],which,opposite,blob_count)
        record[0x58]=initial;struct.pack_into('<I',record,0x5c,counter);struct.pack_into('<I',record,slot,kind)
        store.records[index]=bytes(record)


def mark_terminal(store):
    for index in range(48):
        if not store.status(index):continue
        record=store.records[index];ring=record[0x259]
        current=struct.unpack_from('<I',record,0x78+ring*0x30)[0];previous=struct.unpack_from('<I',record,0x78+((ring+9)%10)*0x30)[0]
        if struct.unpack_from('<H',record,0x2c)[0]>1 and current|4==5 and previous|2==2:
            record=bytearray(record);record[0x46]=1;store.records[index]=bytes(record)


def suspend_active(store,blobs,*,configuration,posture,frame_position,frame_flag,palm_lookup):
    for index in range(48):
        if store.status(index)!=1:continue
        record=store.records[index]
        accepted,x,z,_=evaluate(record,configuration,posture,frame_position,frame_flag)
        if not accepted or palm_lookup(record):continue
        blob=blobs[struct.unpack_from('<H',record,0x30)[0]]
        kind,delay,_=apply_policy(store.snapshot(index).kind,store.snapshot(index).age,struct.unpack_from('<H',record,0x34)[0],
            blob[0x49],blob[0x4a],record[0x257],configuration[0xe60],posture,x,z)
        if kind is not None:store.set_kind(index,kind)
        if delay is not None:
            record=bytearray(store.records[index]);record[0x41]=delay;store.records[index]=bytes(record);store.set_status(index,2)


def pad_centers(store,blobs,*,labels,heat,parents,signals,dimensions,ratio,baseline,virtual_baseline,high_noise,virtual_region=None):
    for index in range(48):
        if store.status(index) not in (1,2):continue
        record=store.records[index];kind=store.snapshot(index).kind
        if not record[0x47] or kind not in (0,2,4) or struct.unpack_from('<H',record,0x2e)[0]>=30:continue
        blob=blobs[struct.unpack_from('<H',record,0x30)[0]]
        selected=virtual_baseline if high_noise==0 and inside_virtual_area(struct.unpack_from('<2f',record),virtual_region) else baseline
        labels,position,_=padded_center(labels,heat,parents,signals,struct.unpack_from('<4H',blob,0x30),dimensions,
            blob[0x49],blob[0x41],signals[blob[0x4c]],ratio,selected)
        result=bytearray(record);struct.pack_into('<2f',result,0,*position);store.records[index]=bytes(result)
    return labels
