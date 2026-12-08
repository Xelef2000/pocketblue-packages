"""Covariance scan reusing independent peak selection, before saddle merging."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_feature_moments import accumulate
from reference_touch_velocity_hook import get_float,put_float
from reference_touch_peak_detection_hook import calculate as select_peak


def install_reference_touch_feature_moments(r):
    stats=dict(calls=0,cells=0,peaks=0,capacity_rejected=0)
    def bridge(uc,address,size,unused):
        obj,heat,blob=(uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in (19,20,21))
        label=uc.reg_read(arm.UC_ARM64_REG_W24)
        def visit(x,y):
            packed=(uc.reg_read(arm.UC_ARM64_REG_X23)&0xffffffff00000000)|(y<<16)|x
            uc.reg_write(arm.UC_ARM64_REG_X23,packed)
            stats['cells']+=1
            if select_peak(r,obj,heat,packed):
                count=r.read(blob+0x4d,'<B')[0]
                if count<10:
                    r.write(blob+0x50+count*6,'<HHB',x,y,1)
                    r.write(blob+0x4d,'<B',count+1)
                    stats['peaks']+=1
                else:
                    stats['capacity_rejected']+=1
        moments=accumulate(r.read(blob+0x30,'<4H'),label,bytes(uc.mem_read(obj,288*156)),
            bytes(uc.mem_read(obj+0xf0fa,256)),bytes(uc.mem_read(heat,288*156)),r.read(obj+0xc590,'<256f'),
            get_float(uc,arm.UC_ARM64_REG_S12),get_float(uc,arm.UC_ARM64_REG_S9),get_float(uc,arm.UC_ARM64_REG_S11),visit)
        for index,value in zip((13,14,12),moments): put_float(uc,getattr(arm,'UC_ARM64_REG_S'+str(index)),value)
        stats['calls']+=1
        uc.reg_write(arm.UC_ARM64_REG_PC,0x5da368)
    r.uc.hook_add(UC_HOOK_CODE,bridge,begin=0x5da34c,end=0x5da34c)
    return stats
