"""Post-detection track closure dispatch and palm-list bookkeeping."""
from unicorn import UC_HOOK_CODE,arm64_const as arm


def install_reference_touch_detection_post_tracks(r):
    stats=dict(visited=0,close=0,free=0,exhausted=0,held=0,palm=0,proximity=0,other=0)
    def bridge(uc,address,size,unused):
        def get(i):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def put(i,v):uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
        obj=get(19)
        if address==0x5dabc4:
            raw=(get(22)-1)&0xffffffff
            index=raw&255
            put(28,raw);put(27,index)
            ptr=obj+0xf3e0+index*0x25c+0x3c
            put(25,ptr)
            state=r.read(ptr,'<I')[0]
            put(8,state)
            pc=0x5dabe0 if state==3 else 0x5dabfc
            stats['visited']+=1;stats['close']+=int(state==3)
        elif address==0x5dabb0:
            count=r.read(obj+0x16521,'<B')[0]+(get(21)&255)
            counter=get(22)&0xffffffff
            put(22,(counter+1)&0xffffffff)
            pc=0x5dabc4 if count>(counter&255) else 0x5dac94
        else:
            state=get(8)&0xffffffff
            index=get(27)
            track=obj+0xf3e0+index*0x25c
            pc=0x5dabb0
            if state==0:
                if get(28)&255>46:
                    pc=0x5dacb4;stats['exhausted']+=1
                else:
                    put(21,(get(21)+1)&0xffffffff);stats['free']+=1
            else:
                r.write(track+0x40,'<B',0)
                if state==4:stats['held']+=1
                else:
                    kind=r.read(track+0x78+r.read(track+0x259,'<B')[0]*0x30,'<I')[0]
                    count=r.read(obj+0x16582,'<B')[0]
                    if kind==5:
                        count=(count+1)&255
                        r.write(obj+0x16582,'<B',count)
                        r.write(obj+0x1654a+count,'<B',get(28)&255)
                        stats['proximity']+=1
                    elif kind==1:
                        r.write(obj+0x1654a+count,'<B',get(28)&255)
                        # List writes can alias counters or the copied sequence.
                        count=r.read(obj+0x16582,'<B')[0]
                        palms=r.read(obj+0x16581,'<B')[0]
                        sequence=r.read(obj+0x1657c,'<H')[0]
                        cfg=r.read(obj+0x16608,'<Q')[0]
                        r.write(obj+0x16582,'<B',(count+1)&255)
                        r.write(obj+0x16581,'<B',(palms+1)&255)
                        r.write(obj+0x1657e,'<H',sequence)
                        r.write(obj+0x1657a,'<H',r.read(cfg+0xe7a,'<H')[0])
                        stats['palm']+=1
                    else:stats['other']+=1
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x5dabc4,0x5dabfc,0x5dabb0):r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
