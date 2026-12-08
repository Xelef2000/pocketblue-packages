"""Palm-distance helper; active counts and track bounds must be valid."""
import struct
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_detection_proximity import window,within


def install_reference_touch_detection_proximity(r):
    stats=dict(calls=0,disabled=0,candidates=0,cells=0,matches=0,palm=0,promoted=0,early=0)
    def bridge(uc,address,size,unused):
        obj,target,changed=(uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_X0,arm.UC_ARM64_REG_X1,arm.UC_ARM64_REG_X2))
        radius=struct.unpack('<f',struct.pack('<I',uc.reg_read(arm.UC_ARM64_REG_S0)))[0]
        stats['calls']+=1
        def byte(p):return r.read(p,'<B')[0]
        def kind(p):return r.read(p+0x78+byte(p+0x259)*0x30,'<I')[0]
        active=byte(obj+0x16520)
        if not active or not (byte(obj+0x16581) or byte(obj+0x16582)):
            stats['disabled']+=1
        else:
            x,y=r.read(target,'<2f');was_proximity=kind(target)==5
            seen=0;slot=0;found_palm=False
            while seen<active:
                track=obj+0xf3e0+slot*0x25c;slot+=1
                if r.read(track+0x3c,'<I')[0] not in (1,2):continue
                seen+=1
                if track==target:continue
                classification=kind(track)
                if classification not in (1,5):continue
                if found_palm:
                    stats['early']+=1
                    break
                stats['candidates']+=1
                xmin,ymin,xmax,ymax=window(x,y,radius,r.read(track+0x24,'<4H'))
                label=byte(obj+0xca99+r.read(track+0x30,'<H')[0]*0xb0)
                matched=False
                for cy in range(ymin,ymax+1):
                    for cx in range(xmin,xmax+1):
                        stats['cells']+=1
                        if byte(obj+0xf0fa+byte(obj+cy*0x120+cx))==label and within(x,y,cx,cy,radius):
                            matched=True
                            break
                    if matched:break
                if not matched:continue
                stats['matches']+=1
                if classification==1:
                    found_palm=True;countdown=10;stats['palm']+=1
                else:countdown=max(byte(target+0x45),byte(track+0x45))
                r.write(target+0x45,'<B',countdown)
                if not was_proximity:
                    r.write(changed,'<B',1)
                    r.write(target+0x78+byte(target+0x259)*0x30,'<I',5)
                    stats['promoted']+=1
                active=byte(obj+0x16520)
        uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
    r.uc.hook_add(UC_HOOK_CODE,bridge,begin=0x5e2ecc,end=0x5e2ecc)
    return stats
