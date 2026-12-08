"""Tracker sequence-gap closure and irregular timing; history uses lifecycle hook."""
from unicorn import UC_HOOK_CODE,arm64_const as arm


def install_reference_touch_tracking_events(r):
    stats=dict(close=0,forced=0,prepare=0,carried=0,gaps=0)
    def bridge(uc,address,size,unused):
        def get(i):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def read(p,fmt):return r.read(p,fmt)[0]
        if address==0x5c18c0:
            pointer=get(21)+0x2e68;current=get(19)&65535;previous=read(pointer,'<H')
            gap=current-previous+(65535 if current<previous else 0)
            uc.reg_write(arm.UC_ARM64_REG_X21,pointer)
            forced=gap>=10
            if forced:uc.reg_write(arm.UC_ARM64_REG_X0,get(20))
            pc=0x5c18ec if forced else 0x5c18f0
            stats['close']+=1;stats['forced']+=forced
        elif address==0x5c1918:
            obj,frame,inputs=get(0),get(1),get(2)
            sequence=read(frame+0xb6a8,'<H');gap=(sequence-read(obj+0x2eb0,'<I'))&0xffffffff
            timing=read(frame+0xb6b4,'<I')
            if read(frame+0xb6b1,'<B')==1 and read(frame+0xb6ac,'<I'):
                r.write(inputs+16,'<B',1);timing+=read(frame+0xb6ac,'<I');stats['carried']+=1
            if gap==2:
                timing+=10000;r.write(inputs+16,'<B',1);r.write(frame+0xb6b0,'<B',0x34);stats['gaps']+=1
            sequence=read(frame+0xb6a8,'<H');r.write(frame+0xb6ac,'<I',timing&0xffffffff);r.write(obj+0x2eb0,'<I',sequence)
            stats['prepare']+=1;pc=uc.reg_read(arm.UC_ARM64_REG_LR)
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x5c18c0,0x5c1918):r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
