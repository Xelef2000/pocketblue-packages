"""Postprocessing transition flags and padded-center eligibility."""
from unicorn import UC_HOOK_CODE,arm64_const as arm


def install_reference_touch_detection_postprocess(r):
    stats=dict(calls=0,flags=0,visited=0,free=0,exhausted=0,padding=0)
    def bridge(uc,address,size,unused):
        def get(i):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def put(i,v):uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
        obj=get(19)
        if address==0x5dad10:
            count=r.read(obj+0x16521,'<B')[0]
            index=occupied=0
            while occupied<count:
                track=obj+0xf3e0+index*0x25c
                if r.read(track+0x3c,'<I')[0]:
                    occupied+=1
                    ring=r.read(track+0x259,'<B')[0]
                    current=r.read(track+0x78+ring*0x30,'<I')[0]
                    previous=r.read(track+0x78+((ring+9)%10)*0x30,'<I')[0]
                    if r.read(track+0x2c,'<H')[0]>1 and current in (1,5) and previous in (0,2):
                        r.write(track+0x46,'<B',1);stats['flags']+=1
                index+=1
            pc=0x5dade8
            stats['calls']+=1
        else:
            index=get(8)&255
            put(27,index)
            track=obj+0xf3e0+index*0x25c
            stats['visited']+=1
            status=r.read(track+0x3c,'<I')[0]
            pc=0x5dae28
            if status not in (1,2):
                if index>=47:
                    pc=0x5daee8;stats['exhausted']+=1
                else:
                    put(22,(get(22)+1)&0xffffffff);stats['free']+=1
            else:
                ring=r.read(track+0x259,'<B')[0]
                kind=r.read(track+0x78+ring*0x30,'<I')[0]
                if r.read(track+0x47,'<B')[0] and kind in (0,2,4) and r.read(track+0x2e,'<H')[0]<30:
                    blob=obj+0xca58+r.read(track+0x30,'<H')[0]*0xb0
                    put(0,obj);put(1,blob);put(2,track);put(3,get(20))
                    pc=0x5daed0;stats['padding']+=1
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x5dad10,0x5dae38):r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
