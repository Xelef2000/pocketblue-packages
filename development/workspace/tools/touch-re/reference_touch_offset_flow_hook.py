"""Per-report alignment gates and panel-specific offset selection."""
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_coordinate_policy import add


def install_reference_touch_offset_flow(r):
    stats=dict(visited=0,inactive=0,plain=0,region=0,adjusted=0)
    def bridge(uc,address,size,unused):
        def get(i):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def put(i,v):uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
        obj=get(19)
        if address==0x5b9a6c:
            report=r.read(obj,'<Q')[0]+get(22);put(20,report);stats['visited']+=1
            if not r.read(report+0x2d,'<B')[0]:pc=0x5b9a5c;stats['inactive']+=1
            elif not r.read(obj+0xa9,'<B')[0]:pc=0x5b9a4c;stats['plain']+=1
            else:
                axis=r.read(obj+0xaa,'<B')[0];local=get(24)|4;put(25,local)
                r.write(local+axis*4,'<I',r.read(obj+0x1c+axis*4,'<I')[0])
                put(0,report);put(1,r.read(obj+0x48,'<I')[0]);pc=0x5b9aa4;stats['region']+=1
        else:
            axis=r.read(obj+0xaa,'<B')[0];table=r.read(obj+0xa0,'<Q')[0]
            value=add(r.read(table+(get(0)&0xffffffff)*4,'<f')[0],r.read(get(25)+axis*4,'<f')[0])
            r.write(get(25)+axis*4,'<f',value);pc=0x5b9a4c;stats['adjusted']+=1
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x5b9a6c,0x5b9aa8):r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
