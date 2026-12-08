"""Track-array frame flags and linear preparation predictions."""
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_coordinate_policy import add,mul


def install_reference_touch_tracking_flags(r):
    stats=dict(calls=0,tracks=0,predicted=0,high_noise=0)
    def bridge(uc,address,size,unused):
        obj,prepare=(uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_X0,arm.UC_ARM64_REG_X1))
        def read(p,fmt):return r.read(p,fmt)[0]
        r.write(obj+0x11,'<B',0);r.write(obj+0x14,'<I',read(prepare+0x14,'<I'))
        r.write(obj+0x2708,'<B',read(prepare+0x1c,'<B'));old=read(obj+0x2719,'<B')
        r.write(obj+0x2709,'<B',read(prepare+0x1b,'<B'))
        keep=old==1 and (read(prepare+0x1d,'<B')==1 or read(prepare+16,'<B')==1)
        r.write(obj+0x2719,'<B',1 if keep else read(obj+0x2718,'<B'))
        r.write(obj+0x2718,'<B',read(prepare+0x1e,'<B'))
        track=read(obj,'<Q')
        while track:
            status=read(track+0xd4,'<I');old=read(track+0x105,'<B')
            r.write(track+0x108,'<B',0);r.write(track+0x105,'<B',255);r.write(track+0x106,'<B',old)
            if status in (2,3) and not read(prepare+0x1d,'<B'):
                source=track+(0x18 if status==2 else 0x20)
                vx,vy=r.read(track+0x58,'<2f')
                r.write(track+0x20,'<f',add(read(source,'<f'),mul(vx,read(prepare+0x14,'<f'))))
                r.write(track+0x24,'<f',add(read(source+4,'<f'),mul(vy,read(prepare+0x14,'<f'))))
                stats['predicted']+=1
            stats['tracks']+=1;track=read(track+0x190,'<Q')
        noise=read(prepare+0x1a,'<B');single=read(obj+16,'<B')==1
        r.write(obj+0x18,'<B',0)
        enough=single and read(obj+0x90,'<f')>=read(read(obj+0x2700,'<Q')+4,'<f')
        r.write(obj+0x19,'<B',enough)
        if enough and noise==1:r.write(obj+0x18,'<B',1);stats['high_noise']+=1
        stats['calls']+=1
        uc.reg_write(arm.UC_ARM64_REG_X0,noise)
        uc.reg_write(arm.UC_ARM64_REG_PC,0xc2a090)
    r.uc.hook_add(UC_HOOK_CODE,bridge,begin=0x5c5714,end=0x5c5714)
    return stats
