"""Heat-plane copying, noise/flag merging and paired-frame eligibility."""
from unicorn import UC_HOOK_CODE,arm64_const as arm


def install_reference_touch_heat_stitch(r):
    stats=dict(valid_checks=0,valid=0,logging_fallback=0,vertical=0,horizontal=0,rows=0,merged=0,noise_values=0)
    severity=r.symbol('g_EosTraceLoggingSeverity')
    def bridge(uc,address,size,unused):
        def get(i):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def read(p,fmt):return r.read(p,fmt)[0]
        if address==0x350b00:
            if read(severity,'<i')>1:stats['logging_fallback']+=1;return
            obj,info=get(0),get(1);stats['valid_checks']+=1
            ready=all(read(info+offset,'<B') for offset in (0,0xecec,0xd0e4,0x1bdd0))
            valid=ready and read(info+0xd80c,'<H')==read(info+0x1c4f8,'<H')
            if valid:r.write(obj+0x6bbf,'<I',read(info+0xd80c,'<H'));stats['valid']+=1
            uc.reg_write(arm.UC_ARM64_REG_X0,int(valid));pc=uc.reg_read(arm.UC_ARM64_REG_LR)
        elif address in (0x35195c,0x3519ac):
            vertical=address==0x35195c;info=get(19);rows=get(21);dimension=get(22)
            source=info+(get(23)&0xffffffff)*0xecec+0x2164
            dest=info+(get(20)&0xffffffff)*0xecec+0x2164+(rows*288 if vertical else dimension)
            length=dimension if vertical else rows
            for row in range(rows):uc.mem_write(dest+row*288,bytes(uc.mem_read(source+row*288,length)))
            stats['vertical' if vertical else 'horizontal']+=1;stats['rows']+=rows;pc=0x3519f4
        else:
            info=get(19);selected=get(20)&0xffffffff;dest=info+selected*0xecec;stats['merged']+=1
            for source in (info,info+0xecec):
                if read(source+4,'<B')==1:
                    count=read(dest+0xd827,'<B')
                    for i in range(count):
                        p=dest+0xd828+i*2;r.write(p,'<H',max(read(p,'<H'),read(source+0xd828+i*2,'<H')))
                    stats['noise_values']+=count
                if read(source+7,'<B')==1:
                    for off in (0xd849,0xd84a):r.write(dest+off,'<B',read(dest+off,'<B')|read(source+off,'<B'))
            uc.reg_write(arm.UC_ARM64_REG_X0,selected);pc=0x351c30
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x350b00,0x35195c,0x3519ac,0x3519f4):r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
