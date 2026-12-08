"""Split-display report gating, gap suppression, and coordinate translation."""
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_coordinate_policy import add,sub,f32


def install_reference_touch_split_report(r):
    stats=dict(calls=0,enabled=0,suppressed=0,reused=0,translated=0)
    def bridge(uc,address,size,unused):
        def reg(n):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(n)))
        def setreg(n,v):uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(n)),v)
        def read(p,fmt):return r.read(p,fmt)[0]
        if address==0x5c6634:
            obj=reg(0);cfg=read(obj+0x26e8,'<Q');axis=read(obj+0x2710,'<I')
            enabled=not read(cfg+0x76,'<B') and read(obj+0x270c,'<I')==2
            enabled=enabled and read(cfg+axis*4,'<I')==read(cfg+axis*4+16,'<I')
            stats['calls']+=1;stats['enabled']+=enabled
            setreg(22,obj);target=0x5c6668 if enabled else 0x5c6750
        elif address==0x5c6684:
            axis=reg(24) if read(reg(22)+0x2710,'<I')==0 else reg(23)
            offset=4 if axis&0xffffffff else 0
            setreg(23,offset);setreg(0,reg(19));setreg(1,0)
            uc.reg_write(arm.UC_ARM64_REG_S0,read(reg(20)+offset,'<I'));target=0x5c66a8
        else:
            obj,track,report,keep=reg(22),reg(19),reg(20),reg(21)
            if reg(0)&1:
                lift=read(report+20,'<B')
                if read(track+0x14c,'<I')==0 or not (lift or read(track+0x188,'<B')):
                    r.write(keep,'<B',0);stats['suppressed']+=1
                else:
                    uc.mem_write(report,bytes(uc.mem_read(track+0x170,24)))
                    if lift:r.write(report+20,'<B',1)
                    stats['reused']+=1
                old=read(track+0x1c4,'<B');r.write(track+0x1c4,'<2B',1,old)
            else:
                cfg=read(obj+0x26e8,'<Q');axis=read(obj+0x2710,'<I')
                gap=read(obj+0x2714,'<f');p=report+reg(23);value=read(p,'<f')
                boundary=add(gap,f32(read(cfg+axis*4+8,'<I')))
                if value>boundary:r.write(p,'<f',sub(value,gap));stats['translated']+=1
                old=read(track+0x1c4,'<B');r.write(track+0x1c4,'<2B',0,old)
                uc.mem_write(track+0x170,bytes(uc.mem_read(report,24)))
            target=0x5c6750
        uc.reg_write(arm.UC_ARM64_REG_PC,target)
    for address in (0x5c6634,0x5c6684,0x5c66ac):r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
