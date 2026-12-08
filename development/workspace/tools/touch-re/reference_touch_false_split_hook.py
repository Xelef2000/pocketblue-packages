"""False-separation age/count gates and unmatched-track expansion."""
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_coordinate_policy import add


def install_reference_touch_false_split(r):
    stats=dict(calls=0,rejected=0,held=0,expanded=0,updated=0)
    def bridge(uc,address,size,unused):
        def get(i):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def put(i,v):uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
        def read(p,fmt):return r.read(p,fmt)[0]
        if address==0x5bfe88:
            obj,group,seq,indices=get(0),get(1),get(2)&65535,get(3);count=read(group+2,'<B');stats['calls']+=1
            pc=0x5bffe8
            if read(group+1,'<B')!=count:
                tracks=read(obj+0x38,'<Q');cfg=read(obj+0x50,'<Q');first=read(indices,'<B')
                age=abs(seq-read(tracks+first*0x1f0+0x11c,'<H'))&255
                if age<read(cfg+0x10,'<f'):
                    selected=[tracks+read(indices+i,'<B')*0x1f0 for i in range(count)]
                    if all(read(p+0xf4,'<I')!=1 for p in selected):
                        maximum=max((read(p+0x124,'<B') for p in selected),default=0)
                        if maximum<read(cfg+0x57,'<B'):
                            stats['held']+=1
                            if not count:pc=0x5c0000
                            else:
                                put(19,indices);put(20,group);put(21,obj);put(8,tracks);put(9,first);pc=0x5bff3c
                        else:
                            for p in selected:r.write(p+0x118,'<f',add(read(cfg+0x4c,'<f'),read(p+0x118,'<f')));stats['expanded']+=1
            if pc==0x5bffe8:stats['rejected']+=1
        else:
            obj,track=get(21),get(24)
            r.write(track+0x164,'<f',add(read(obj+0x58,'<f'),read(track+0x164,'<f')))
            r.write(track+0x124,'<B',(read(track+0x124,'<B')+1)&255)
            cfg=read(obj+0x50,'<Q');r.write(track+0x118,'<f',add(read(cfg+0x4c,'<f'),read(track+0x118,'<f')))
            stats['updated']+=1;pc=0x5bff88
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x5bfe88,0x5bff58):r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
