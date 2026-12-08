"""Read-only export of explicit private tuning plus initial empty tracker state."""
import json
from pathlib import Path
from unicorn import UC_HOOK_CODE,arm64_const as arm
from oracle_touch_tracker_matching import snapshot
from oracle_touch_tracker_config import admission,closure,post_profile
from oracle_touch_tracker_update import profile_from_native as update_profile
from oracle_touch_tracker_detected import profile_from_native as detected_profile
from oracle_touch_tracker_groups import profile_from_native as group_profile
from touch_tracker_pipeline import TrackerPipelineProfile
from touch_tracker_profile_codec import encode


def install(r,path):
    initial={};stats=dict(exports=0)
    read=lambda ptr,fmt:r.read(ptr,fmt)[0]
    def capture(uc,address,size,unused):
        tracklib=uc.reg_read(arm.UC_ARM64_REG_X0)
        if initial:return
        obj=tracklib+0x748;store=snapshot(r,obj)
        assert store.active==0 and store.order==[] and not any(store.histories)
        initial.update(tracklib=tracklib,records=tuple(store.records),
            events=(read(tracklib+0x2e68,'<H'),read(tracklib+0x2eb0,'<I'),*r.read(tracklib+0x2eae,'<2B')),
            flags=r.read(obj+0x2718,'<2B'),drop=read(tracklib+0x98,'<B'))
    def export(uc,address,size,unused):
        if stats['exports']:return
        matching,frame=(uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in range(2))
        obj=matching+0x698;tracklib=matching-0xb0;report=read(read(matching,'<Q'),'<Q')
        assert tracklib==initial['tracklib']
        cfg=read(obj+0x26f8,'<Q');extra=read(obj+0x2700,'<Q');small=read(0xd2e3c8,'<Q');smooth=read(0xd2e408,'<Q')
        admit=admission(r,obj,0,0)
        for key in ('source','kind','config_byte','irregular','blocked'):admit.pop(key)
        close=closure(r,obj,obj+0x20,frame)['config']
        close.pop('high_noise');close.pop('small_limit')
        policy=dict(base_limit=read(cfg+0x14,'<f'),status_allowance=read(cfg+0x18,'<f'),
            extra_limit=read(extra,'<f'),secondary_limit=read(obj+0x26f4,'<f'))
        topology=read(obj+0x270c,'<I');manager=read(read(0xd2e270,'<Q')+topology*8,'<Q')
        profile=TrackerPipelineProfile(tuple(update_profile(r,obj+0x20+i*0x1f0,report,frame) for i in range(20)),
            admit,close,(read(small+5,'<B'),read(small+8,'<B')),policy,group_profile(r,matching+8),
            post_profile(r,obj),detected_profile(r,tracklib),read(extra+4,'<f'),read(smooth,'<f'),read(smooth+4,'<B'),
            read(tracklib+0x2ea8,'<B'),read(tracklib+0x2eac,'<H'),read(manager+0x480,'<H'),
            r.read(tracklib+0x2e6c,'<15f'),initial['records'],initial['events'],initial['flags'],initial['drop'])
        with Path(path).open('x') as out:json.dump(dict(format='duo2-tracker-profile-v1',profile=encode(profile)),out,indent=2,allow_nan=False)
        stats['exports']+=1
    r.uc.hook_add(UC_HOOK_CODE,capture,begin=0x5c189c,end=0x5c189c)
    r.uc.hook_add(UC_HOOK_CODE,export,begin=0x5cc480,end=0x5cc480)
    return stats
