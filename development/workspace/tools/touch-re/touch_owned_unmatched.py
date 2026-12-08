"""Owned detector unmatched traversal and tap-history retention."""
from dataclasses import dataclass
import struct
from touch_detection_unmatched import action
from touch_detection_tap import evaluate
from touch_classifier_tree import inside_virtual_area


@dataclass(frozen=True)
class TapProfile:
    single_mode: int
    modes: tuple
    posture_base: int


@dataclass
class TapContext:
    palm_gate: int=0


def analyze_tap(store,index,*,profile,context,posture,frame_flag,detection_count,signals,virtual_region,palm_lookup):
    record=store.records[index]
    mode=int(not(profile.single_mode and store.active<=1 and record[0x42] and detection_count==0))
    selected=profile.modes[mode]
    context.palm_gate=0
    accepted,count,reason=evaluate(record,selected,mode=mode,posture=dict(base=profile.posture_base,value=posture),
        frame_flag=frame_flag,strength=signals[record[0x36]],inside=inside_virtual_area(struct.unpack_from('<2f',record),virtual_region))
    if accepted and (mode==0 or not palm_lookup(record,context.palm_gate)):
        store.set_status(index,4);store.set_kind(index,0);context.palm_gate=mode^1
        updated=bytearray(store.records[index]);updated[0x41]=min(count,selected[19]);store.records[index]=bytes(updated)
    return reason


def handle_unmatched(store,*,profile,context,posture,frame_flag,detection_count,signals,virtual_region=None,palm_lookup):
    decisions=[]
    for index in range(48):
        record=store.records[index];decision=action(store.status(index),record[0x47],record[0x41])
        if decision=='analyze':
            reason=analyze_tap(store,index,profile=profile,context=context,posture=posture,frame_flag=frame_flag,
                detection_count=detection_count,signals=signals,virtual_region=virtual_region,palm_lookup=palm_lookup)
            if store.status(index)!=4:store.set_status(index,3)
            decisions.append((index,decision,reason))
        elif decision=='close':store.set_status(index,3);decisions.append((index,decision,None))
    return tuple(decisions)
