"""Classifier input gates/adjustments; native transition calls remain in sequence."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_detection_classify_input import eligible, ready, nearby, adjust, strongest


def install_reference_touch_detection_classify_input(r, *, only=None):
    stats=dict(eligibility=0,early_rejected=0,delay=0,delayed=0,proximity=0,pen_adjusted=0,
               initial=0,initial_rejected=0,direct_candidates=0,history_candidates=0,history_adjusted=0)
    def bridge(uc,address,size,unused):
        def get(i):
            return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def put(i,v):
            uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
        obj=get(19)
        track=obj+get(21)*0x25c+0xf3e0
        sp=uc.reg_read(arm.UC_ARM64_REG_SP)
        if address==0x5de450:
            stats['eligibility']+=1
            ok=eligible(r.read(track+0x44,'<B')[0],r.read(track+0x2c,'<H')[0],
                        r.read(obj+0xc590+r.read(track+0x36,'<B')[0]*4,'<f')[0])
            stats['early_rejected']+=int(not ok)
            pc=0x5de4a4 if ok else 0x5de358
        elif address==0x5de4e4:
            stats['delay']+=1
            cfg=r.read(sp+0x38,'<Q')[0]
            put(1,0x25c)
            put(13,cfg)
            ok=ready(r.read(track+0x43,'<B')[0],r.read(track+0x2c,'<H')[0],r.read(cfg+0x8f3,'<B')[0],r.read(track+8,'<f')[0])
            stats['delayed']+=int(not ok)
            pc=0x5de52c if ok else 0x5de33c
        elif address==0x5de52c:
            stats['proximity']+=1
            put(6,0xf41c)
            put(12,0x30)
            put(3,get(28)&0xffffffff)
            frame=r.read(get(26)+0x18,'<Q')[0]
            cfg=r.read(get(26)+0xe8,'<Q')[0]
            position=r.read(r.read(get(29)+8,'<Q')[0],'<2f')
            if r.read(frame+8,'<B')[0] and nearby(r.read(frame,'<2f'),position,r.read(cfg+0xe66,'<H')[0]):
                ptr=track+0x68+get(22)*0x30
                r.write(ptr,'<4f',*adjust(r.read(ptr,'<4f'),r.read(get(13)+0xe28,'<4h')))
                stats['pen_adjusted']+=1
            pc=0x5de5f0
        elif address==0x5de620:
            stats['initial']+=1
            cfg=get(13)
            ok=r.read(track+0x2e,'<H')[0] > r.read(cfg+0x8ee,'<H')[0] and r.read(obj+0xc590+r.read(track+0x36,'<B')[0]*4,'<f')[0] > r.read(cfg+0x8e4,'<f')[0]
            stats['initial_rejected']+=int(not ok)
            pc=0x5de65c if ok else 0x5de85c
        elif address==0x5de65c:
            stats['direct_candidates']+=1
            selected=strongest(r.read(track+8,'<4f'))
            put(0,obj)
            put(1,r.read(get(29)+8,'<Q')[0])
            put(2,r.read(sp+0x28,'<Q')[0])
            put(22,selected)
            put(3,selected)
            pc=0x5de6bc
        else:
            stats['history_candidates']+=1
            ptr=track+0x68+get(22)*0x30
            values=r.read(ptr,'<4f')
            if r.read(track+0x40,'<B')[0]==1 and get(23)<4 and get(23)!=1:
                values=adjust(values,r.read(get(13)+0xe1c,'<4h'))
                r.write(ptr,'<4f',*values)
                stats['history_adjusted']+=1
            put(3,strongest(values))
            pc=0x5de7ec
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x5de450,0x5de4e4,0x5de52c,0x5de620,0x5de65c,0x5de6f4):
        if only is None or address in only:
            r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
