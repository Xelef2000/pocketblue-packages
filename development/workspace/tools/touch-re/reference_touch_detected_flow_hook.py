"""Detected report input, coordinate-loop traversal and crop-result policy."""
from unicorn import UC_HOOK_CODE,arm64_const as arm


def install_reference_touch_detected_flow(r):
    stats=dict(prepare=0,empty=0,converted=0,stretch=0,inactive=0,crop=0,dropped=0)
    def bridge(uc,address,size,unused):
        def get(i):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def put(i,v):uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
        def read(p,fmt):return r.read(p,fmt)[0]
        obj=get(19)
        if address==0x5b977c:
            obj=get(20);prepare=get(19);r.write(obj,'<Q',get(8))
            count=read(prepare+16,'<B');r.write(obj+0x3a,'<B',count);stats['prepare']+=1
            if count:put(0,obj);put(1,prepare);pc=0x5b9794
            else:
                r.write(obj+0x98,'<B',0);r.write(prepare+0x1e,'<B',0);pc=0x5b97a8;stats['empty']+=1
        elif address==0x5b97f0:
            report=read(obj,'<Q')+get(24);put(23,report)
            x,y=r.read(report,'<2I');put(26,y);r.write(report+8,'<2I',x,y)
            put(0,obj);put(1,0);uc.reg_write(arm.UC_ARM64_REG_S0,x)
            pc=0x5b980c;stats['converted']+=1
        elif address==0x5b9838:
            count=read(obj+0x3a,'<B');index=get(25)+1;put(25,index);put(24,get(24)+0x34)
            pc=0x5b97f0 if index<count else 0x5b984c
        elif address==0x5b9854:
            count=read(obj+0x3a,'<B');put(8,count)
            if read(read(obj+16,'<Q')+0x4c,'<B')!=1:pc=0x5b98b0
            elif not count:pc=0x5b9918
            else:put(22,0);put(23,0);put(21,obj+0x70);pc=0x5b988c
        elif address==0x5b988c:
            report=read(obj,'<Q')+get(22)
            if not read(report+0x2d,'<B'):pc=0x5b987c;stats['inactive']+=1
            else:
                put(0,report);put(1,read(obj+16,'<Q'));put(2,get(21));pc=0x5b98a4;stats['stretch']+=1
        elif address==0x5b98b0:
            if not get(8)&255:pc=0x5b9918
            else:
                put(21,read(get(20)+24,'<B'));put(3,read(obj+0x98,'<B'));put(22,0);put(23,0x2d);pc=0x5b98ec
        else:
            dropped=(get(0)&0xffffffff)==0
            if dropped:r.write(get(24)+get(23),'<B',0)
            count=read(obj+0x3a,'<B');index=get(22)+1
            put(22,index);put(23,get(23)+0x34);put(3,int(dropped));r.write(obj+0x98,'<B',dropped)
            pc=0x5b9918 if index>=count else 0x5b98ec
            stats['crop']+=1;stats['dropped']+=dropped
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x5b977c,0x5b97f0,0x5b9838,0x5b9854,0x5b988c,0x5b98b0,0x5b990c):r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
