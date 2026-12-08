"""Synthetic virtual-contact heat patch; preserves bounded edge clipping."""
from unicorn import UC_HOOK_CODE,arm64_const as arm


def install_reference_touch_virtual_heat(r):
    shared=r.symbol('_ZZN25TouchProcessingSharedData8InstanceEvE8instance')
    guard=r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance')
    stats=dict(calls=0,patched=0,cells=0,native_fallback=0)
    def bridge(uc,address,size,unused):
        if not r.read(guard,'<B')[0]&1:stats['native_fallback']+=1;return
        frame=uc.reg_read(arm.UC_ARM64_REG_X1);stats['calls']+=1
        if r.read(shared,'<B')[0] and r.read(frame+0xaf80,'<B')[0]:
            cx,cy=r.read(shared+0x2b,'<2B');stats['patched']+=1
            for y in range(cy-1,cy+3):
                for x in range(cx-1,cx+3):
                    if 0<=y<=156 and 0<=x<=288:
                        value=190 if y<cy or x<cx else 170 if y>cy+1 or x>cx+1 else 100
                        r.write(frame+y*288+x,'<B',value);stats['cells']+=1
        uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
    r.uc.hook_add(UC_HOOK_CODE,bridge,begin=0x5d0b68,end=0x5d0b68)
    return stats
