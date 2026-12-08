"""Whole matching/report orchestration audit with explicit native entry state."""
from collections import Counter
from dataclasses import replace
from unicorn import UC_HOOK_CODE,arm64_const as arm
from oracle_touch_tracker_matching import snapshot,context_from_native
from oracle_touch_tracker_config import admission,closure,post_profile
from oracle_touch_tracker_groups import profile_from_native as group_profile
from touch_tracker_reports import TrackerReports
from touch_tracker_routing import run_matching


def install(r):
    stats=dict(calls=0,reports=0,actions=Counter())
    def entry(uc,address,size,unused):
        matching,frame,inputs=(uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in range(3))
        read=lambda ptr,fmt:r.read(ptr,fmt)[0]
        group_obj=matching+8;obj=matching+0x698
        store=snapshot(r,obj)
        detected=read(matching,'<Q');base=read(detected,'<Q');count=read(detected+0x3a,'<B')
        incoming=[bytes(uc.mem_read(base+i*52,52)) for i in range(count)]
        buffer=bytearray(uc.mem_read(group_obj,48))
        contexts={}
        def context_for(index,report,source):
            key=(index,source)
            if key not in contexts:
                contexts[key]=context_from_native(r,obj,obj+0x20+index*0x1f0,base,frame,source,0.)
            context=contexts[key]
            smooth=read(0xd2e408,'<Q')
            motion=replace(context.update_profile.motion,
                size_weight=read(smooth,'<f') if report[0x30]==1 else 0.,
                size_smoothing=read(smooth+4,'<B') if report[0x30]==1 else 0)
            return replace(context,update_profile=replace(context.update_profile,motion=motion))
        manager=read(read(0xd2e270,'<Q')+read(obj+0x270c,'<I')*8,'<Q')
        close_context=dict(closure(r,obj,obj+0x20,frame),carried=read(inputs+0x10,'<B'),
            irregular_count=read(manager+0x488+0x2eaf,'<B'),array_delta=read(obj+0x14,'<f'),
            array_radius_step=read(read(obj+0x26f8,'<Q')+0x48,'<f'))
        output=read(frame+8,'<Q');report_ptr,counter_ptr=r.read(output,'<2Q')
        reports=TrackerReports();reports.data[:]=uc.mem_read(report_ptr,len(reports.data))
        reports.gaps=list(r.read(counter_ptr,'<5I'))
        shared=r.symbol('_ZZN25TouchProcessingSharedData8InstanceEvE8instance')
        before=r.read(shared+0x1c,'<2B')
        post_context=dict(profile=post_profile(r,obj),sequence=read(frame+0x2c,'<H'),
            previous_source=read(shared+0x20,'<I'),current_source=read(shared+0x24,'<I'),
            forward_source=read(obj+0x2718,'<B'))
        incoming,actions,feedback=run_matching(store,incoming,buffer,group_profile=group_profile(r,group_obj),
            admission=admission(r,obj,read(frame,'<B'),read(frame+1,'<B')),
            context_for=context_for,closure_for=lambda index:closure(r,obj,obj+0x20+index*0x1f0,frame),
            close_all_context=close_context,tracker_reports=reports,post_context=post_context)
        def returned(uc,address,size,unused):
            uc.hook_del(handle)
            actual=snapshot(r,obj)
            for key in ('active','opened','identifier','order','histories','records'):
                assert getattr(actual,key)==getattr(store,key),(stats['calls'],key,actions)
            assert bytes(uc.mem_read(base,count*52))==b''.join(incoming)
            assert bytes(uc.mem_read(group_obj,48))==bytes(buffer)
            assert bytes(uc.mem_read(report_ptr,len(reports.data)))==bytes(reports.data)
            assert r.read(counter_ptr,'<5I')==tuple(reports.gaps)
            assert r.read(shared+0x1c,'<2B')==(before if feedback is None else (1,feedback))
            stats['calls']+=1;stats['reports']+=reports.count;stats['actions'].update(actions)
        ret=uc.reg_read(arm.UC_ARM64_REG_LR)
        handle=uc.hook_add(UC_HOOK_CODE,returned,begin=ret,end=ret)
    r.uc.hook_add(UC_HOOK_CODE,entry,begin=0x5cc480,end=0x5cc480)
    return stats
