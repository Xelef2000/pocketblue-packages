"""Owned detector assignment orchestration; class and unmatched policies are external."""
from dataclasses import dataclass
import struct
from touch_assignment_apply import squared_limit,needs_new_track
from touch_assignment_cost import assignment_costs
from touch_assignment_solver import solve_assignment
from touch_detection_match_input import assignment_position


@dataclass(frozen=True)
class MatchingProfile:
    scale: tuple
    cost_squared_limit: int
    normal_limit: float
    special_limit: float
    open_threshold: float
    update_weight: float
    signals: tuple


def match_detections(store,blobs,*,profile,previous_count,frame_flags,otfc):
    if len(blobs)>48 or any(len(blob)!=0xb0 for blob in blobs):
        raise ValueError('Expected at most 48 complete detector records')
    blob_indices=[i for i,b in enumerate(blobs) if b[0x41] and b[0x40]&254!=4]
    track_indices=[i for i in range(48) if store.status(i) in (1,2)]
    tracks=[assignment_position(struct.unpack_from('<2f',store.records[i]),profile.scale,
        struct.unpack_from('<2f',store.records[i],0x1c)) for i in track_indices]
    detections=[assignment_position(struct.unpack_from('<2f',blobs[i],0x24),profile.scale) for i in blob_indices]
    n,flat=assignment_costs(tracks,detections,profile.cost_squared_limit)
    solution=solve_assignment([flat[i*n:(i+1)*n] for i in range(n)])
    limit=squared_limit(n,len(detections),(store.allocated,previous_count),profile.normal_limit,profile.special_limit)
    actions=[]
    def clear(index):
        record=bytearray(store.records[index]);record[0x47]=0;store.records[index]=bytes(record)
    for row,col in enumerate(solution['match']):
        index=track_indices[row] if row<len(track_indices) else None
        if col>=len(detections):
            if index is not None:clear(index);actions.append(('unmatched',index,None))
            continue
        blob_index=blob_indices[col];blob=blobs[blob_index]
        replace=index is not None and needs_new_track(struct.unpack_from('<2f',store.records[index]),struct.unpack_from('<2f',blob,0x24),limit)
        if index is None or replace:
            opened=store.open(blob,strength=profile.signals[blob[0x4c]],threshold=profile.open_threshold,
                detection_count=len(detections),frame_flags=frame_flags)
            if replace:clear(index)
            actions.append(('replace' if replace else 'open',opened,blob_index))
        else:
            store.update(index,blob,detection_count=len(detections),weight=profile.update_weight,frame_flags=frame_flags,otfc=otfc)
            actions.append(('update',index,blob_index))
    return tuple(actions)
