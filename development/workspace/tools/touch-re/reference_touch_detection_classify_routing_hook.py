"""Classifier traversal and callback routing; native ABI setup/epilogue retained."""
from unicorn import UC_HOOK_CODE, arm64_const as arm


def install_reference_touch_detection_classify_routing(r):
    stats=dict(calls=0,empty=0,visited=0,free=0,exhausted=0,iterations=0,new=0,older=0,
               direct=0,history=0,fallback=0,direct_kept=0,refresh=0,unchanged=0)
    def bridge(uc,address,size,unused):
        def get(i):
            return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def put(i,v):
            uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
        if address==0x5de2c0:
            stats['calls']+=1
            empty=r.read(get(0)+0x16521,'<B')[0]==0
            stats['empty']+=int(empty)
            pc=0x5decf4 if empty else 0x5de2c8
        elif address==0x5de358:
            stats['iterations']+=1
            index=(get(21)+1)&0xffffffff
            put(8,index)
            pc=0x5de36c if (index&255)<r.read(get(26)+1,'<B')[0]+(get(17)&255) else 0x5decf4
        elif address==0x5de36c:
            stats['visited']+=1
            index=get(8)&255
            put(21,index)
            base=get(19)+index*0x25c
            put(8,base)
            status=r.read(base+0xf41c,'<I')[0]
            if status:
                put(9,status)
                pc=0x5de37c
            elif index>46:
                stats['exhausted']+=1
                pc=0x5ded1c
            else:
                stats['free']+=1
                put(17,(get(17)+1)&0xffffffff)
                pc=0x5de358
        elif address==0x5de610:
            new=(get(8)&0xffffffff)==1
            stats['new' if new else 'older']+=1
            put(5,0xf458)
            put(28,0xaf80)
            pc=0x5de620 if new else 0x5de6f4
        elif address==0x5de7ec:
            cfg=get(13)+(get(23)&0xffffffff)*0xc0+(get(3)&0xffffffff)*0x30
            direct=(get(8)&0xffffffff)<=r.read(cfg+0x928,'<B')[0]
            stats['direct' if direct else 'history']+=1
            pc=0x5de804 if direct else 0x5de824
        elif address==0x5de818:
            put(3,get(22)&0xffffffff)
            kept=(get(0)&255)!=0
            stats['direct_kept' if kept else 'fallback']+=1
            pc=0x5de83c if kept else 0x5de824
        else:
            changed=(get(3)&0xffffffff)!=(get(23)&0xffffffff)
            stats['refresh' if changed else 'unchanged']+=1
            pc=0x5dea9c if changed else 0x5deb38
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x5de2c0,0x5de358,0x5de36c,0x5de610,0x5de7ec,0x5de818,0x5dea94):
        r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
