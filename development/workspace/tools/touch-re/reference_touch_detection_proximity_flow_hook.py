"""Proximity radius selection and candidate gates around native callback sites."""
from unicorn import UC_HOOK_CODE,arm64_const as arm


def install_reference_touch_detection_proximity_flow(r):
    stats=dict(setup=0,radii=[0,0,0],visited=0,inactive=0,eligible=0,changed=0,map=0,palm=0)
    def bridge(uc,address,size,unused):
        def get(i):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def put(i,v):uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
        def read(p,fmt='<B'):return r.read(p,fmt)[0]
        obj=get(19)
        if address==0x5defc4:
            obj=get(0);frame=get(1)
            cfg=read(obj+0x16608,'<Q');radii=read(obj+0x16588,'<Q')
            index=0 if read(obj+0x16535)==1 else (2 if read(obj+0x19639)>1 and read(frame+0xb7cc,'<I')!=2 else 1)
            put(19,obj);put(23,obj+0x16520);put(13,read(cfg+0x8f0,'<H'))
            uc.reg_write(arm.UC_ARM64_REG_S8,read(radii+index*4,'<I'))
            stats['setup']+=1;stats['radii'][index]+=1;pc=0x5df030
        elif address==0x5df0a8:
            index=get(10)&255;put(22,index);track=obj+0xf3e0+index*0x25c
            stats['visited']+=1;pc=0x5df094
            if read(track+0x3c,'<I') not in (1,2):
                pc=0x5df090;stats['inactive']+=1
            else:
                ring=read(track+0x259)
                current=read(track+0x78+ring*0x30,'<I')
                previous=read(track+0x78+((ring+9)%10)*0x30,'<I')
                if current!=1 and (read(track+0x2c,'<H')<(get(13)&0xffffffff) or previous in (1,5)) and read(track+0x34,'<H')<10:
                    put(27,track+0x259);put(20,track)
                    put(0,obj);put(1,track);put(2,get(29)-12)
                    uc.reg_write(arm.UC_ARM64_REG_Q0,uc.reg_read(arm.UC_ARM64_REG_Q8))
                    pc=0x5df13c;stats['eligible']+=1
        elif address==0x5df140:
            changed=read(get(29)-12);put(8,changed);pc=0x5df148
            if changed:stats['changed']+=1
            else:
                pointer=obj+0xf3e0+get(22)*0x25c+0x78+read(get(27))*0x30
                put(27,pointer)
                if read(pointer,'<I') not in (1,4):
                    put(0,obj);put(1,get(20));pc=0x5df19c;stats['map']+=1
        else:
            if get(0)&1:
                r.write(obj+0xf3e0+get(22)*0x25c+0x45,'<B',10)
                r.write(get(27),'<I',5);stats['palm']+=1
            put(8,0);pc=0x5df148
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x5defc4,0x5df0a8,0x5df140,0x5df1a0):r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
