"""Whole report builder with guarded native logging/initialization fallback."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_detection_report import build_report
from touch_detection_palm_map import unsigned_coordinate
from touch_classifier_tree import inside_virtual_area
from touch_geometry import f32


def install_reference_touch_detection_report(r):
    stats=dict(calls=0,split=0,history=0,virtual=0,native_fallback=0)
    guard=r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance')
    def bridge(uc,address,size,unused):
        if not r.read(guard,'<B')[0]&1 or r.read(r.symbol('g_EosTraceLoggingSeverity'),'<i')[0]>4:
            stats['native_fallback']+=1
            return
        def get(i):
            return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        obj,reports,slot,area,position_ptr,strength_index,count_ptr,split=(get(i) for i in range(8))
        slot&=255
        area&=65535
        split&=255
        strength_index&=255
        sp=uc.reg_read(arm.UC_ARM64_REG_SP)
        valid,history,peaks=(r.read(sp+off,'<B')[0] for off in (0,8,16))
        track=obj+0xf3e0+slot*0x25c
        if history!=255:
            index=(r.read(track+0x259,'<B')[0]-history+10)%10
            position_ptr=track+0x60+index*0x30
            area=r.read(position_ptr+0x1c,'<H')[0]
            stats['history']+=1
        position=r.read(position_ptr,'<2f')
        height,width=r.read(obj+0x16524,'<2H')
        row=unsigned_coordinate(f32(position[1]+.5))
        row_value=0
        if row<height:
            row_value=r.read(r.read(obj+0xca28,'<Q')[0]+r.read(obj+0xc98c+row,'<B')[0],'<B')[0]
        region=r.read(obj+0xc588,'<Q')[0]
        inside=inside_virtual_area(position,r.read(region,'<5B') if region else None)
        cfg=r.read(obj+0x16608,'<Q')[0]
        count=r.read(count_ptr,'<B')[0]
        out=reports+count*0x34
        result=build_report(bytes(uc.mem_read(out,0x34)),bytes(uc.mem_read(track,0x25c)),position,
            dimensions=(width,height),strength_index=strength_index,strength=r.read(obj+0xc590+strength_index*4,'<f')[0],
            area=area,split=split,valid=valid,peak_count=peaks,track_index=slot,row_value=row_value,inside=inside,
            observed_count=r.read(obj+0x16532,'<H')[0],delay=r.read(cfg+0xe74,'<H')[0],source=r.read(obj+0xf3de,'<B')[0],
            threshold=r.read(cfg+0xe6c,'<f')[0],alternate_threshold=r.read(cfg+0xe70,'<f')[0],match_threshold=r.read(cfg+12,'<f')[0])
        uc.mem_write(out,result)
        r.write(count_ptr,'<B',(r.read(count_ptr,'<B')[0]+1)&255)
        stats['calls']+=1
        stats['split']+=int(split!=0)
        stats['virtual']+=int(inside)
        uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
    r.uc.hook_add(UC_HOOK_CODE,bridge,begin=0x5e027c,end=0x5e027c)
    return stats
