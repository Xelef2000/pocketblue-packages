"""Feature blob traversal and rejected-label cleanup."""
from unicorn import UC_HOOK_CODE,arm64_const as arm


def install_reference_touch_feature_routing(r):
    stats=dict(iterations=0,visited=0,skipped=0,exhausted=0,weak=0,pen=0,cleared=0)
    def bridge(uc,address,size,unused):
        def get(i): return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def put(i,v): uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
        obj,blob=get(19),get(21)
        if address==0x5da150:
            index=(get(26)+1)&0xffffffff
            put(26,index);put(21,blob+0xb0);put(28,get(28)+0xb0)
            pc=0x5da168 if (get(22)&0xffffffff)+(get(25)&255)>(index&255) else 0x5da834
            stats['iterations']+=1
        elif address==0x5da168:
            label=r.read(blob+0x41,'<B')[0]
            put(24,label)
            stats['visited']+=1
            if label and r.read(blob+0x40,'<B')[0]&254!=4:
                pc=0x5da194
            elif get(26)&255>46:
                pc=0x5da85c
                stats['exhausted']+=1
            else:
                put(25,(get(25)+1)&0xffffffff)
                pc=0x5da150
                stats['skipped']+=1
        else:
            if address==0x5da1e4:
                r.write(blob+0x4f,'<B',1)
                label=r.read(blob+0x41,'<B')[0]
                parents=bytearray(uc.mem_read(obj+0xf0fb,719))
                for i,value in enumerate(parents):
                    if value==label:
                        parents[i]=0
                        stats['cleared']+=1
                uc.mem_write(obj+0xf0fb,bytes(parents))
                stats['pen']+=1
            else:
                stats['weak']+=1
            r.write(obj+0xf3de,'<B',(r.read(obj+0xf3de,'<B')[0]-1)&255)
            r.write(blob+0x40,'<H',5)
            pc=0x5da150
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x5da150,0x5da168,0x5da138,0x5da1e4):
        r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
