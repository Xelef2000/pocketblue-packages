"""CCL initialization, callback routing and error gates."""
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_ccl_policy import select_threshold,error_policy


def install_reference_touch_ccl_policy(r):
    stats=dict(calls=0,levels={},scan_errors=0,merge_errors=0,applied=0,pixel_errors=0,label_errors=0)
    def bridge(uc,address,size,unused):
        def get(i): return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def put(i,v): uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
        obj=get(19)
        sp=uc.reg_read(arm.UC_ARM64_REG_SP)
        if address==0x5d9ed4:
            cfg=get(9)
            count=r.read(cfg+0x10,'<I')[0]
            levels=[(r.read(cfg+0x14+i*8,'<f')[0],r.read(cfg+0x18+i*8,'<I')[0]) for i in range(count)]
            value=select_threshold(r.read(obj+0x16532,'<H')[0],levels,*r.read(cfg,'<2f'))
            r.write(obj+0xc578,'<f',value)
            previous=r.read(obj+0xf3de,'<B')[0]
            r.write(obj+0xf0f8,'<H',0)
            r.write(obj+0xf3dc,'<HBB',0,0,previous)
            uc.mem_write(obj+0xf0fa,bytes(0x2d1));uc.mem_write(obj+0xca58,bytes(0x2100))
            inp=sp+8
            uc.mem_write(inp,bytes(0x50))
            r.write(inp,'<5Q',get(20),obj,obj+0xeb58,obj+0xf0fa,obj+0xca58)
            r.write(inp+0x28,'<f',value)
            height,width=r.read(obj+0x16524,'<2H')
            r.write(inp+0x34,'<4H',0,0,(width-1)&65535,(height-1)&65535)
            r.write(inp+0x3c,'<HH',65535,720)
            r.write(inp+0x46,'<H',288)
            r.write(inp+0x4b,'<BB',48,1)
            put(0,obj);put(1,inp);put(21,obj+0xf0fa);put(22,obj+0xca58)
            pc=0x5d9fe0
            stats['calls']+=1;stats['levels'][count]=stats['levels'].get(count,0)+1
        elif address in (0x5d9fe4,0x5d9ff8):
            result=get(0)&0xffffffff
            put(21,result)
            if result:
                stats['scan_errors' if address==0x5d9fe4 else 'merge_errors']+=1
                pc=0x5da018
            elif address==0x5d9fe4:pc=0x5d9fec
            else:
                r.write(obj+0xf3de,'<B',r.read(sp+0x51,'<B')[0])
                r.write(obj+0xf3dc,'<H',r.read(sp+0x4a,'<H')[0])
                r.write(obj+0xf0f8,'<H',r.read(sp+0x48,'<H')[0])
                stats['applied']+=1
                pc=0x5da018
        else:
            cfg=r.read(obj+0x16608,'<Q')[0]
            error,failed=error_policy(r.read(obj+0xf3dc,'<H')[0],r.read(cfg+0xb6,'<H')[0],
                r.read(sp+0x44,'<h')[0],r.read(sp+0x53,'<B')[0])
            if error is None:pc=0x5da068
            else:
                r.write(obj+0x19628,'<i',error)
                if failed:put(21,0xffffffff)
                stats['pixel_errors' if failed else 'label_errors']+=1
                pc=0x5da054
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x5d9ed4,0x5d9fe4,0x5d9ff8,0x5da018):r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
