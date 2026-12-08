"""Owned separated-contact group routing, merging, assignment and tracker effects."""
from dataclasses import dataclass
import struct
from touch_geometry import f32
from touch_assignment_cost import quantize_position, assignment_costs
from touch_assignment_solver import solve_assignment
from touch_tracker_false_split import false_separation
from touch_tracker_matching import match_single, close_one
from touch_track_unmatched import needs_match


@dataclass(frozen=True)
class TrackerGroupProfile:
    fast_speed: float
    fast_age: int
    fast_bounds: tuple
    age_limit: float
    missed_limit: int
    radius_step: float
    delta: float
    previous_source: int
    assignment_limit: int


def squared_distance(record, report):
    delta=tuple(f32(a-b) for a,b in zip(struct.unpack_from('<2f',report),struct.unpack_from('<2f',record,0x20)))
    return f32(f32(delta[0]*delta[0])+f32(delta[1]*delta[1]))


def merged_report(reports, bounds):
    merged=bytearray(52)
    x=y=age=0.
    xmin,ymin=bounds
    xmax=ymax=enabled=0
    smooth=1
    for report in reports:
        px,py=struct.unpack_from('<2f',report)
        x,y=f32(x+px),f32(y+py)
        a,b,c,d=struct.unpack_from('<4H',report,0x18)
        xmin,ymin,xmax,ymax=min(xmin,a),min(ymin,b),max(xmax,c),max(ymax,d)
        enabled |= report[0x29]
        smooth &= report[0x30]
        age=f32(age+report[0x2a])
    factor=f32(1./len(reports))
    struct.pack_into('<2f',merged,0,f32(x*factor),f32(y*factor))
    struct.pack_into('<4H',merged,0x18,(xmin+1)&65535,(ymin+1)&65535,xmax,ymax)
    merged[0x22:0x24]=reports[0][0x22:0x24]
    merged[0x26]=1
    merged[0x29]=enabled
    merged[0x2a]=int(f32(age*factor)) & 255
    merged[0x30]=smooth
    return bytes(merged)


def process_groups(store, reports, matching_buffer, *, profile, admission, context_for, closure_for):
    incoming=list(reports)
    actions=[]
    def match(track, slot, source):
        report=incoming[slot]
        incoming[slot],action,_=match_single(store,track,report,source,squared_distance(store.records[track],report),
            context=context_for(track,report),matching_buffer=matching_buffer)
        actions.append(action)
    for group in range(matching_buffer[0x2d]):
        detected=[i for i,r in enumerate(incoming) if not r[0x2c] and r[0x2d]==1 and r[0x2b]==group]
        tracked=[i for i,r in enumerate(store.records) if needs_match(r[0x108],store.status(i)) and r[0x105]==group]
        nd,nt=matching_buffer[group*3+1:group*3+3]
        # Native index workspaces are zero-filled before selection.
        detected=(detected+[0]*20)[:20]
        tracked=(tracked+[0]*20)[:20]
        if nt==1 and nd==1:
            match(tracked[0],detected[0],2)
            continue
        if nt==0:
            for slot in detected[:nd]:
                incoming[slot],_,_=store.open(incoming[slot],**admission)
                actions.append('open')
            continue
        record=store.records[tracked[0]]
        if (nd in (2,3) and nt==1 and struct.unpack_from('<f',record,0x70)[0]>profile.fast_speed
            and record[0x107]!=3 and struct.unpack_from('<H',incoming[detected[0]],0x22)[0]<=profile.fast_age):
            merged=merged_report([incoming[i] for i in detected[:nd]],profile.fast_bounds)
            _,action,_=match_single(store,tracked[0],merged,3,squared_distance(record,merged),
                context=context_for(tracked[0],merged),matching_buffer=matching_buffer)
            actions.append('merged-'+action)
            continue
        sequence=struct.unpack_from('<H',incoming[detected[0]],0x22)[0]
        if false_separation(store,tracked[:nt],nd,sequence,age_limit=profile.age_limit,
            missed_limit=profile.missed_limit,radius_step=profile.radius_step,delta=profile.delta,
            previous_source=profile.previous_source,first_index=tracked[0]):
            actions.append('false-split-held')
            continue
        positions=[quantize_position(struct.unpack_from('<2f',store.records[i],0x20)) for i in tracked[:nt]]
        detections=[quantize_position(struct.unpack_from('<2f',incoming[i])) for i in detected[:nd]]
        size,costs=assignment_costs(positions,detections,profile.assignment_limit)
        assignment=solve_assignment([costs[i*size:(i+1)*size] for i in range(size)])['match']
        for row,column in enumerate(assignment):
            if column==255:
                continue
            if row<nt:
                if column<nd:
                    match(tracked[row],detected[column],4)
                else:
                    close_one(store,tracked[row],**closure_for(tracked[row]))
                    actions.append('close')
            else:
                slot=detected[column]
                incoming[slot],_,_=store.open(incoming[slot],**admission)
                actions.append('open')
    return incoming,tuple(actions)
