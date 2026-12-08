"""Standalone and classifier-inline palm-map writes."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_detection_palm_write import cells


def install_reference_touch_detection_palm_write(r):
    stats=dict(leaf=0,inline=0,disabled=0,writes=0)
    def bridge(uc,address,size,unused):
        def get(i):
            return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        if address==0x5e7030:
            obj,blob=get(0),get(1)
            stats['leaf']+=1
            pc=uc.reg_read(arm.UC_ARM64_REG_LR)
            flag=get(2)&1
            enabled=r.read(obj+0x16530,'<B')[0]
        else:
            obj=get(19)
            blob=obj+0xca58+r.read(get(29)-0x28,'<Q')[0]*0xb0
            flag=r.read(obj+0xf3e0+get(21)*0x25c+0x25a,'<B')[0]
            pc=0x5de358
            enabled=True
            stats['inline']+=1
        if enabled:
            decay=(r.read(obj+0x1652c,'<H')[0]//10)&255
            r.write(obj+0x1652f,'<B',decay)
            for cell in cells(r.read(blob+0x30,'<4H'),r.read(obj+0x1652e,'<B')[0],
                              lambda x,y:r.read(obj+y*288+x,'<B')[0],
                              lambda label:r.read(obj+0xf0fa+label,'<B')[0],r.read(blob+0x41,'<B')[0]):
                r.write(obj+0xaf80+cell,'<B',decay)
                r.write(obj+0xba78+cell,'<B',flag)
                stats['writes']+=1
        else:
            stats['disabled']+=1
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x5e7030,0x5deba8):
        r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
