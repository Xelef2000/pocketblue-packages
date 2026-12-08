"""Whole CalculatePeaksCom replacement for finite nonnegative strength tables."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_detection_peak_com import peak_centers


def install_reference_touch_detection_peak_com(r):
    stats=dict(calls=0,active=0,selected=0,ties=0,empty=0)
    def bridge(uc,address,size,unused):
        obj,track,output,heat=(uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in range(4))
        blob=obj+0xca58+r.read(track+0x30,'<H')[0]*0xb0
        peaks=[r.read(blob+0x50+i*6,'<HHB') for i in range(9)]
        bounds=r.read(track+0x24,'<4H')
        result,counts=peak_centers(bytes(uc.mem_read(output,9*8)),peaks,r.read(blob+0x4e,'<B')[0],bounds,
            r.read(blob+0x41,'<B')[0],bytes(uc.mem_read(obj,288*156)),bytes(uc.mem_read(obj+0xf0fa,256)),
            bytes(uc.mem_read(heat,288*156)),r.read(obj+0xc590,'<256f'))
        uc.mem_write(output,result)
        stats['calls']+=1
        for key,value in counts.items():
            stats[key]+=value
        uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
    r.uc.hook_add(UC_HOOK_CODE,bridge,begin=0x5e0ce4,end=0x5e0ce4)
    return stats
