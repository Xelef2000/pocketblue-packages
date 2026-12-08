"""Gap inclusion and velocity-triggered crossing state."""
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_coordinate_policy import f32,mul


def install_reference_touch_gap_policy(r):
    stats=dict(updates=0,queries=0,crossing=0,mapped=0)
    def bridge(uc,address,size,unused):
        track=uc.reg_read(arm.UC_ARM64_REG_X0)
        def read(p,fmt):return r.read(p,fmt)[0]
        mode=read(track+0x198,'<I')
        if address==0x5c72c4:
            current=read(track+0x1c2,'<B')
            if mode==2:
                axis=read(track+0x1c8,'<I');cfg=read(track+0x1a0,'<Q')
                edge=read(cfg+axis*4+8,'<I');width=read(track+0x1c6,'<H')
                value=mul(read(track+0x38+axis*4,'<f'),100.)
                current=f32((edge-400)&0xffffffff)<=value<f32((edge+width+400)&0xffffffff)
                r.write(track+0x1c3,'<B',read(track+0x1c2,'<B'));r.write(track+0x1c2,'<B',current)
            if current and not read(track+0x1c3,'<B') and abs(read(track+0x58+read(track+0x1c8,'<I')*4,'<f'))>10.:
                r.write(track+0x188,'<B',1);stats['crossing']+=1
            elif read(track+0x1c5,'<B') and not read(track+0x1c4,'<B'):r.write(track+0x188,'<B',0)
            stats['updates']+=1
        else:
            result=False
            if mode==2:
                import struct
                value=struct.unpack('<f',struct.pack('<I',uc.reg_read(arm.UC_ARM64_REG_S0)))[0]
                axis=read(track+0x1c8,'<I');cfg=read(track+0x1a0,'<Q')
                edge=read(cfg+axis*4+8,'<I');margin=uc.reg_read(arm.UC_ARM64_REG_X1)&65535
                result=f32((edge-margin)&0xffffffff)<=value<f32((edge+margin+read(track+0x1c6,'<H'))&0xffffffff)
            uc.reg_write(arm.UC_ARM64_REG_X0,int(result));stats['queries']+=1;stats['mapped']+=result
        uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
    for address in (0x5c72c4,0x5c7388):r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
