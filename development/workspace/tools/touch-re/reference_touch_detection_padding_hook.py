"""Whole padded COM reconstruction with guarded shared-instance initialization."""
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_detection_padding import padded_center
from touch_classifier_tree import inside_virtual_area


def install_reference_touch_detection_padding(r):
    stats=dict(calls=0,virtual=0,selected=0,padding=0,marked=0,native_fallback=0)
    guard=r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance')
    def bridge(uc,address,size,unused):
        obj,blob,track,heat=(uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in range(4))
        if r.read(obj+0x16534,'<B')[0]==0 and not r.read(guard,'<B')[0]&1:
            stats['native_fallback']+=1
            return
        strengths=r.read(obj+0xc590,'<256f')
        baseline=strengths[r.read(r.read(obj+0xc570,'<Q')[0]+8,'<H')[0]]
        region=r.read(obj+0xc588,'<Q')[0]
        if r.read(obj+0x16534,'<B')[0]==0 and inside_virtual_area(r.read(track,'<2f'),r.read(region,'<5B') if region else None):
            baseline=r.read(obj+0xc858,'<f')[0]
            stats['virtual']+=1
        height,width=r.read(obj+0x16524,'<2H')
        labels,position,counts=padded_center(bytes(uc.mem_read(obj,288*156)),bytes(uc.mem_read(heat,288*156)),
            bytes(uc.mem_read(obj+0xf0fa,256)),strengths,r.read(blob+0x30,'<4H'),(width,height),
            r.read(blob+0x49,'<B')[0],r.read(blob+0x41,'<B')[0],strengths[r.read(blob+0x4c,'<B')[0]],
            r.read(obj+0xc580,'<f')[0],baseline)
        uc.mem_write(obj,labels)
        r.write(track,'<2f',*position)
        stats['calls']+=1
        for key,value in counts.items(): stats[key]+=value
        uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
    r.uc.hook_add(UC_HOOK_CODE,bridge,begin=0x5e28c0,end=0x5e28c0)
    return stats
