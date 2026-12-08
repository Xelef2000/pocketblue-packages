"""Persistent owned tracker with explicit tuning and frame metadata."""
from dataclasses import dataclass,replace
import struct
from touch_geometry import f32
from touch_detection_sequence import sequence_gap
from touch_tracker_store import TrackerStore
from touch_tracker_events import TrackerEventState
from touch_tracker_prepare import TrackerFrameState,TrackerPreparation
from touch_tracker_detected import TrackerDetectedState
from touch_tracker_frame import tracking_inputs
from touch_tracker_matching import TrackerMatchingContext
from touch_tracker_update import TrackerUpdateFrame
from touch_tracker_close import close_tracks
from touch_tracker_post import process_tracker_post
from touch_tracker_reports import TrackerReports
from touch_tracker_routing import run_matching


@dataclass(frozen=True)
class TrackerPipelineProfile:
    updates: tuple
    admission: dict
    closure: dict
    closure_small_limits: tuple
    matching: dict
    groups: object
    post: object
    detected: object
    velocity_threshold: float
    size_weight: float
    size_smoothing: int
    regional_count: int
    blocked_threshold: int
    palm_gate_window: int
    thresholds: tuple
    initial_records: tuple
    initial_events: tuple
    initial_flags: tuple
    initial_drop: int


class TrackerPipeline:
    def __init__(self,profile):
        self.profile=profile
        self.store=TrackerStore();self.store.records=list(profile.initial_records)
        self.events=TrackerEventState(*profile.initial_events)
        self.state=TrackerFrameState(*profile.initial_flags)
        self.detected=TrackerDetectedState(profile.initial_drop)
        self.buffers=[TrackerReports(),TrackerReports()];self.buffer_index=0
        self.groups=bytearray(48)
        self.source=2
        self.palm_sequence=0;self.palm_gate=0
        self.frames=0

    def push(self,reports,general,*,gate=0,detector_event=False,heat=False,palm_gate=None):
        p=self.profile
        general=bytearray(general)
        sequence=struct.unpack_from('<H',general,4)[0]
        if general[6]>=6:
            raise ValueError('Unsupported system-state source')
        previous=self.source
        self.source=(1,2,0,1,0,1)[general[6]]
        if palm_gate is not None:
            self.palm_sequence=sequence;self.palm_gate=palm_gate
        if self.source==1 and sequence_gap(self.palm_sequence,sequence)<p.palm_gate_window:
            gate=self.palm_gate
        self.events.retire(self.store,sequence,previous_source=previous)
        if detector_event:
            general[12:14]=bytes((0x34,1));general[8:12]=general[16:20]
        general,event=self.events.timing(general)
        self.events.history(event,int(heat),int(heat),len(reports))
        prep,matching=tracking_inputs(general,report_count=len(reports),gate=gate,current_source=self.source,
            previous_source=previous,irregular=event,regional_count=p.regional_count,blocked_threshold=p.blocked_threshold)
        interval=struct.unpack_from('<f',matching,0x24)[0]
        normal_delta=f32(f32(struct.unpack_from('<I',general,16)[0])*f32(1e-6))
        single,kind,region,special=matching[:4]
        frame=TrackerPreparation(interval,prep[0x1a],(prep[0x1c],prep[0x1b]),0,len(reports),0)
        self.buffer_index^=1
        output=self.buffers[self.buffer_index];output.gaps=[0]*5
        noise=struct.unpack_from('<256H',bytes(general).ljust(544,b'\0'),32)
        def closing(index):
            config=dict(p.closure,high_noise=frame.noise,small_limit=p.closure_small_limits[int(single!=0)])
            return dict(config=config,frame=dict(source=single,noise=matching[0x28],delta=interval),previous_source=previous)
        def closing_all(carried):
            return dict(closing(0),carried=carried,irregular_count=self.events.carried,
                array_delta=self.state.delta,array_radius_step=p.closure['radius_step'])
        def posting():
            return dict(profile=p.post,sequence=sequence,previous_source=previous,
                current_source=self.source,forward_source=self.state.previous_flag)
        if event==1 and general[12]!=0x33:
            self.state.prepare(self.store,frame,velocity_threshold=p.velocity_threshold)
            close_tracks(self.store,**closing_all(event))
            process_tracker_post(self.store,output,**posting())
            if not heat and not reports:
                self.frames+=1
                return dict(reports=bytes(output.data),incoming=list(reports),feedback=None,general=general)
            region=(1,2,0,1,0,1)[general[6]]
            frame=replace(frame,irregular=1)
            event=0
        incoming=self.detected.prepare(reports,profile=p.detected,noise=noise,single=single)
        frame=replace(frame,flag=self.detected.dropped)
        self.state.prepare(self.store,frame,velocity_threshold=p.velocity_threshold)
        self.groups[0x2d]=0
        admission=dict(p.admission,source=single,kind=kind,config_byte=self.state.current_flag,
            irregular=self.events.carried,blocked=self.state.blocked)
        update_frame=TrackerUpdateFrame(interval,single,special,region,gate,self.events.carried,
            p.thresholds[:max(matching[0x20]-1,0)],noise,matching[0x20])
        def context_for(index,report,source):
            template=p.updates[index]
            motion=replace(template.motion,size_weight=p.size_weight if report[0x30]==1 else 0.,
                size_smoothing=p.size_smoothing if report[0x30]==1 else 0,
                reported=dict(template.motion.reported,noise=frame.noise,previous_source=previous))
            update=replace(template,motion=motion,match_limits=dict(template.match_limits,noise=frame.noise))
            policy=dict(p.matching,frame_mode=single,interval=interval,
                full_allowance=self.state.high_noise,half_allowance=self.state.enough_velocity)
            return TrackerMatchingContext(admission,closing(index),update,update_frame,policy)
        group_profile=replace(p.groups,delta=normal_delta,previous_source=previous)
        incoming,actions,feedback=run_matching(self.store,incoming,self.groups,group_profile=group_profile,
            admission=admission,context_for=context_for,closure_for=closing,close_all_context=closing_all(event),
            tracker_reports=output,post_context=posting())
        self.frames+=1
        return dict(reports=bytes(output.data),incoming=incoming,feedback=feedback,general=general,actions=actions)
