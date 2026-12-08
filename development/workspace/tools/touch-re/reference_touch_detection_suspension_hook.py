"""Suspension eligibility/application bridges retaining palm/status callbacks."""
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_detection_suspension import evaluate,apply_policy
from reference_touch_velocity_hook import get_float,put_float


def install_reference_touch_detection_suspension(r):
    stats=dict(visited=0,free=0,exhausted=0,reasons={},actions={},status_calls=0)
    def bridge(uc,address,size,unused):
        def get(i):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def put(i,v):uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
        obj=get(19)
        sp=uc.reg_read(arm.UC_ARM64_REG_SP)
        if address==0x5df394:
            index=get(8)&255
            put(27,index)
            base=obj+index*0x25c
            track=base+0xf3e0
            status=r.read(track+0x3c,'<I')[0]
            stats['visited']+=1
            if status not in (1,2):
                if index>=47:
                    pc=0x5df760;stats['exhausted']+=1
                else:
                    put(22,(get(22)+1)&0xffffffff)
                    pc=0x5df380;stats['free']+=1
            elif status!=1:pc=0x5df380
            else:
                data=bytes(uc.mem_read(track,0x25c))
                cfg=bytes(uc.mem_read(get(23),0xe64))
                frame=r.read(obj+0x16538,'<Q')[0]
                posture=r.read(obj+0x16580,'<B')[0]
                accepted,x,z,reason=evaluate(data,cfg,posture,r.read(frame,'<2f'),r.read(frame+8,'<B')[0])
                stats['reasons'][reason]=stats['reasons'].get(reason,0)+1
                if not accepted:pc=0x5df380
                else:
                    kind_ptr=track+0x78+data[0x259]*0x30
                    put(8,base);put(1,track);put(13,posture);put(20,r.read(track+0x2c,'<H')[0]);put(25,kind_ptr);put(28,r.read(kind_ptr,'<I')[0])
                    put_float(uc,arm.UC_ARM64_REG_S9,x);put_float(uc,arm.UC_ARM64_REG_S10,z)
                    pc=0x5df57c
        else:
            index=get(27)
            track=obj+0xf3e0+index*0x25c
            cfg=r.read(obj+0x16608,'<Q')[0]
            blob=obj+0xca58+r.read(track+0x30,'<H')[0]*0xb0
            kind,delay,reason=apply_policy(get(28),get(20),r.read(track+0x34,'<H')[0],r.read(blob+0x49,'<B')[0],
                r.read(blob+0x4a,'<B')[0],r.read(track+0x257,'<B')[0],r.read(cfg+0xe60,'<B')[0],
                r.read(get(29)+12,'<I')[0],get_float(uc,arm.UC_ARM64_REG_S9),get_float(uc,arm.UC_ARM64_REG_S10))
            if kind is not None:r.write(get(25),'<I',kind)
            stats['actions'][reason]=stats['actions'].get(reason,0)+1
            if delay is None:pc=0x5df590
            else:
                r.write(track+0x41,'<B',delay)
                put(0,obj);put(1,r.read(sp+8,'<Q')[0]);put(2,2)
                stats['status_calls']+=1
                pc=0x5df684 if reason=='direct' else 0x5df724
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x5df394,0x5df5c0):r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
