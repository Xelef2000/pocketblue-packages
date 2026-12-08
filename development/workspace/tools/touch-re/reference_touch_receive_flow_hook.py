"""Receive-message gates, parser preparation, heat ingestion and error bookkeeping."""
from unicorn import UC_HOOK_CODE,arm64_const as arm


def install_reference_touch_receive_flow(r):
    stats=dict(calls=0,empty=0,prepared=0,received=0,heat=0,errors=0,logging_fallback=0)
    severity=r.symbol('g_EosTraceLoggingSeverity')
    def bridge(uc,address,size,unused):
        def get(i):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def put(i,v):uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
        def read(p,fmt):return r.read(p,fmt)[0]
        if read(severity,'<i')>1:stats['logging_fallback']+=1;return
        obj=get(19)
        if address==0x349dc0:
            stats['calls']+=1
            empty=(not get(20) or not get(22)&0xffffffff) and not get(24)
            pc=0x34b3b4 if empty else 0x34a14c;stats['empty']+=empty
        elif address==0x34a168:
            r.write(obj+12,'<I',0);r.write(obj+0x85b,'<Q',0)
            for off in (0x168f,0x24bf,0x32ef,0x411f,0x4f4f,0x5d7f):r.write(obj+off,'<I',0)
            r.write(read(obj+0x14,'<Q')+0xec9c,'<B',0)
            region=read(uc.reg_read(arm.UC_ARM64_REG_SP)+12,'<I');put(28,region)
            put(0,obj);put(1,get(22)&0xffffffff);put(2,get(20));put(3,region);pc=0x34a1a8;stats['prepared']+=1
        else:
            status=get(0)&0xffffffff;heat=get(24);original=get(23);region=read(obj+0x1c,'<I')
            if not status and heat:
                if region&255>=2:status=0x80000018
                else:
                    current=read(obj+0x14,'<Q');dest=current+0x2164;cols,rows=r.read(obj+0x20,'<2H')
                    if heat!=dest:
                        for row in range(rows):
                            if cols:uc.mem_write(dest+row*288,bytes(uc.mem_read(heat+row*cols,cols)))
                    r.write(read(obj+0x14,'<Q')+0xd0e4,'<B',1);stats['heat']+=1
            if not status:
                if read(original+0xd0e4,'<B')==1:r.write(original+0xd8c1,'<B',1)
                if read(original+0x60,'<B')==1 or read(original+0x64,'<B')==1:r.write(read(obj+0x14,'<Q')+0x81,'<B',1)
            signed=read(obj+0x1c,'<i')
            if signed<2:
                error=read(obj+12,'<I') if status in (0,0x80000017) else status
                if error:r.write(obj+16+region,'<B',error&255)
            if status:
                r.write(obj+8,'<2I',(read(obj+8,'<I')+1)&0xffffffff,status);stats['errors']+=1
            stats['received']+=1;pc=0x34b3b4
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x349dc0,0x34a168,0x34a1ac):r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
