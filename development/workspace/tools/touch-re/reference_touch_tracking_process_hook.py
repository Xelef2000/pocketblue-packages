"""Tracker irregular-event gates and timestamp conversion around callback sites."""
import struct
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_geometry import f32


def install_reference_touch_tracking_process(r):
    stats=dict(calls=0,irregular=0,stopped=0,converted=0,prepared=0)
    def bridge(uc,address,size,unused):
        def get(i):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def put(i,v):uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
        obj,inputs=get(20),get(19);sp=uc.reg_read(arm.UC_ARM64_REG_SP)
        if address==0x5c14c8:
            stats['calls']+=1;pc=0x5c1540
            general=r.read(inputs,'<Q')[0]
            if r.read(inputs+16,'<B')[0]==1 and r.read(general+12,'<B')[0]!=0x33:
                put(0,obj+0xb0);put(1,sp);put(2,sp+32);put(3,inputs);pc=0x5c14f4;stats['irregular']+=1
        elif address==0x5c14f8:
            general=r.read(inputs,'<Q')[0]
            stopped=not r.read(general+0xb9,'<B')[0] and not r.read(inputs+17,'<B')[0]
            pc=0x5c158c if stopped else 0x5c150c;stats['stopped']+=stopped
        elif address==0x5c1530:
            r.write(sp+0x22,'<B',get(0)&255);r.write(sp+0x1d,'<B',1);r.write(inputs+16,'<B',0)
            pc=0x5c1540;stats['converted']+=1
        else:
            general=r.read(inputs,'<Q')[0]
            seconds=f32(f32(r.read(general+16,'<I')[0])*f32(1e-6))
            uc.reg_write(arm.UC_ARM64_REG_S8,struct.unpack('<I',struct.pack('<f',seconds))[0])
            put(0,obj);put(1,sp);pc=0x5c1564;stats['prepared']+=1
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x5c14c8,0x5c14f8,0x5c1530,0x5c1540):r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
