"""Auxiliary-section dispatch gates, presence flags and bounded iteration policy."""
from unicorn import UC_HOOK_CODE,arm64_const as arm


def install_reference_touch_section_dispatch(r):
    stats=dict(sections=0,unknown=0,empty_error=0,callbacks=0,limit_error=0,cleanup=0,logging_fallback=0)
    severity=r.symbol('g_EosTraceLoggingSeverity')
    def bridge(uc,address,size,unused):
        def get(i):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def put(i,v):uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
        def read(p,fmt):return r.read(p,fmt)[0]
        if read(severity,'<i')>1:stats['logging_fallback']+=1;return
        obj,section=get(19),get(20)
        if address==0x34cf88:
            if get(22)&0xffffffff>=get(21)&0xffffffff:put(28,0);pc=0x34e4a0
            else:
                kind=read(section,'<B');stats['sections']+=1
                if kind>128:put(28,0);pc=0x34da34;stats['unknown']+=1
                elif kind==0 and read(section+2,'<H')==0:put(28,0x8000000c);pc=0x34da34;stats['empty_error']+=1
                else:put(8,kind);pc=0x34d86c
        elif address==0x34d890:
            put(28,get(0)&0xffffffff);r.write(read(obj+0x14,'<Q')+read(section,'<B'),'<B',1)
            stats['callbacks']+=1;pc=0x34da34
        elif address==0x34da34:
            length=read(section+2,'<H');put(20,section+length+4)
            if get(26)&0xffffffff==100:put(28,0x80000015);pc=0x34e464;stats['limit_error']+=1
            else:
                put(26,(get(26)+1)&0xffffffff);put(22,(get(22)+length+4)&0xffffffff)
                pc=0x34cf88 if not get(28)&0xffffffff else 0x34e464
        else:
            r.write(obj+12,'<I',0);r.write(obj+0x85b,'<Q',0)
            for off in (0x168f,0x24bf,0x32ef,0x411f,0x4f4f,0x5d7f):r.write(obj+off,'<I',0)
            r.write(read(obj+0x14,'<Q')+0xec9c,'<B',0);stats['cleanup']+=1;pc=0x34e4a0
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x34cf88,0x34d890,0x34da34,0x34e46c):r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
