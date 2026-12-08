"""Whole grip rejection with native fallback for diagnostic logging."""
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_grip import region,update


SYMBOLS=['_ZN13GripRejection25mIsGripRejectionSupportedE','_ZN13GripRejection35mNumOfAntsFromBordersForSpecialAreaE','_ZN13GripRejection14mNumOfLongAntsE','_ZN13GripRejection28mNumOfAntsToIgnoreFromBottomE','_ZN13GripRejection15mNumOfShortAntsE','g_EosTraceLoggingSeverity']


def install_reference_touch_grip(r):
    supported,borders,long_ant,ignored,short_ant,severity=[r.symbol(name) for name in SYMBOLS]
    stats=dict(calls=0,disabled=0,regions=[0,0,0,0],routes={},native_fallback=0)
    def bridge(uc,address,size,unused):
        if r.read(severity,'<i')[0]>4:
            stats['native_fallback']+=1
            return
        base=uc.reg_read(arm.UC_ARM64_REG_X0);blobs=uc.reg_read(arm.UC_ARM64_REG_X1)&255
        count=r.read(base+0x7141,'<B')[0];stats['calls']+=1
        if not r.read(supported,'<B')[0] or not count:stats['disabled']+=1
        else:
            width,top=r.read(borders,'<2B');long=r.read(long_ant,'<H')[0];short=r.read(short_ant,'<H')[0];bottom_ignore=r.read(ignored,'<B')[0]
            seen=slot=0
            while seen<count:
                track=base+slot*0x25c;slot+=1
                if not r.read(track+0x3c,'<I')[0]:continue
                seen+=1
                x,y=r.read(track,'<2f');which=region(x,y,width,top,short,long,bottom_ignore)
                stats['regions'][which]+=1
                ring=r.read(track+0x259,'<B')[0];kind=r.read(track+0x78+ring*0x30,'<I')[0]
                opposite=False
                if which in (0,1):
                    for i in range(48):
                        other=base+i*0x25c
                        if other==track or not r.read(other+0x3c,'<I')[0]:continue
                        ox,oy=r.read(other,'<2f')
                        if oy<long-bottom_ignore-1 and (ox<width if which==0 else ox>=width and ox>short-width-1):
                            opposite=True;break
                initial,counter,kind,route=update(kind,r.read(track+0x2c,'<H')[0],r.read(track+0x2e,'<H')[0],r.read(track+0x58,'<B')[0],r.read(track+0x5c,'<I')[0],which,opposite,blobs)
                r.write(track+0x58,'<B',initial);r.write(track+0x5c,'<I',counter);r.write(track+0x78+ring*0x30,'<I',kind)
                stats['routes'][route]=stats['routes'].get(route,0)+1
                count=r.read(base+0x7141,'<B')[0]
        uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
    r.uc.hook_add(UC_HOOK_CODE,bridge,begin=0x5e9048,end=0x5e9048)
    return stats
