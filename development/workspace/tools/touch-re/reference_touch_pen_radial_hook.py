"""Whole pen radial policy; boolean flips, nonlogging execution."""
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_pen_angle import relative_angle
from touch_pen_radial import sector,contains


def install_reference_touch_pen_radial(r):
    severity=r.symbol('g_EosTraceLoggingSeverity')
    stats=dict(calls=0,disabled=0,unready=0,activated=0,fallback_sector=0,rejected=0,native_fallback=0)
    def bridge(uc,address,size,unused):
        obj,frame,track=(uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_X0,arm.UC_ARM64_REG_X1,arm.UC_ARM64_REG_X2))
        flips=r.read(obj+0x165d8,'<2B')
        if max(flips)>1 or r.read(severity,'<i')[0]>4:stats['native_fallback']+=1;return
        cfg=r.read(obj+0x16608,'<Q')[0];stats['calls']+=1
        angle,valid=r.read(frame+0xb7e4,'<2H')
        ready=angle!=65535 and valid!=0
        if not r.read(cfg+0xe95,'<B')[0]:stats['disabled']+=1
        elif not r.read(obj+0x19626,'<B')[0] and not ready:stats['unready']+=1
        else:
            if not r.read(obj+0x19626,'<B')[0]:r.write(obj+0x19626,'<B',1);stats['activated']+=1
            if not ready:stats['fallback_sector']+=1
            low,high=sector(angle,valid,r.read(frame+0xb7e0,'<H')[0],r.read(frame+0xb7e2,'<B')[0],r.read(cfg+0xe86,'<6h'))
            relative=relative_angle(*r.read(track,'<2f'),*r.read(frame+0xb7d0,'<2f'),*flips,r.read(obj+0x16604,'<B')[0])
            if contains(low,high,relative,r.read(obj+0x19624,'<h')[0],r.read(cfg+0xe97,'<B')[0]):
                r.write(track+0x78+r.read(track+0x259,'<B')[0]*0x30,'<I',1)
                r.write(frame+0xb7ac,'<I',(r.read(frame+0xb7ac,'<I')[0]+1)&0xffffffff)
                stats['rejected']+=1
        uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
    r.uc.hook_add(UC_HOOK_CODE,bridge,begin=0x5e7d7c,end=0x5e7d7c)
    return stats
