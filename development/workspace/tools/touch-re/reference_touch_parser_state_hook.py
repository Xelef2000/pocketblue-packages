"""Touch parser cycle reset, output flags, cycle header and auxiliary fields."""
from unicorn import UC_HOOK_CODE,arm64_const as arm


def install_reference_touch_parser_state(r):
    stats=dict(cleared=0,full_reset=0,output=0,headers=0,topology=0,noise=0,rejected_noise=0,logging_fallback=0)
    severity=r.symbol('g_EosTraceLoggingSeverity')
    def bridge(uc,address,size,unused):
        obj=uc.reg_read(arm.UC_ARM64_REG_X0);source=uc.reg_read(arm.UC_ARM64_REG_X1)
        def read(p,fmt):return r.read(p,fmt)[0]
        info=read(obj+0x14,'<Q');result=None
        if address==0x34f194:
            for off in (0xd8c1,0x81,0x82,0x83,0xd0e4,0xec,0xd80f,0xd815,0xd8c0):r.write(info+off,'<B',0)
            r.write(info+0xd84b+read(obj+0x1c,'<I'),'<B',0);r.write(info+0xd818,'<I',10000)
            uc.mem_write(info+0xd8d0,bytes(0x60))
            if not read(obj+0x48,'<B'):uc.mem_write(info,bytes(0x81));stats['full_reset']+=1
            else:
                for off in (2,0x70,0,0x50,0x51,0x56,0x64,7):r.write(info+off,'<B',0)
            stats['cleared']+=1
        elif address==0x34f14c:
            if read(source+0xd0e4,'<B')==1:r.write(source+0xd8c1,'<B',1)
            if read(source+0x60,'<B')==1 or read(source+0x64,'<B')==1:r.write(info+0x81,'<B',1)
            stats['output']+=1
        elif address==0x3509f0:
            r.write(info+0xd808,'<I',read(source+8,'<I'));r.write(info+0xd80c,'<H',read(source+6,'<H'))
            r.write(info+0xd80f,'<B',1);r.write(info+0xd80e,'<B',read(source+5,'<B'));stats['headers']+=1;result=0
        elif address==0x33d8b8:
            uc.mem_write(info+0x88,bytes(uc.mem_read(source+4,8)))
            if read(info+0x8f,'<B')>2:r.write(info+0x8f,'<B',0)
            stats['topology']+=1;result=0
        else:
            count=read(source+4,'<B')
            if count>16:
                if read(severity,'<i')>3:stats['logging_fallback']+=1;return
                result=0x8000000f;stats['rejected_noise']+=1
            else:
                r.write(info+0xd827,'<B',count)
                for i in range(count):r.write(info+0xd828+i*2,'<H',read(source+8+i*4,'<H'))
                r.write(obj+0x41+read(obj+0x1c,'<I'),'<B',read(source+5,'<B'));stats['noise']+=1;result=0
        if result is not None:uc.reg_write(arm.UC_ARM64_REG_X0,result)
        uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
    for address in (0x34f194,0x34f14c,0x3509f0,0x33d8b8,0x33d8dc):r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
