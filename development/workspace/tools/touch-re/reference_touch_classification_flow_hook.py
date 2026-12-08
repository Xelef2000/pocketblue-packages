"""Blob classification traversal and occupied-row mask writes."""
from unicorn import UC_HOOK_CODE,arm64_const as arm


def install_reference_touch_classification_flow(r):
    stats=dict(iterations=0,visited=0,skipped=0,exhausted=0,classified=0,rows=0)
    def bridge(uc,address,size,unused):
        def get(i):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def put(i,v):uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
        if address==0x5da954:
            index=((get(27)&0xffffffff)+1)&0xffffffff
            put(9,index)
            pc=0x5da968 if (get(8)&255)+(get(23)&255)>(index&255) else 0x5da9f4
            stats['iterations']+=1
        else:
            index=get(9)&255
            put(27,index)
            obj=get(19)
            blob=obj+0xca58+index*0xb0
            stats['visited']+=1
            if r.read(blob+0x41,'<B')[0] and r.read(blob+0x40,'<B')[0]&254!=4:
                put(20,blob)
                first,last=r.read(blob+0x32,'<H')[0],r.read(blob+0x36,'<H')[0]
                for row in range(first,last+1):
                    ptr=obj+0xca30+(row>>3)*2
                    r.write(ptr,'<H',r.read(ptr,'<H')[0]|(1<<(row&7)))
                    stats['rows']+=1
                stats['classified']+=1
                pc=0x5da910
            elif index>=47:
                pc=0x5da9fc
                stats['exhausted']+=1
            else:
                put(23,(get(23)+1)&0xffffffff)
                stats['skipped']+=1
                pc=0x5da954
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x5da954,0x5da968):r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
