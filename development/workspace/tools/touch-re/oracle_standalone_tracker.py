"""Audit a vendor-free tracker core from explicit per-frame reports and metadata."""
import json
from pathlib import Path
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_tracker_pipeline import TrackerPipeline
from touch_tracker_profile_codec import decode
from oracle_touch_tracker_matching import snapshot


def install(r,profile_path):
    fixture=json.loads(Path(profile_path).read_text(),object_hook=decode)
    pipeline=TrackerPipeline(fixture['profile'])
    stats=dict(frames=0,reports=0,feedback=0)
    pending={}
    shared=r.symbol('_ZZN25TouchProcessingSharedData8InstanceEvE8instance')
    read=lambda ptr,fmt:r.read(ptr,fmt)[0]
    def prepare(uc,address,size,unused):
        manager,frame,inputs,output=(uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in range(4))
        assert not pending
        count=read(frame+0xaf84,'<B');base=frame+0xaf88
        reports=[bytes(uc.mem_read(base+i*52,52)) for i in range(count)]
        heat=bool(read(frame+0xb75d,'<B'))
        expected=pipeline.push(reports,bytes(uc.mem_read(frame+0xb6a4,192)),gate=read(frame+0xaf85,'<B'),
            heat=heat,palm_gate=read(shared+0x2a,'<B') if heat else None)
        pending.update(tracklib=manager+0x488,frame=frame,output=output,expected=expected)
    def entry(uc,address,size,unused):
        tracklib=uc.reg_read(arm.UC_ARM64_REG_X0)
        assert pending['tracklib']==tracklib
        def returned(uc,address,size,unused):
            uc.hook_del(handle)
            expected=pending['expected'];obj=tracklib+0x748
            actual=snapshot(r,obj)
            for key in ('active','opened','identifier','order','histories','records'):
                left,right=getattr(actual,key),getattr(pipeline.store,key)
                if key=='records' and left!=right:
                    diff=[(j,hex(i),a,b) for j,(ra,rb) in enumerate(zip(left,right)) for i,(a,b) in enumerate(zip(ra,rb)) if a!=b][:20]
                else:diff=[]
                assert left==right,(stats['frames'],key,diff)
            report_ptr,counter_ptr=r.read(pending['output'],'<2Q')
            assert bytes(uc.mem_read(report_ptr,484))==expected['reports'],('output',stats['frames'])
            assert r.read(counter_ptr,'<5I')==tuple(pipeline.buffers[pipeline.buffer_index].gaps),('gaps',stats['frames'])
            assert bytes(uc.mem_read(pending['frame']+0xaf88,len(expected['incoming'])*52))==b''.join(expected['incoming']),('incoming',stats['frames'])
            assert r.read(obj+0x2718,'<2B')==(pipeline.state.previous_flag,pipeline.state.current_flag)
            assert read(tracklib+0x98,'<B')==pipeline.detected.dropped
            assert read(tracklib+0x2e68,'<H')==pipeline.events.previous_sequence
            assert read(tracklib+0x2eb0,'<I')==pipeline.events.previous_timing_sequence
            assert r.read(tracklib+0x2eae,'<2B')==(pipeline.events.consecutive,pipeline.events.carried)
            if expected['feedback'] is not None:
                assert r.read(shared+0x1c,'<2B')==(1,expected['feedback'])
                stats['feedback']+=1
            stats['frames']+=1;stats['reports']+=expected['reports'][0]
            pending.clear()
        ret=uc.reg_read(arm.UC_ARM64_REG_LR)
        handle=uc.hook_add(UC_HOOK_CODE,returned,begin=ret,end=ret)
    r.uc.hook_add(UC_HOOK_CODE,prepare,begin=0x5bde50,end=0x5bde50)
    r.uc.hook_add(UC_HOOK_CODE,entry,begin=0x5c1480,end=0x5c1480)
    return stats
