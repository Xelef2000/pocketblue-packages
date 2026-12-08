"""Read-only whole separated-group audit; native entry state is explicit."""
from collections import Counter
from dataclasses import replace
from unicorn import UC_HOOK_CODE, arm64_const as arm
from oracle_touch_tracker_matching import snapshot,context_from_native
from oracle_touch_tracker_config import admission,closure
from touch_tracker_groups import TrackerGroupProfile,process_groups


def profile_from_native(r,group_obj):
    read=lambda ptr,fmt:r.read(ptr,fmt)[0]
    fast,general,matching=r.read(group_obj+0x40,'<3Q')
    shared=r.symbol('_ZZN25TouchProcessingSharedData8InstanceEvE8instance')
    return TrackerGroupProfile(read(fast+4,'<f'),read(fast+9,'<B'),r.read(general+0x54,'<2H'),
        read(matching+0x10,'<f'),read(matching+0x57,'<B'),read(matching+0x4c,'<f'),
        read(group_obj+0x58,'<f'),read(shared+0x20,'<I'),int(read(group_obj+0x68c,'<f'))&65535)


def install(r):
    stats=dict(calls=0,actions=Counter(),groups=0)
    def entry(uc,address,size,unused):
        group_obj,frame=(uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in range(2))
        read=lambda ptr,fmt:r.read(ptr,fmt)[0]
        obj=read(group_obj+0x38,'<Q');store=snapshot(r,obj)
        detected=read(group_obj+0x30,'<Q');base=read(detected,'<Q');count=read(detected+0x3a,'<B')
        incoming=[bytes(uc.mem_read(base+i*52,52)) for i in range(count)]
        buffer=bytearray(uc.mem_read(group_obj,48))
        contexts={}
        def context_for(index,report):
            if index not in contexts:
                contexts[index]=context_from_native(r,obj,obj+0x20+index*0x1f0,base,frame,4,0.)
            context=contexts[index]
            smooth=read(0xd2e408,'<Q')
            motion=replace(context.update_profile.motion,
                size_weight=read(smooth,'<f') if report[0x30]==1 else 0.,
                size_smoothing=read(smooth+4,'<B') if report[0x30]==1 else 0)
            return replace(context,update_profile=replace(context.update_profile,motion=motion))
        if buffer[0x2d]:
            incoming,actions=process_groups(store,incoming,buffer,profile=profile_from_native(r,group_obj),
                admission=admission(r,obj,read(frame,'<B'),read(frame+1,'<B')),
                context_for=context_for,closure_for=lambda index:closure(r,obj,obj+0x20+index*0x1f0,frame))
        else:actions=()
        def returned(uc,address,size,unused):
            uc.hook_del(handle)
            actual=snapshot(r,obj)
            for key in ('active','opened','identifier','order','histories','records'):
                assert getattr(actual,key)==getattr(store,key),(stats['calls'],key,actions)
            assert bytes(uc.mem_read(base,count*52))==b''.join(incoming)
            assert bytes(uc.mem_read(group_obj,48))==bytes(buffer)
            stats['calls']+=1;stats['groups']+=buffer[0x2d];stats['actions'].update(actions)
        ret=uc.reg_read(arm.UC_ARM64_REG_LR)
        handle=uc.hook_add(UC_HOOK_CODE,returned,begin=ret,end=ret)
    r.uc.hook_add(UC_HOOK_CODE,entry,begin=0x5bf5a4,end=0x5bf5a4)
    return stats
