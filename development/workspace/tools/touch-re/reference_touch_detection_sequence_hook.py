"""Detector frame-gap and callback routing bridges."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_detection_sequence import sequence_gap, clear_pending


def install_reference_touch_detection_sequence(r):
    stats=dict(calls=0,gaps=0,resets=0,repaired=0,pending=0,matched=0,unmatched=0,classify=0,errors=0)
    def bridge(uc,address,size,unused):
        def get(i): return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def put(i,v): uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
        if address==0x5daa4c:
            obj,frame=get(0),get(1)
            current=r.read(frame+0xb6a8,'<H')[0]
            gap=sequence_gap(r.read(obj+0x1662e,'<H')[0],current)
            put(19,obj);put(21,current);put(22,obj+0x16520);put(23,gap)
            pc=0x5daa88 if gap>=6 else 0x5daad4
            stats['calls']+=1
            stats['gaps']+=int(gap>=6)
        elif address==0x5daaa4:
            index=get(24)+1
            put(24,index);put(20,get(20)+0x25c)
            pc=0x5daa94 if index!=48 else 0x5daab4
            stats['resets']+=1
        elif address==0x5daab4:
            base=get(22)
            if any(r.read(base,'<2B')):
                r.write(base,'<H',0)
                r.write(base+0x310c,'<I',(r.read(base+0x310c,'<I')[0]+1)&0xffffffff)
                stats['repaired']+=1
            pc=0x5daad4
        elif address==0x5daad4:
            base=get(22)
            cfg=r.read(base+0xe8,'<Q')[0]
            enabled=r.read(cfg+0xea6,'<H')[0]
            if enabled==1:
                params=r.read(base+0xf0,'<Q')[0]
                if clear_pending(enabled,r.read(params+8,'<H')[0],get(23)):
                    r.write(base+0x108,'<H',0)
                    r.write(base+0x100,'<Q',0xff000000ff)
                    stats['pending']+=1
            pc=0x5dab00
        elif address==0x5dab0c:
            error=bool(get(0)&0xffffffff)
            pc=0x5dab1c if error else 0x5dab10
            stats['matched']+=1
            stats['errors']+=int(error)
        else:
            error=bool(get(0)&0xffffffff)
            pc=0x5dab1c if error else 0x5dab30
            stats['unmatched']+=1
            stats['classify']+=int(not error)
            stats['errors']+=int(error)
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x5daa4c,0x5daaa4,0x5daab4,0x5daad4,0x5dab0c,0x5dab18):
        r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
