"""Whole close-report grouping for terminating native pair counts."""
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_close_blobs import mark_close


def install_reference_touch_close_blobs(r):
    stats=dict(calls=0,pairs=0,native_fallback=0)
    def bridge(uc,address,size,unused):
        obj,reports=(uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_X0,arm.UC_ARM64_REG_X1))
        count=r.read(reports,'<B')[0]
        limit=r.read(r.read(obj+0xc570,'<Q')[0],'<f')[0] if count else 0.
        updated,pairs,tracks=mark_close(bytes(uc.mem_read(reports+4,count*0x34)),count,limit)
        if updated is None:
            stats['native_fallback']+=1
            return
        if updated:uc.mem_write(reports+4,updated)
        for i,pair in enumerate(pairs):r.write(obj+0xeb58+i*2,'<2B',*pair)
        for track in tracks:r.write(obj+0xf3e0+track*0x25c+0x40,'<B',1)
        stats['calls']+=1;stats['pairs']+=len(pairs)
        uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
    r.uc.hook_add(UC_HOOK_CODE,bridge,begin=0x5e00a8,end=0x5e00a8)
    return stats
