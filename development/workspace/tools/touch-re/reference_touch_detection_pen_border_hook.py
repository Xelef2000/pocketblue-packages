"""Whole border rejection helper with caller-supplied geometry and settings."""
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_detection_pen_border import reject


def install_reference_touch_detection_pen_border(r):
    stats=dict(calls=0,enabled=0,rejected=0)
    def bridge(uc,address,size,unused):
        obj,frame,track=(uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_X0,arm.UC_ARM64_REG_X1,arm.UC_ARM64_REG_X2))
        stats['calls']+=1
        if r.read(r.read(obj+0x16608,'<Q')[0]+0xe96,'<B')[0]:
            stats['enabled']+=1
            if reject(*r.read(track,'<2f'),*r.read(obj+0x165d8,'<2B'),*r.read(obj+0x165e4,'<2H'),r.read(obj+0x1960c,'<4f'),r.read(frame+0xb7e0,'<H')[0],r.read(frame+0xb7e2,'<B')[0]):
                r.write(track+0x78+r.read(track+0x259,'<B')[0]*0x30,'<I',1)
                r.write(frame+0xb7b0,'<I',(r.read(frame+0xb7b0,'<I')[0]+1)&0xffffffff)
                stats['rejected']+=1
        uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
    r.uc.hook_add(UC_HOOK_CODE,bridge,begin=0x5e83b8,end=0x5e83b8)
    return stats
