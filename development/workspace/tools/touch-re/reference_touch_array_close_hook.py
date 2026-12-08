"""Array close/status gates and post-callback radius/time accounting."""
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_coordinate_policy import add


def install_reference_touch_array_close(r):
    stats=dict(normal=0,skipped=0,closed=0,irregular=0,held=0,updated=0)
    def bridge(uc,address,size,unused):
        def get(i):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def put(i,v):uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
        obj,track=get(19),get(20)
        if address==0x5c58c4:
            stats['normal']+=1
            if r.read(track+0xd4,'<I')[0] in (0,4,5):pc=0x5c58bc;stats['skipped']+=1
            else:
                put(0,track);put(1,get(21));put(2,r.read(obj+16,'<B')[0]);pc=0x5c58f0
        elif address==0x5c58f4:
            if get(0)&255==1:r.write(obj+16,'<B',(r.read(obj+16,'<B')[0]-1)&255);stats['closed']+=1
            pc=0x5c58bc
        elif address==0x5c5948:
            stats['irregular']+=1
            if r.read(track+0xd4,'<I')[0] in (0,1,4,5):pc=0x5c5940
            else:put(0,track);put(1,3);pc=0x5c5918;stats['held']+=1
        else:
            r.write(track+0x144,'<f',add(r.read(obj+20,'<f')[0],r.read(track+0x144,'<f')[0]))
            cfg=r.read(obj+0x26f8,'<Q')[0]
            r.write(track+0xf8,'<f',add(r.read(cfg+0x48,'<f')[0],r.read(track+0xf8,'<f')[0]))
            pc=0x5c5940;stats['updated']+=1
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x5c58c4,0x5c58f4,0x5c5948,0x5c591c):r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
