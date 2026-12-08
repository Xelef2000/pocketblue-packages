"""Pen-driven candidate selection and histogram policy around native callbacks."""
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_detection_pen_flow import signed16,histogram_bin


def install_reference_touch_detection_pen_flow(r):
    stats=dict(visited=0,free=0,palm=0,radial=0,border=0,updates=0,histograms=0)
    def bridge(uc,address,size,unused):
        def get(i):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def put(i,v):uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
        def read(p,fmt):return r.read(p,fmt)[0]
        obj=get(20)
        if address==0x5dedb8:
            index=(get(27)-1)&255;track=obj+0xf3e0+index*0x25c;stats['visited']+=1
            if not read(track+0x3c,'<I'):
                pc=0x5deda0;stats['free']+=1
            else:
                pointer=track+0x78+read(track+0x259,'<B')*0x30;put(19,pointer)
                area=read(track+0x2e,'<H')
                if area>signed16(get(26)):put(26,area);put(24,index)
                if read(pointer,'<I')==1:pc=0x5deda4;stats['palm']+=1
                else:
                    put(21,track);put(0,obj);put(2,track);pc=0x5dee10;stats['radial']+=1
        elif address==0x5dee14:
            if read(get(19),'<I')==1:pc=0x5dee30
            else:
                put(0,obj);put(1,read(uc.reg_read(arm.UC_ARM64_REG_SP)+8,'<Q'));put(2,get(21))
                pc=0x5dee2c;stats['border']+=1
        elif address==0x5dee30:
            r.write(get(22),'<I',(read(get(22),'<I')+1)&0xffffffff)
            stats['updates']+=1;pc=0x5dee48
            put(13,0xf639);put(14,0x30);put(15,0xf458)
        else:
            frame=read(uc.reg_read(arm.UC_ARM64_REG_SP)+8,'<Q')
            offset=histogram_bin(read(get(22)+0x30,'<H'),read(get(22)+0x32,'<H'),read(get(22)+0x28,'<I'),get(0)&0xffffffff)
            if offset is not None:
                r.write(frame+offset,'<I',(read(frame+offset,'<I')+1)&0xffffffff);stats['histograms']+=1
            pc=0x5def64
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x5dedb8,0x5dee14,0x5dee30,0x5dee90):r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
