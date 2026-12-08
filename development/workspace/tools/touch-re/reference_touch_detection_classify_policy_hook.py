"""Classification application and later overrides; callback order retained."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_detection_classify_policy import apply_candidate
from touch_detection_classify_input import nearby


def install_reference_touch_detection_classify_policy(r, *, only=None):
    stats=dict(candidates=0,reasons={},restored=0,overrides=0,pen=0,blob=0,type_checks=0,cleared=0,palm_routes=0)
    def bridge(uc,address,size,unused):
        def get(i):
            return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def put(i,v):
            uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
        obj=get(19)
        track=obj+get(21)*0x25c+0xf3e0
        index=r.read(get(14),'<B')[0]
        type_ptr=track+0x78+index*0x30
        fp=get(29)
        sp=uc.reg_read(arm.UC_ARM64_REG_SP)
        if address==0x5de860:
            cfg=get(13)
            current_cfg=r.read(get(26)+0xe8,'<Q')[0]
            mode=int(not(r.read(current_cfg+0x8d8,'<B')[0] and r.read(get(26),'<B')[0]<=1
                         and r.read(track+0x42,'<B')[0] and r.read(r.read(sp+8,'<Q')[0],'<B')[0]==0))
            age=r.read(r.read(fp-0x30,'<Q')[0],'<H')[0]
            target=get(3)&0xffffffff
            accepted,reason=apply_candidate(get(0),target,get(23)&0xffffffff,
                area=r.read(track+0x2e,'<H')[0],area_range=(r.read(cfg+0xde4+target*2,'<H')[0],r.read(cfg+0xdf4+target*2,'<H')[0]),
                age=age,mode=mode,strength=r.read(obj+0xc590+r.read(track+0x36,'<B')[0]*4,'<f')[0],
                strength_limit=r.read(cfg+0x8e8,'<f')[0],age_limit=r.read(cfg+0x8ec,'<H')[0],
                posture=r.read(get(26)+0x60,'<B')[0],maximum_area=r.read(track+0x254,'<H')[0])
            put(4,0x30)
            stats['candidates']+=1
            stats['reasons'][reason]=stats['reasons'].get(reason,0)+1
            if accepted:
                r.write(type_ptr,'<I',target)
                pc=0x5de9ec
            else:
                if age>1:
                    r.write(type_ptr,'<I',get(23)&0xffffffff)
                    stats['restored']+=1
                put(22,target)
                pc=0x5de9c0
        elif address==0x5de9ec:
            stats['overrides']+=1
            put(17,r.read(fp-0x1c,'<I')[0])
            put(0,0xf410)
            cfg=r.read(get(26)+0xe8,'<Q')[0]
            frame=r.read(get(26)+0x18,'<Q')[0]
            age=r.read(r.read(fp-0x30,'<Q')[0],'<H')[0]
            if r.read(cfg+0xe68,'<B')[0]==1 and r.read(frame+8,'<B')[0] and nearby(r.read(frame,'<2f'),r.read(r.read(fp+8,'<Q')[0],'<2f'),r.read(cfg+0xe66,'<H')[0]) and age<r.read(cfg+0xe64,'<H')[0]:
                r.write(type_ptr,'<I',1)
                stats['pen']+=1
            blob=obj+r.read(fp-0x28,'<Q')[0]*0xb0+0xca58
            if r.read(blob+0x43,'<B')[0]==1:
                r.write(type_ptr,'<I',1)
                stats['blob']+=1
            pc=0x5dea94
        else:
            stats['type_checks']+=1
            kind=r.read(type_ptr,'<I')[0]
            if kind==3 and (r.read(get(26)+0x14,'<B')[0]==1 or
                            (r.read(r.read(sp+0x10,'<Q')[0],'<B')[0] and r.read(get(26)+0x60,'<B')[0]==1)):
                r.write(type_ptr,'<I',4)
                kind=4
                stats['cleared']+=1
            route=kind==1 and r.read(get(26)+0x10,'<B')[0]!=0
            stats['palm_routes']+=int(route)
            pc=0x5deba8 if route else 0x5de358
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x5de860,0x5de9ec,0x5deb38):
        if only is None or address in only:
            r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
