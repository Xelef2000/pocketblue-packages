"""Detector per-frame initialization, preserving palm callbacks and epilogue."""
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_detection_init import pending_tick,age_palm_class


def install_reference_touch_detection_init(r):
    stats=dict(calls=0,pending=0,resets=0,tracks=0,aged=0,exhausted=0,high_noise=0,tails=0)
    def bridge(uc,address,size,unused):
        def get(i): return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def put(i,v): uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
        if address==0x5d9e14:
            obj,frame=get(20),get(19)
            settings=r.read(obj+0x16618,'<Q')[0]
            high=r.read(obj+0x16534,'<B')[0]==1
            r.write(obj+0xca28,'<Q',frame+0xb6b9)
            r.write(obj+0xc570,'<Q',settings+(0x20 if high else 0xc))
            r.write(obj+0x16538,'<Q',frame+0xb7d0)
            put(0,0)
            pc=0x5d9e4c
            stats['tails']+=1
        else:
            obj,frame=get(0),get(1)
            allocated=r.read(obj+0x16521,'<B')[0]
            put(19,frame);put(20,obj);put(21,obj+0x16521);put(22,obj+0xc570)
            r.write(obj+0x19628,'<I',0)
            r.write(obj+0x16540,'<Q',frame)
            for dst,src in ((0x16535,0xb6e5),(0x16549,0xb769),(0x16548,0xb768)):
                r.write(obj+dst,'<B',r.read(frame+src,'<B')[0])
            uc.mem_write(obj+0xca30,bytes(0x28))
            params=r.read(obj+0x16610,'<Q')[0]
            if r.read(params+10,'<H')[0]:
                counter,gate,reset=pending_tick(r.read(obj+0x16628,'<H')[0],r.read(params+8,'<H')[0],r.read(params+12,'<B')[0])
                r.write(obj+0x16628,'<HHB',counter,0x101,gate)
                if reset: r.write(obj+0x16620,'<Q',0xff000000ff)
                stats['pending']+=1;stats['resets']+=int(reset)
            index=occupied=0
            okay=True
            while occupied<allocated:
                track=obj+0xf3e0+index*0x25c
                if r.read(track+0x3c,'<I')[0]==0:
                    if index>=47:
                        okay=False
                        break
                else:
                    occupied+=1
                    r.write(track+0x46,'<H',0)
                    ring=r.read(track+0x259,'<B')[0]
                    ptr=track+0x78+ring*0x30
                    kind=r.read(ptr,'<I')[0]
                    new,count=age_palm_class(kind,r.read(track+0x78+((ring+9)%10)*0x30,'<I')[0],r.read(track+0x2c,'<H')[0],r.read(track+0x45,'<B')[0])
                    r.write(track+0x45,'<B',count)
                    if new!=kind:r.write(ptr,'<I',new)
                    stats['tracks']+=1;stats['aged']+=int(new!=kind)
                index+=1
            stats['calls']+=1
            if not okay:
                stats['exhausted']+=1
                pc=0x5d9e5c
            else:
                count=r.read(frame+0xb6c3,'<B')[0]
                noise=max(r.read(frame+0xb6c4,'<'+str(count)+'H'),default=0) if count else 0
                cfg=r.read(obj+0x16608,'<Q')[0]
                high=int(bool(count) and noise>r.read(cfg+0xe78,'<H')[0])
                r.write(obj+0x16532,'<HB',noise,high)
                put(1,frame+0xb6a4)
                stats['high_noise']+=high
                pc=0x5d9e00
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x5d9bd8,0x5d9e14):r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
