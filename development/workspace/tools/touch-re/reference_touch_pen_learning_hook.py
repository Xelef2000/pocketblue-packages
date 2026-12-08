"""Pen angle accumulation; boolean flip flags and nonlogging execution."""
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_pen_angle import relative_angle
from touch_detection_pen_flow import signed16


def install_reference_touch_pen_learning(r):
    severity=r.symbol('g_EosTraceLoggingSeverity')
    stats=dict(calls=0,accumulated=0,learned=0,native_fallback=0)
    def bridge(uc,address,size,unused):
        obj,frame,track=(uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_X0,arm.UC_ARM64_REG_X1,arm.UC_ARM64_REG_X2))
        flips=r.read(obj+0x165d8,'<2B')
        if max(flips)>1 or r.read(severity,'<i')[0]>3:
            stats['native_fallback']+=1;return
        angle=relative_angle(*r.read(track,'<2f'),*r.read(frame+0xb7d0,'<2f'),*flips,r.read(obj+0x16604,'<B')[0])
        if r.read(track+0x2e,'<H')[0]>15:
            total,count=r.read(obj+0x1961c,'<2I')
            total=(total+r.read(frame+0xb7e4,'<H')[0]//100-signed16(angle))&0xffffffff
            count=(count+1)&0xffffffff
            r.write(obj+0x1961c,'<2I',total,count);stats['accumulated']+=1
            if count==700:
                signed=total if total<0x80000000 else total-0x100000000
                average=(abs(signed)//700)*(-1 if signed<0 else 1)
                r.write(obj+0x19624,'<H',average&65535);r.write(obj+0x1961c,'<Q',0);stats['learned']+=1
        stats['calls']+=1
        uc.reg_write(arm.UC_ARM64_REG_X0,angle&0xffffffff)
        uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
    r.uc.hook_add(UC_HOOK_CODE,bridge,begin=0x5e84cc,end=0x5e84cc)
    return stats
