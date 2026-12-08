"""Tracker preparation/matching input records after native source queries."""
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_geometry import f32


def install_reference_touch_tracking_input(r):
    stats=dict(calls=0,irregular=0,noise=0,empty=0)
    def bridge(uc,address,size,unused):
        def get(i):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def read(p,fmt):return r.read(p,fmt)[0]
        obj,inputs,prepare,matching=get(22),get(20),get(19),get(21)
        current=get(24)&0xffffffff;previous=get(0)&255
        def general():return read(inputs,'<Q')
        irregular=read(inputs+16,'<B')==1
        seconds=f32(f32(read(general()+(8 if irregular else 16),'<I'))*f32(1e-6))
        r.write(matching+2,'<B',current&255);r.write(matching+3,'<B',previous)
        r.write(matching+8,'<Q',get(23));r.write(matching,'<B',current==1);r.write(matching+0x24,'<f',seconds)
        source=read(general()+0x40,'<B');r.write(matching+0x10,'<Q',obj+0x2e6c);r.write(matching+0x28,'<B',source)
        r.write(matching+0x18,'<Q',general()+0x20)
        r.write(matching+0x20,'<B',read(general()+0x1f,'<B'));r.write(matching+0x2b,'<B',read(inputs+18,'<B'))
        r.write(matching+0x2c,'<H',read(general()+4,'<H'));r.write(matching+1,'<B',read(general()+6,'<B'))
        count=read(obj+0x2ea8,'<B');source=general()+0x20
        for i in range(count):
            if read(source+i*2,'<H')>=read(obj+0x2eaa,'<H'):
                r.write(prepare+0x1a,'<B',1);stats['noise']+=1;break
        r.write(prepare+0x1b,'<B',read(source,'<H')>=read(obj+0x2eac,'<H'))
        last=read(source+read(obj+0x2ea8,'<B')*2-2,'<H');threshold=read(obj+0x2eac,'<H')
        r.write(prepare+0x18,'<B',current==1);r.write(prepare+0x1c,'<B',last>=threshold)
        source=read(general()+0x41,'<B');r.write(prepare+0x14,'<f',seconds);r.write(prepare+0x19,'<B',source)
        r.write(prepare+16,'<B',read(inputs+17,'<B'));r.write(prepare+8,'<Q',read(inputs+8,'<Q'))
        r.write(prepare+0x1a,'<B',read(general()+0x42,'<B'))
        source=general();r.write(prepare+0x1d,'<H',0);r.write(prepare,'<Q',source+0x20)
        uc.reg_write(arm.UC_ARM64_REG_X25,read(uc.reg_read(arm.UC_ARM64_REG_SP)+16,'<Q'))
        uc.reg_write(arm.UC_ARM64_REG_PC,0x5c17b4)
        stats['calls']+=1;stats['irregular']+=irregular;stats['empty']+=count==0
    r.uc.hook_add(UC_HOOK_CODE,bridge,begin=0x5c1664,end=0x5c1664)
    return stats
