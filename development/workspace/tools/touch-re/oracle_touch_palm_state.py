"""Persistent owned palm state with explicit native classification/pen inputs."""
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_palm_state import PalmProfile,PalmState
from touch_detection_postprocess import DetectionPostprocess
from touch_detection_store import DetectionStore


def install(r):
    states={};stats=dict(decay=0,advance=0,post=0,write=0,cells=0)
    def entry(uc,address,size,unused):
        def reg(i):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        inline=address==0x5deba8
        obj=reg(19) if inline else reg(0)
        cfg=r.read(obj+0x16608,'<Q')[0]
        if obj not in states:
            height,width=r.read(obj+0x16524,'<2H')
            profile=PalmProfile(bool(r.read(obj+0x16530,'<B')[0]),r.read(obj+0x1652c,'<H')[0],
                *r.read(obj+0x16528,'<2H'),r.read(obj+0x1652e,'<B')[0],(width,height),0,
                r.read(cfg+0xe7a,'<H')[0],r.read(cfg+0xe98,'<B')[0])
            state=PalmState(profile);post=DetectionPostprocess()
            # Initial storage is an explicit input, only read once for this object.
            state.first=bytes(uc.mem_read(obj+0xaf80,2808));state.second=bytes(uc.mem_read(obj+0xba78,2808))
            state.map_remaining=r.read(obj+0x1652f,'<B')[0];state.map_previous=r.read(obj+0x16630,'<H')[0]
            state.remaining,state.current,state.previous=r.read(obj+0x1657a,'<3H');state.active=r.read(obj+0x16580,'<B')[0]
            post.state=bytes(uc.mem_read(obj+0x1654a,59));states[obj]=(state,post)
        state,post=states[obj];store=None
        if address==0x5db300:
            state.decay(r.read(reg(1)+0xb6a8,'<H')[0]);kind='decay'
        elif address==0x5db1cc:
            state.advance(r.read(reg(1)+4,'<H')[0],pen=r.read(obj+0x16549,'<B')[0],source=r.read(obj+0x16535,'<B')[0]);kind='advance'
        elif address==0x5dab48:
            store=DetectionStore();store.records=[bytes(uc.mem_read(obj+0xf3e0+i*0x25c,0x25c)) for i in range(48)]
            store.active,store.allocated=r.read(obj+0x16520,'<2B');post.run(store,state);kind='post'
        else:
            blob=obj+0xca58+r.read(reg(29)-0x28,'<Q')[0]*0xb0 if inline else reg(1)
            flag=r.read(obj+0xf3e0+reg(21)*0x25c+0x25a,'<B')[0] if inline else reg(2)
            stats['cells']+=state.write(r.read(blob+0x30,'<4H'),label_at=lambda x,y:r.read(obj+y*288+x,'<B')[0],
                parent_of=lambda label:r.read(obj+0xf0fa+label,'<B')[0],wanted=r.read(blob+0x41,'<B')[0],flag=flag,inline=inline)
            kind='write'
        def returned(uc,address,size,unused):
            uc.hook_del(handle)
            assert bytes(uc.mem_read(obj+0xaf80,2808))==state.first,('first',kind,stats)
            assert bytes(uc.mem_read(obj+0xba78,2808))==state.second,('second',kind,stats)
            assert r.read(obj+0x1652f,'<B')[0]==state.map_remaining,('map_remaining',kind,stats)
            assert r.read(obj+0x16630,'<H')[0]==state.map_previous,('map_previous',kind,stats)
            assert r.read(obj+0x1657a,'<3H')==(state.remaining,state.current,state.previous),('lifetime',kind,stats)
            assert r.read(obj+0x16580,'<B')[0]==state.active,('active',kind,stats)
            if store is not None:
                assert bytes(uc.mem_read(obj+0xf3e0,48*0x25c))==b''.join(store.records)
                assert bytes(uc.mem_read(obj+0x1654a,59))==post.state,('bookkeeping',stats)
                assert r.read(obj+0x16520,'<2B')==(store.active,store.allocated)
            stats[kind]+=1
        ret=0x5de358 if inline else uc.reg_read(arm.UC_ARM64_REG_LR)
        handle=uc.hook_add(UC_HOOK_CODE,returned,begin=ret,end=ret)
    for address in (0x5db300,0x5db1cc,0x5dab48,0x5e7030,0x5deba8):r.uc.hook_add(UC_HOOK_CODE,entry,begin=address,end=address)
    return stats
