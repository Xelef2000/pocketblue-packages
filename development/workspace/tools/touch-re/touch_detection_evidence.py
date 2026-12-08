"""Class-transition and relief evidence from owned detection records."""
from dataclasses import dataclass
import struct
from touch_classifier_tree import inside_virtual_area
from touch_detection_transition import direct,history
from touch_detection_relief import rectangle,contains,adjusted


@dataclass(frozen=True)
class TransitionProfile:
    direct_margins: tuple
    history_margins: tuple
    minimum: int
    local_offset: int
    depth: int
    direct_age: int
    permitted: int
    extra_depth: int


@dataclass(frozen=True)
class ReliefProfile:
    offsets: tuple
    enabled: int
    age_limit: int
    double_age: int
    padding: int


def transition(record,blob,target,*,profile,posture,posture_offset,virtual_region=None,use_history=False):
    index=record[0x259];current=struct.unpack_from('<I',record,0x78+index*0x30)[0]
    kwargs=dict(posture=posture,flagged=blob[0x48],local_offset=profile.local_offset,
        posture_offset=posture_offset,inside=inside_virtual_area(struct.unpack_from('<2f',record),virtual_region))
    if not use_history:
        return direct(target,current,struct.unpack_from('<4f',record,8),profile.direct_margins,
            profile.minimum,permitted=profile.permitted,**kwargs)
    count=min(struct.unpack_from('<H',record,0x2c)[0],10)
    values=[struct.unpack_from('<4f',record,0x68+((index+10-i)%10)*0x30) for i in range(count)]
    return history(target,current,values,profile.history_margins,profile.minimum,count=count,
        depth=profile.depth,extra_depth=profile.extra_depth,**kwargs)


def refresh_rectangle(store,index,blob,*,profiles):
    record=bytearray(store.records[index]);ring=record[0x259]
    kind=struct.unpack_from('<I',record,0x78+ring*0x30)[0]
    rect=rectangle(struct.unpack_from('<2f',record,0x1c),struct.unpack_from('<4H',blob,0x30),profiles[kind].padding)
    struct.pack_into('<4f',record,0x80+ring*0x30,*rect);store.records[index]=bytes(record)


def relief_evidence(store,index,blob,*,profiles):
    record=store.records[index];ring=record[0x259]
    kind=struct.unpack_from('<I',record,0x78+ring*0x30)[0]
    values=struct.unpack_from('<4f',record,0x68+ring*0x30)
    matched=None
    if store.allocated and struct.unpack_from('<H',record,0x2c)[0]<=profiles[kind].age_limit:
        for slot,other in enumerate(store.records):
            status=store.status(slot);age=struct.unpack_from('<H',other,0x2c)[0]
            if status==0:continue
            if status!=3 and age<=1:continue
            history_index=other[0x259] if status==3 else (other[0x259]+9)%10
            other_kind=struct.unpack_from('<I',other,0x78+history_index*0x30)[0]
            profile=profiles[other_kind]
            if profile.enabled==1 and contains(struct.unpack_from('<4f',other,0x80+history_index*0x30),struct.unpack_from('<4H',blob,0x30)):
                values=adjusted(values,profile.offsets,age>profile.double_age);matched=slot;break
    result=bytearray(record);struct.pack_into('<4f',result,8,*values);store.records[index]=bytes(result)
    return matched
