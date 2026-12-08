"""Firmware blob report decoding and border/size metadata."""
from unicorn import UC_HOOK_CODE,arm64_const as arm


def install_reference_touch_firmware_blobs(r):
    stats=dict(calls=0,decoded=0,ignored=0,border=0,fallback=0)
    def bridge(uc,address,size,unused):
        obj,source=(uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_X0,arm.UC_ARM64_REG_X1))
        def read(p,fmt):return r.read(p,fmt)[0]
        count=read(source+4,'<B');info=read(obj+0x14,'<Q');topology=read(info+0xd930,'<I')
        if count>20 or topology>2:stats['fallback']+=1;return
        width,height=r.read(obj+topology*4+0x20,'<2H');out=0;r.write(info+0xd0e9,'<B',0)
        for index in range(count):
            p=source+16+index*20;kind=read(p+4,'<B')
            if kind in (9,10):stats['ignored']+=1;continue
            report=info+0xd0ec+out*52
            r.write(report+0x28,'<B',read(p+6,'<B'));r.write(report+0x27,'<B',read(p+6,'<B'))
            r.write(report,'<Q',read(p-8,'<Q'));bounds=r.read(p,'<4B');r.write(report+0x18,'<4H',*bounds)
            for off,value in ((0x26,kind),(0x2e,read(p+7,'<B')),(0x31,1),(0x2f,index),(0x29,read(p+5,'<B')),(0x2a,read(p+10,'<B')),(0x30,1)):r.write(report+off,'<B',value)
            r.write(report+0x2c,'<H',0x100);r.write(report+0x22,'<H',read(p+8,'<H'));r.write(report+0x20,'<H',read(p+8,'<H'))
            x,y=r.read(p-8,'<2f')
            near=True if x<=1. or y<=1. or float(width)-2.<=x else float(height)-2.<=y
            r.write(report+0x32,'<B',near);stats['border']+=near
            left,top,right,bottom=bounds;span=(max(bottom-top,right-left)+1)&255
            r.write(report+0x10,'<f',3. if span<3 else float(span*2));r.write(info+0xd8b4,'<Q',read(p-8,'<Q'))
            edges=int(left==0 or right==width-1)+int(top==0 or bottom==height-1)
            r.write(info+0xd8bc,'<2B',edges!=0,edges>1);out+=1;stats['decoded']+=1
        r.write(info+0xd0e8,'<B',out);r.write(info+0xd8c0,'<B',1);stats['calls']+=1
        uc.reg_write(arm.UC_ARM64_REG_X0,0);uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
    r.uc.hook_add(UC_HOOK_CODE,bridge,begin=0x33e76c,end=0x33e76c)
    return stats
