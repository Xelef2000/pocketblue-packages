"""Fast split eligibility and synthetic merged report construction."""
import struct
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_coordinate_policy import add,mul,f32


def install_reference_touch_fast_split(r):
    stats=dict(calls=0,candidates=0,merged=0,blobs=0)
    def bridge(uc,address,size,unused):
        def get(i):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def put(i,v):uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
        def read(p,fmt):return r.read(p,fmt)[0]
        def floatreg(name):return struct.unpack('<f',struct.pack('<I',uc.reg_read(getattr(arm,'UC_ARM64_REG_'+name))))[0]
        def setfloat(name,v):uc.reg_write(getattr(arm,'UC_ARM64_REG_'+name),struct.unpack('<I',struct.pack('<f',v))[0])
        sp=uc.reg_read(arm.UC_ARM64_REG_SP)
        if address==0x5bfc3c:
            obj,group,track=get(0),get(1),get(3);stats['calls']+=1
            active=read(group+1,'<B') in (2,3) and read(group+2,'<B')==1
            active=active and read(track+0x70,'<f')>read(read(obj+0x40,'<Q')+4,'<f') and read(track+0x107,'<B')!=3
            if active:put(24,group);put(20,track);put(21,obj);pc=0x5bfc84;stats['candidates']+=1
            else:pc=0x5bfcac
        elif address==0x5bfc98:
            pc=0x5bfce8 if read(get(0)+0x22,'<H')<=read(read(get(21)+0x40,'<Q')+9,'<B') else 0x5bfcac
        elif address==0x5bfd5c:
            blob=get(0);xy=struct.unpack('<2f',struct.pack('<Q',uc.reg_read(arm.UC_ARM64_REG_D9)))
            values=r.read(blob,'<2f');xy=tuple(add(a,b) for a,b in zip(xy,values))
            uc.reg_write(arm.UC_ARM64_REG_D9,struct.unpack('<Q',struct.pack('<2f',*xy))[0]);r.write(sp+0x30,'<2f',*xy)
            for reg,offset,dest,func in ((26,0x18,0x48,min),(27,0x1a,0x4a,min),(20,0x1c,0x4c,max),(19,0x1e,0x4e,max)):
                value=func(get(reg)&65535,read(blob+offset,'<H'));put(reg,value);r.write(sp+dest,'<H',value)
            put(28,get(28)|read(blob+0x29,'<B'));r.write(sp+0x59,'<B',get(28)&255)
            put(21,get(21)&read(blob+0x30,'<B'));r.write(sp+0x60,'<B',get(21)&255)
            setfloat('S8',add(floatreg('S8'),float(read(blob+0x2a,'<B'))));put(22,get(22)+1)
            count=read(get(24)+1,'<B');put(8,count);pc=0x5bfd48 if get(22)<count else 0x5bfddc
            stats['blobs']+=1
        else:
            count=floatreg('S0');factor=f32(1./count) if count else float('inf')
            # The reciprocal is saved as a zero-extended SIMD value for the final getter.
            uc.mem_write(sp+0x20,struct.pack('<f',factor)+bytes(12))
            xy=struct.unpack('<2f',struct.pack('<Q',uc.reg_read(arm.UC_ARM64_REG_D9)))
            r.write(sp+0x30,'<2f',*(mul(v,factor) for v in xy))
            r.write(sp+0x48,'<2H',(get(26)+1)&65535,(get(27)+1)&65535)
            r.write(sp+0x56,'<B',get(23)&255);pc=0x5bfe20;stats['merged']+=1
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x5bfc3c,0x5bfc98,0x5bfd5c,0x5bfdf8):r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
