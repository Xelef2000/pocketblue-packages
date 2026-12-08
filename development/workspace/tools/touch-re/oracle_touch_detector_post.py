"""Read-only composed detector postprocessing oracle on saved recordings."""
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_detection_store import DetectionStore
from touch_palm_state import PalmProfile,PalmState
from touch_owned_unmatched import TapContext
from touch_owned_pen_rejection import PenFrame,PenRejectionState
from touch_detector_reports import DetectionReports
from touch_detector_post import DetectorPostFrame,process_detector_post
from oracle_touch_detector_post_profile import read_profile


def install(r):
    stats=dict(calls=0,reports=0,pairs=0)
    def entry(uc,address,size,unused):
        obj,input_ptr=(uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in range(2))
        cfg=r.read(obj+0x16608,'<Q')[0];height,width=r.read(obj+0x16524,'<2H')
        store=DetectionStore();store.records=[bytes(uc.mem_read(obj+0xf3e0+i*0x25c,0x25c)) for i in range(48)]
        store.active,store.allocated=r.read(obj+0x16520,'<2B');blobs=[bytes(uc.mem_read(obj+0xca58+i*0xb0,0xb0)) for i in range(48)]
        palm=PalmState(PalmProfile(bool(r.read(obj+0x16530,'<B')[0]),r.read(obj+0x1652c,'<H')[0],*r.read(obj+0x16528,'<2H'),
            r.read(obj+0x1652e,'<B')[0],(width,height),r.read(cfg+0xe92,'<B')[0],r.read(cfg+0xe7a,'<H')[0],r.read(cfg+0xe98,'<B')[0]))
        palm.first=bytes(uc.mem_read(obj+0xaf80,2808));palm.second=bytes(uc.mem_read(obj+0xba78,2808));palm.active=r.read(obj+0x16580,'<B')[0]
        pen_state=PenRejectionState(*r.read(obj+0x1961c,'<2IhB'))
        pen=PenFrame(r.read(input_ptr+0xb7d8,'<B')[0],r.read(input_ptr+0xb7d0,'<2f'),r.read(input_ptr+0xb7e0,'<H')[0],r.read(input_ptr+0xb7e2,'<B')[0],
            *r.read(input_ptr+0xb7e4,'<2H'),r.read(input_ptr+0xb7dc,'<I')[0],*r.read(input_ptr+0xb7ac,'<3I'),list(r.read(input_ptr+0xb76c,'<16I')))
        region=r.read(obj+0xc588,'<Q')[0]
        frame=DetectorPostFrame(bytes(uc.mem_read(input_ptr,288*156)),bytes(uc.mem_read(obj,288*156)),bytes(uc.mem_read(obj+0xf0fa,256)),
            bytes(uc.mem_read(r.read(obj+0xca28,'<Q')[0],256)),r.read(obj+0x16532,'<H')[0],r.read(obj+0x16534,'<B')[0],
            r.read(obj+0x16535,'<B')[0],r.read(obj+0x19639,'<B')[0],r.read(input_ptr+0xb7cc,'<I')[0],r.read(obj+0xf3de,'<B')[0],pen,
            r.read(region,'<5B') if region else None)
        output=input_ptr+0xaf84;reports=DetectionReports(bytes(uc.mem_read(output,4+48*52)))
        pairs=process_detector_post(store,blobs,reports,profile=read_profile(r,obj),frame=frame,palm=palm,palm_counts=r.read(obj+0x16581,'<2B'),
            pen_state=pen_state,tap_context=TapContext(r.read(obj+0x19638,'<B')[0]))
        assert reports.count<=35,'Composed native report overflow outside audit domain'
        def returned(uc,address,size,unused):
            uc.hook_del(handle)
            for name,ptr,expected in (('reports',output,bytes(reports.data[:4+35*52])),('tracks',obj+0xf3e0,b''.join(store.records)),('labels',obj,frame.labels)):
                actual=bytes(uc.mem_read(ptr,len(expected)))
                assert actual==expected,(name,stats['calls'],[(hex(i),a,b) for i,(a,b) in enumerate(zip(actual,expected)) if a!=b][:12])
            assert r.read(obj+0x16520,'<2B')==(store.active,store.allocated)
            assert r.read(obj+0x1961c,'<2IhB')==(pen_state.total,pen_state.count,pen_state.learned,pen_state.active)
            assert r.read(input_ptr+0xb7ac,'<3I')==(pen.radial_count,pen.border_count,pen.processed_count)
            assert r.read(input_ptr+0xb76c,'<16I')==tuple(pen.histogram)
            for i,pair in enumerate(pairs):assert r.read(obj+0xeb58+i*2,'<2B')==pair
            stats['calls']+=1;stats['reports']+=reports.count;stats['pairs']+=len(pairs)
        ret=uc.reg_read(arm.UC_ARM64_REG_LR);handle=uc.hook_add(UC_HOOK_CODE,returned,begin=ret,end=ret)
    r.uc.hook_add(UC_HOOK_CODE,entry,begin=0x5dacbc,end=0x5dacbc)
    return stats
