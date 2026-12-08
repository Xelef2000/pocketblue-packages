"""Continuous owned tracker storage and matching/report orchestration.

Only the first store snapshot is imported. Later snapshots are comparisons, never
inputs to owned state. Frame/source inputs, preparation dispatch and configuration remain external.
"""
from collections import Counter
import struct
from unicorn import UC_HOOK_CODE, arm64_const as arm
from oracle_touch_tracker_matching import snapshot
from touch_tracker_prepare import TrackerPreparation, TrackerFrameState
from touch_tracker_close import close_tracks
from touch_tracker_events import TrackerEventState
from touch_tracker_retirement import clean_tracks, retire_old_tracks, force_close_tracks
from touch_tracker_reports import TrackerReports
from touch_tracker_post import process_tracker_post
from oracle_touch_tracker_config import closure, post_profile
from oracle_touch_tracker_matching_run import apply_matching


OPERATIONS = {0x5cc480:'run-matching',0x5c564c:'irregular',0x5c5714:'prepare',
    0x5c189c:'retire-sequence',0x5c1918:'timing',0x5c1984:'history',0x5c704c:'clean'}


def install(r):
    stats = dict(calls=Counter(), initial_imports=0, comparisons=0, reports=0, actions=Counter())
    states, frame_states, report_buffers, event_states = {}, {}, {}, {}
    busy = [False]
    shared = r.symbol('_ZZN25TouchProcessingSharedData8InstanceEvE8instance')
    read = lambda ptr, fmt: r.read(ptr, fmt)[0]
    def compare(obj, store, operation, when):
        actual = snapshot(r, obj)
        for key in ('active','opened','identifier','order','histories','records'):
            assert getattr(actual,key) == getattr(store,key), (operation,when,key,dict(stats['calls']))
        stats['comparisons'] += 1
    def entry(uc, address, size, unused):
        if busy[0]:
            return
        args = [uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in range(5)]
        operation = OPERATIONS[address]
        obj = args[0]+0x698 if operation=='run-matching' else args[0]+0x748 if operation in ('retire-sequence','timing','history') else args[0]
        tracklib=obj-0x748
        if obj not in states:
            states[obj] = snapshot(r,obj)
            frame_states[obj] = TrackerFrameState(*r.read(obj+0x2718,'<2B'))
            event_states[obj]=TrackerEventState(read(tracklib+0x2e68,'<H'),read(tracklib+0x2eb0,'<I'),*r.read(tracklib+0x2eae,'<2B'))
            stats['initial_imports'] += 1
        store, state = states[obj], frame_states[obj]
        events=event_states[obj]
        assert read(tracklib+0x2e68,'<H')==events.previous_sequence
        assert read(tracklib+0x2eb0,'<I')==events.previous_timing_sequence
        assert r.read(tracklib+0x2eae,'<2B')==(events.consecutive,events.carried)
        compare(obj,store,operation,'entry')
        busy[0] = True
        checks = []
        previous_source = read(shared+0x20,'<I')
        if operation == 'irregular':
            prepare_frame, frame, inputs = args[1:4]
            incoming = TrackerPreparation(read(prepare_frame+0x14,'<f'),read(prepare_frame+0x1a,'<B'),
                (read(prepare_frame+0x1c,'<B'),read(prepare_frame+0x1b,'<B')),read(prepare_frame+0x1d,'<B'),
                read(prepare_frame+0x10,'<B'),read(prepare_frame+0x1e,'<B'))
            state.prepare(store,incoming,velocity_threshold=read(read(obj+0x2700,'<Q')+4,'<f'))
            manager=read(read(0xd2e270,'<Q')+read(obj+0x270c,'<I')*8,'<Q')
            close_tracks(store,**closure(r,obj,obj+0x20,frame),carried=read(inputs+0x10,'<B'),
                irregular_count=read(manager+0x488+0x2eaf,'<B'),array_delta=state.delta,
                array_radius_step=read(read(obj+0x26f8,'<Q')+0x48,'<f'))
        if operation == 'run-matching':
            extra,actions,count=apply_matching(r,args[0],args[1],args[2],store,report_buffers)
            checks.extend(extra)
            stats['actions'].update(actions)
            stats['reports']+=count
        elif operation=='retire-sequence':
            events.retire(store,args[1]&65535,previous_source=previous_source)
        elif operation=='timing':
            frame,inputs=args[1:3]
            general,flag=events.timing(bytes(uc.mem_read(frame+0xb6a4,192)),event=read(inputs+16,'<B'))
            checks.extend([(frame+0xb6a4,general),(inputs+16,bytes((flag,)))])
        elif operation=='history':
            frame,event=args[1:3]
            events.history(event&255,read(frame+0xb75d,'<B'),read(frame+0xaf80,'<B'),read(frame+0xaf84,'<B'))
        elif operation in ('retire','clean','force-close'):
            {'retire':retire_old_tracks,'clean':clean_tracks,'force-close':force_close_tracks}[operation](
                store,previous_source=previous_source)
        elif operation == 'prepare':
            frame = args[1]
            incoming = TrackerPreparation(read(frame+0x14,'<f'),read(frame+0x1a,'<B'),
                (read(frame+0x1c,'<B'),read(frame+0x1b,'<B')),read(frame+0x1d,'<B'),
                read(frame+0x10,'<B'),read(frame+0x1e,'<B'))
            state.prepare(store,incoming,velocity_threshold=read(read(obj+0x2700,'<Q')+4,'<f'))
            checks.extend([(obj+0x2718,bytes((state.previous_flag,state.current_flag))),
                (obj+0x2708,bytes(state.blocked)),(obj+0x18,bytes((state.high_noise,state.enough_velocity)))])
        elif operation == 'irregular':
            frame=args[2]
            output=read(frame+8,'<Q');report_ptr,counter_ptr=r.read(output,'<2Q')
            if report_ptr not in report_buffers:
                reports=TrackerReports();reports.data[:]=uc.mem_read(report_ptr,len(reports.data))
                report_buffers[report_ptr]=reports
            reports=report_buffers[report_ptr]
            # Gap counters belong to the shared output frame, supplied explicitly.
            reports.gaps=list(r.read(counter_ptr,'<5I'))
            before=r.read(shared+0x1c,'<2B')
            feedback=process_tracker_post(store,reports,profile=post_profile(r,obj),sequence=read(frame+0x2c,'<H'),
                previous_source=previous_source,current_source=read(shared+0x24,'<I'),forward_source=state.previous_flag)
            if operation=='irregular':
                feedback=None
            checks.extend([(counter_ptr,struct.pack('<5I',*reports.gaps)),(report_ptr,bytes(reports.data)),(shared+0x1c,bytes(before if feedback is None else (1,feedback)))])
            stats['reports']+=reports.count
        checks.extend([(tracklib+0x2e68,struct.pack('<H',events.previous_sequence)),
            (tracklib+0x2eb0,struct.pack('<I',events.previous_timing_sequence)),
            (tracklib+0x2eae,bytes((events.consecutive,events.carried)))])
        def returned(uc,address,size,unused):
            uc.hook_del(handle)
            compare(obj,store,operation,'return')
            for ptr,expected in checks:
                assert bytes(uc.mem_read(ptr,len(expected))) == expected,(operation,'output',hex(ptr),dict(stats['calls']))
            stats['calls'][operation]+=1
            busy[0]=False
        ret=uc.reg_read(arm.UC_ARM64_REG_LR)
        handle=uc.hook_add(UC_HOOK_CODE,returned,begin=ret,end=ret)
    for address in OPERATIONS:
        r.uc.hook_add(UC_HOOK_CODE,entry,begin=address,end=address)
    return stats
