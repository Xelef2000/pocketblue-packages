"""Noise-based weak-report rejection for valid threshold/row-map backing."""
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_geometry import f32
from touch_detection_palm_map import unsigned_coordinate


def install_reference_touch_weak_reports(r):
    severity=r.symbol('g_EosTraceLoggingSeverity')
    stats=dict(calls=0,skipped=0,weak=0,threshold=0,row_map=0,rejected=0,native_fallback=0)
    def bridge(uc,address,size,unused):
        obj,prepare=(uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_X0,arm.UC_ARM64_REG_X1))
        if r.read(severity,'<i')[0]>4:stats['native_fallback']+=1;return
        if r.read(prepare+24,'<B')[0]==1 or not r.read(obj+0x3a,'<B')[0]:stats['skipped']+=1
        else:
            cfg=r.read(obj+0x50,'<Q')[0]
            kind=r.read(cfg,'<B')[0];count=r.read(cfg+0x110,'<I')[0]
            if kind in (0,2) and not 1<=count<=256:stats['native_fallback']+=1;return
            reports=r.read(obj,'<Q')[0];thresholds=r.read(obj+8,'<Q')[0];noise=r.read(prepare,'<Q')[0]
            for index in range(r.read(obj+0x3a,'<B')[0]):
                report=reports+index*0x34
                if r.read(report+0x29,'<B')[0]:continue
                stats['weak']+=1
                if kind in (0,2):
                    y=r.read(report+4,'<f')[0];band=0
                    while band<count-1 and not r.read(thresholds+band*4,'<f')[0]<y:band+=1
                    stats['threshold']+=1
                else:
                    row=unsigned_coordinate(f32(r.read(report+12,'<f')[0]+.5))
                    band=r.read(cfg+0x1e4+row,'<B')[0];stats['row_map']+=1
                if r.read(obj+0x38,'<H')[0]<r.read(noise+band*2,'<H')[0]:
                    r.write(report+0x2d,'<B',0);stats['rejected']+=1
        stats['calls']+=1
        uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
    r.uc.hook_add(UC_HOOK_CODE,bridge,begin=0x5b9c0c,end=0x5b9c0c)
    return stats
