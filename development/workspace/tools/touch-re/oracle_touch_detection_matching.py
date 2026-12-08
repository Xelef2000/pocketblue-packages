"""Read-only whole detector matching comparison with explicit native entry state."""
from collections import Counter
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_detection_store import DetectionStore,OtfcContext
from touch_detection_matching import MatchingProfile,match_detections


def install(r):
    stats=dict(calls=0,actions=Counter())
    def entry(uc,address,size,unused):
        obj=uc.reg_read(arm.UC_ARM64_REG_X0)
        cfg=r.read(obj+0x16608,'<Q')[0];policy=r.read(obj+0x16610,'<Q')[0]
        radius=r.read(obj+0x19600,'<Q')[0];frame=r.read(obj+0x16538,'<Q')[0]
        store=DetectionStore();store.records=[bytes(uc.mem_read(obj+0xf3e0+i*0x25c,0x25c)) for i in range(48)]
        store.active,store.allocated=r.read(obj+0x16520,'<2B')
        count,previous=r.read(obj+0xf3de,'<2B');blobs=[];eligible=0
        for i in range(48):
            if eligible==count:break
            b=bytes(uc.mem_read(obj+0xca58+i*0xb0,0xb0));blobs.append(b)
            eligible+=bool(b[0x41]) and b[0x40]&254!=4
        assert eligible==count
        otfc=OtfcContext(bool(r.read(policy+10,'<H')[0]),r.read(policy,'<f')[0],r.read(policy+13,'<B')[0],
            r.read(policy+14,'<2B'),r.read(obj+0x1662d,'<B')[0],r.read(obj+0x16620,'<4H'),r.read(obj+0x1662a,'<3B'))
        profile=MatchingProfile(r.read(obj+0x165d0,'<2f'),int(r.read(obj+0x19608,'<f')[0])&65535,
            *r.read(cfg+0x8dc,'<2f'),r.read(cfg+12,'<f')[0],r.read(radius,'<f')[0],r.read(obj+0xc590,'<256f'))
        actions=match_detections(store,blobs,profile=profile,previous_count=previous,frame_flags=r.read(frame+8,'<B')[0],otfc=otfc)
        def returned(uc,address,size,unused):
            uc.hook_del(handle)
            actual=bytes(uc.mem_read(obj+0xf3e0,48*0x25c));expected=b''.join(store.records)
            assert actual==expected,('records',stats['calls'],[(i//0x25c,hex(i%0x25c),a,b) for i,(a,b) in enumerate(zip(actual,expected)) if a!=b][:12])
            assert r.read(obj+0x16520,'<2B')==(store.active,store.allocated)
            assert r.read(obj+0x16620,'<4H')==otfc.aggregate
            assert r.read(obj+0x1662a,'<3B')==otfc.allowed
            stats['calls']+=1;stats['actions'].update(a[0] for a in actions)
        ret=uc.reg_read(arm.UC_ARM64_REG_LR)
        handle=uc.hook_add(UC_HOOK_CODE,returned,begin=ret,end=ret)
    r.uc.hook_add(UC_HOOK_CODE,entry,begin=0x5dde40,end=0x5dde40)
    return stats
