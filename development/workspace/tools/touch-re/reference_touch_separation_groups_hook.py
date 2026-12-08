"""Separation-group insertion and detected/tracked index selection."""
from unicorn import UC_HOOK_CODE,arm64_const as arm


def install_reference_touch_separation_groups(r):
    stats=dict(insertions=0,existing=0,overflow=0,new=0,detected=0,tracked=0,inline_detected=0,inline_tracked=0)
    def bridge(uc,address,size,unused):
        def get(i):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def put(i,v):uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
        def read(p,fmt):return r.read(p,fmt)[0]
        pc=uc.reg_read(arm.UC_ARM64_REG_LR)
        if address==0x5bf4f8:
            obj,report=get(0),get(1);count=read(obj+0x2d,'<B');label=read(report+0x27,'<B');stats['insertions']+=1
            for i in range(count):
                if read(obj+i*3,'<B')==label:
                    p=obj+i*3+1;size=read(p,'<B');stats['existing']+=1
                    if size>14:r.write(report+0x2c,'<B',1);stats['overflow']+=1
                    else:r.write(report+0x2b,'<B',i);r.write(p,'<B',size+1)
                    break
            else:
                if count<15:
                    r.write(report+0x2b,'<B',count);r.write(obj+count*3,'<3B',label,1,0);r.write(obj+0x2d,'<B',count+1);stats['new']+=1
                else:stats['overflow']+=1
        elif address in (0x5bfa28,0x5bf704):
            inline=address==0x5bf704;report=get(0)
            group=get(28) if inline else get(19)&255
            if not read(report+0x2c,'<B') and read(report+0x2d,'<B')==1 and read(report+0x2b,'<B')==group:
                out=get(23) if inline else get(21);counter=25 if inline else 23;index=get(24) if inline else get(22)
                r.write(out+(get(counter)&255),'<B',index&255);put(counter,(get(counter)+1)&0xffffffff)
                stats['inline_detected' if inline else 'detected']+=1
            pc=0x5bf6ec if inline else 0x5bfa10
        else:
            inline=address==0x5bf740
            tracks=get(25) if inline else read(get(0)+0x38,'<Q')
            group=get(28) if inline else get(2)&255;out=get(29)-0x40 if inline else get(1);count=0
            for i in range(20):
                p=tracks+i*0x1f0
                if read(p+0xf4,'<I') not in (0,4,5) and not read(p+0x128,'<B') and read(p+0x125,'<B')==group:
                    r.write(out+count,'<B',i);count+=1
            stats['inline_tracked' if inline else 'tracked']+=count
            if inline:pc=0x5bf7a4
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x5bf4f8,0x5bfa28,0x5bf704,0x5bfa6c,0x5bf740):r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
