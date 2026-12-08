"""Track-array OS report eligibility, scaling and post-split accounting."""
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_coordinate_policy import mul


def install_reference_touch_os_report(r):
    stats=dict(visited=0,skipped=0,forced=0,encoded=0,swapped=0,accepted=0,histograms=0)
    def bridge(uc,address,size,unused):
        def get(i):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def put(i,v):uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
        def read(p,fmt):return r.read(p,fmt)[0]
        obj,track,frame,output=get(20),get(21),get(19),get(23)
        if address==0x5c5ac4:
            status=read(track+0xd4,'<I');stats['visited']+=1
            if read(track+0x154,'<B') or status not in (2,3,4,5):pc=0x5c5abc;stats['skipped']+=1
            elif not read(track+0x156,'<B'):
                put(0,track);put(1,5);pc=0x5c5b0c;stats['forced']+=1
            else:
                put(22,2 if status==4 or (status==5 and not read(track+0x148,'<B')) else 1);pc=0x5c5b30
        elif address==0x5c5b10:
            r.write(obj+16,'<B',(read(obj+16,'<B')-1)&255);put(22,3)
            r.write(track+8,'<Q',read(track+16,'<Q'));pc=0x5c5b30
        elif address==0x5c5b30:
            base=read(output,'<Q');index=read(base,'<B');put(28,base);put(27,index);report=base+index*24
            r.write(report+20,'<H',read(track+0x158,'<H'));r.write(get(29)-12,'<B',1)
            cfg=read(obj+0x26e8,'<Q');swapped=bool(read(cfg+0x74,'<B'))
            y_offset,x_offset=(8,12) if swapped else (12,8)
            # Native stores the second report coordinate before the first.
            r.write(report+8,'<f',mul(read(track+y_offset,'<f'),read(read(obj+0x26e8,'<Q')+(0x38 if swapped else 0x3c),'<f')))
            r.write(report+4,'<f',mul(read(track+x_offset,'<f'),read(read(obj+0x26e8,'<Q')+(0x3c if swapped else 0x38),'<f')))
            for dest,source,scale,pitch in ((16,0x50 if swapped else 0x54,0x40 if swapped else 0x44,0x38 if swapped else 0x3c),(12,0x54 if swapped else 0x50,0x44 if swapped else 0x40,0x3c if swapped else 0x38)):
                cfg=read(obj+0x26e8,'<Q');r.write(report+dest,'<f',mul(mul(read(track+source,'<f'),read(cfg+scale,'<f')),read(cfg+pitch,'<f')))
            angle=read(track+0x8a,'<H');r.write(report+24,'<B',0);r.write(report+22,'<H',angle)
            status=read(track+0xd4,'<I')
            if status==4 or (status==5 and not read(track+0x148,'<B')):r.write(report+24,'<B',1)
            put(0,obj);put(1,report+4);put(2,track);put(3,int(swapped));put(4,int(not swapped));put(5,get(29)-12)
            pc=0x5c5ca8;stats['encoded']+=1;stats['swapped']+=swapped
        else:
            report=get(28)+get(27)*24
            r.write(report+25,'<B',get(22)==3);r.write(track+16,'<Q',read(track+8,'<Q'))
            if read(get(29)-12,'<B'):
                previous=read(track+0x1d0,'<I');current=read(frame+0x2c,'<H');gap=(current-previous)&0xffffffff
                if previous and gap>1:
                    bucket=0 if gap<6 else 1 if gap<11 else 2 if gap<51 else 3 if gap<=100 else 4
                    counter=read(output+8,'<Q')+bucket*4;r.write(counter,'<I',(read(counter,'<I')+1)&0xffffffff);stats['histograms']+=1
                r.write(track+0x1d0,'<I',read(frame+0x2c,'<H'))
                base=read(output,'<Q');r.write(base,'<B',(read(base,'<B')+1)&255)
                if not read(report+24,'<B'):r.write(track+0x14c,'<I',(read(track+0x14c,'<I')+1)&0xffffffff)
                stats['accepted']+=1
            pc=0x5c5aa8
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x5c5ac4,0x5c5b10,0x5c5b30,0x5c5cac):r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
