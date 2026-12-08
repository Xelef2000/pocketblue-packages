"""Host packet formatting around the native per-device X-offset callback."""
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_host_report import pack_host_contact


def install_reference_touch_host_packet(r):
    stats=dict(prepared=0,packed=0,special_angle=0)
    def bridge(uc,address,size,unused):
        def get(i):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def put(i,v):uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
        def read(p,fmt):return r.read(p,fmt)[0]
        source=get(19)-16;dest=get(20)-13
        if address==0x2d9fe4:
            r.write(dest+2,'<H',read(source+8,'<H'));r.write(dest+4,'<B',read(source+10,'<B'))
            put(25,read(source+12,'<I'));put(0,read(uc.reg_read(arm.UC_ARM64_REG_SP)+0x110,'<Q'));put(1,get(21))
            pc=0x2da000;stats['prepared']+=1
        else:
            identifier=read(dest+2,'<H')
            packet=pack_host_contact(identifier,read(dest+4,'<B'),get(25)&0xffffffff,*r.read(source+16,'<3I'),read(source+28,'<H'),read(get(21),'<Q'),get(0)&0xffffffff)
            uc.mem_write(dest+5,packet[5:]);pc=0x2da054
            # Preserve native logging decision; the formatting code normally loads severity here.
            put(8,read(r.symbol('g_EosTraceLoggingSeverity'),'<I'))
            stats['packed']+=1;stats['special_angle']+=identifier==254
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x2d9fe4,0x2da004):r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
