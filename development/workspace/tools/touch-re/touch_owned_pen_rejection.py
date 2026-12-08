"""Owned pen-driven palm rejection, angular learning and diagnostic counters."""
from dataclasses import dataclass,field
import struct
from touch_pen_angle import relative_angle
from touch_pen_radial import sector,contains
from touch_detection_pen_border import reject
from touch_detection_pen_flow import signed16,histogram_bin


@dataclass(frozen=True)
class PenRejectionProfile:
    radial_enabled: bool
    border_enabled: bool
    flips: tuple
    dimensions: tuple
    bounds: tuple
    angle_mode: int
    sector_offsets: tuple
    margin: int


@dataclass
class PenRejectionState:
    total: int=0
    count: int=0
    learned: int=0
    active: int=0


@dataclass
class PenFrame:
    present: int
    position: tuple
    orientation: int
    side: int
    angle: int
    valid: int
    category: int
    radial_count: int=0
    border_count: int=0
    processed_count: int=0
    histogram: list=field(default_factory=lambda:[0]*16)


def reject_pen(store,*,profile,state,frame):
    if not frame.present:
        state.total=state.count=state.active=0
        return
    selected=0;maximum=0
    ready=frame.angle!=65535 and frame.valid!=0
    for index in range(48):
        if not store.status(index):continue
        record=store.records[index];area=struct.unpack_from('<H',record,0x2e)[0]
        if area>signed16(maximum):maximum=area;selected=index
        if store.snapshot(index).kind==1:continue
        position=struct.unpack_from('<2f',record)
        if profile.radial_enabled and (state.active or ready):
            if not state.active:state.active=1
            low,high=sector(frame.angle,frame.valid,frame.orientation,frame.side,profile.sector_offsets)
            angle=relative_angle(*position,*frame.position,*profile.flips,profile.angle_mode)
            if contains(low,high,angle,state.learned,profile.margin):
                store.set_kind(index,1);frame.radial_count=(frame.radial_count+1)&0xffffffff
        if store.snapshot(index).kind!=1 and profile.border_enabled and reject(*position,*profile.flips,*profile.dimensions,profile.bounds,frame.orientation,frame.side):
            store.set_kind(index,1);frame.border_count=(frame.border_count+1)&0xffffffff
        frame.processed_count=(frame.processed_count+1)&0xffffffff
    record=store.records[selected]
    angle=relative_angle(*struct.unpack_from('<2f',record),*frame.position,*profile.flips,profile.angle_mode)
    if struct.unpack_from('<H',record,0x2e)[0]>15:
        state.total=(state.total+frame.angle//100-signed16(angle))&0xffffffff;state.count=(state.count+1)&0xffffffff
        if state.count==700:
            signed=state.total if state.total<0x80000000 else state.total-0x100000000
            average=(abs(signed)//700)*(-1 if signed<0 else 1)
            state.learned=signed16(average);state.total=state.count=0
    offset=histogram_bin(frame.angle,frame.valid,frame.category,angle&0xffffffff)
    if offset is not None:
        index=(offset-0xb76c)//4;frame.histogram[index]=(frame.histogram[index]+1)&0xffffffff
