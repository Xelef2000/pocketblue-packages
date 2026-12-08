"""Owned detector-to-tracker report assembly and its track-history updates."""
from dataclasses import dataclass
import struct
from touch_detection_report import build_report
from touch_detection_fill import terminal_contact,history_evidence_route,history_delay,consume_history,has_weak_neighbor
from touch_detection_peak_com import peak_centers,active_peak_slots
from touch_detection_palm_map import unsigned_coordinate
from touch_classifier_tree import inside_virtual_area
from touch_geometry import f32


@dataclass(frozen=True)
class ReportProfile:
    dimensions: tuple
    signals: tuple
    row_map: tuple
    terminal_age: int
    history_delay: int
    noise_delay: int
    threshold: float
    alternate_threshold: float
    match_threshold: float


class DetectionReports:
    def __init__(self,previous=None):
        self.data=bytearray(previous if previous is not None else bytes(4+48*0x34))
        if len(self.data)<4+48*0x34:raise ValueError('Expected storage for 48 reports')

    @property
    def count(self):return self.data[0]

    def emit(self,store,index,area,position,strength_index,split,valid,history,peaks,*,profile,rows,noise,source,virtual_region):
        record=store.records[index]
        if history!=255:
            ring=(record[0x259]-history+10)%10;offset=0x60+ring*0x30
            position=struct.unpack_from('<2f',record,offset);area=struct.unpack_from('<H',record,offset+0x1c)[0]
        row=unsigned_coordinate(f32(position[1]+.5));row_value=rows[profile.row_map[row]] if row<profile.dimensions[1] else 0
        count=self.count
        if count>=48:raise ValueError('Report storage exhausted')
        start=4+count*0x34
        self.data[start:start+0x34]=build_report(self.data[start:start+0x34],record,position,
            dimensions=profile.dimensions,strength_index=strength_index,strength=profile.signals[strength_index],
            area=area,split=split,valid=valid,peak_count=peaks,track_index=index,row_value=row_value,
            inside=inside_virtual_area(position,virtual_region),observed_count=noise,delay=profile.noise_delay,source=source,
            threshold=profile.threshold,alternate_threshold=profile.alternate_threshold,match_threshold=profile.match_threshold)
        self.data[0]=(count+1)&255


def assemble_reports(store,blobs,reports,*,profile,heat,labels,parents,rows,noise,source,posture,virtual_region=None,palm_lookup):
    reports.data[2]=0;allocated=store.allocated;free=0
    def remaining(index,value):
        record=bytearray(store.records[index]);record[0x41]=value;store.records[index]=bytes(record)
    def emit(index,area,position,strength,split,valid,history,peaks):
        reports.emit(store,index,area,position,strength,split,valid,history,peaks,profile=profile,
            rows=rows,noise=noise,source=source,virtual_region=virtual_region)
    for index in range(47):
        if index>=allocated+free or reports.count>33:break
        record=store.records[index];status=store.status(index)
        if status==0:free+=1;continue
        ring=record[0x259];kind=store.snapshot(index).kind;age=store.snapshot(index).age;reported=False
        terminal=terminal_contact(record[0x46],age,profile.terminal_age)
        if status==1:
            blob=blobs[struct.unpack_from('<H',record,0x30)[0]];peaks=blob[0x4e]
            area=struct.unpack_from('<H',blob,0x38)[0];position=struct.unpack_from('<2f',record)
            if kind in (0,2) or (kind==3 and peaks<2):
                emit(index,area,position,blob[0x4c],0,1,255,peaks);reported=True
            elif kind==3:
                peak_data=[struct.unpack_from('<HHB',blob,0x50+i*6) for i in range(9)]
                centers,_=peak_centers(bytes(72),peak_data,peaks,struct.unpack_from('<4H',record,0x24),blob[0x41],labels,parents,heat,profile.signals)
                for peak in active_peak_slots(peak_data,peaks):
                    emit(index,area,struct.unpack_from('<2f',centers,peak*8),blob[0x4c],1,1,255,peaks)
                reported=True
            elif terminal:
                emit(index,area,position,blob[0x4c],0,0,255,peaks);reported=True
        elif status==2:
            if terminal:
                store.set_status(index,0);emit(index,0,(0.,0.),record[0x36],0,0,(record[0x41]-1)&255,1)
                remaining(index,0);reported=True
            else:
                values=struct.unpack_from('<4f',record,0x68+ring*0x30)
                route=history_evidence_route((values[0],values[2],values[3]),kind)
                if route!='report':remaining(index,0);store.set_status(index,int(route=='activate'))
                else:
                    consecutive=struct.unpack_from('<H',record,0x34)[0];delay=history_delay(consecutive,profile.history_delay)
                    if consecutive>=3:reports.data[2]=(reports.data[2]+1)&255
                    consumed=consume_history(record[0x41],delay);position=(0.,0.)
                    if consumed is None:
                        remaining(index,0);store.set_status(index,1);position=struct.unpack_from('<2f',record,0x60+ring*0x30);consumed=0
                    else:remaining(index,consumed)
                    emit(index,0,position,record[0x36],0,1,(consumed-1)&255,1);reported=True
        elif status==4:
            delay=max(record[0x41]-1,0);remaining(index,delay)
            position=struct.unpack_from('<2f',record,0x60+((ring-delay+10)%10)*0x30)
            if has_weak_neighbor(position,profile.dimensions,profile.match_threshold,heat) or palm_lookup(store.records[index]):
                remaining(index,0);store.set_status(index,0)
            else:emit(index,0,position,record[0x36],0,1,delay,1);reported=True
        store.tick_counters(index,int(reported))
    reports.data[1]=posture
    return reports


def group_reports(store,reports,*,squared_limit):
    from touch_close_blobs import mark_close
    size=reports.count*0x34
    updated,pairs,tracks=mark_close(bytes(reports.data[4:4+size]),reports.count,squared_limit)
    if updated is None:raise ValueError('Close-report pair count exceeds terminating native domain')
    reports.data[4:4+size]=updated
    for index in tracks:
        record=bytearray(store.records[index]);record[0x40]=1;store.records[index]=bytes(record)
    return tuple(pairs)
