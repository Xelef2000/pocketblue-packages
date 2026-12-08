"""Whole relief helpers; including both classifier inline rectangle blocks."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_detection_relief import rectangle, contains, adjusted


def install_reference_touch_detection_relief(r):
    stats = dict(rectangles=0, likelihood=0, matched=0, doubled=0, exhausted=0, inline_initial=0, inline_refresh=0)
    def bridge(uc,address,size,unused):
        if address in (0x5de3b8, 0x5dea9c):
            def get(i):
                return uc.reg_read(getattr(arm, 'UC_ARM64_REG_X'+str(i)))
            def put(i,v):
                uc.reg_write(getattr(arm, 'UC_ARM64_REG_X'+str(i)),v)
            if address == 0x5de3b8:
                left, delta = get(14), get(28)
                result = rectangle(r.read(delta,'<2f'),r.read(left,'<4H'),r.read(get(11)+0xd8f,'<B')[0])
                r.write(get(12)+0xf460,'<4f',*result)
                put(25,left+4)
                put(7,left+2)
                put(30,delta+4)
                put(11,left+6)
                pc = 0x5de450 if get(9)&0xffffffff == 1 else 0x5de358
                stats['inline_initial'] += 1
            else:
                sp=uc.reg_read(arm.UC_ARM64_REG_SP)
                track=get(19)+get(21)*0x25c+0xf3e0
                index=r.read(get(14),'<B')[0]
                kind=r.read(track+0x78+index*0x30,'<I')[0]
                cfg=r.read(get(26)+0xe8,'<Q')[0]
                bounds=tuple(r.read(ptr,'<H')[0] for ptr in (get(7),r.read(sp+0x30,'<Q')[0],get(25),get(30)))
                delta=tuple(r.read(r.read(sp+off,'<Q')[0],'<f')[0] for off in (0x20,0x18))
                result=rectangle(delta,bounds,r.read(cfg+0xd8f+kind*16,'<B')[0])
                r.write(track+0x80+index*0x30,'<4f',*result)
                pc=0x5deb38
                stats['inline_refresh'] += 1
            uc.reg_write(arm.UC_ARM64_REG_PC,pc)
            return
        obj, track, blob = (uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_X0,arm.UC_ARM64_REG_X1,arm.UC_ARM64_REG_X2))
        cfg = r.read(obj+0x16608,'<Q')[0]
        index = r.read(track+0x259,'<B')[0]
        kind = r.read(track+0x78+index*0x30,'<I')[0]
        bounds = r.read(blob+0x30,'<4H')
        if address == 0x5e61bc:
            result = rectangle(r.read(track+0x1c,'<2f'),bounds,r.read(cfg+0xd8f+kind*16,'<B')[0])
            r.write(track+0x80+index*0x30,'<4f',*result)
            stats['rectangles'] += 1
        else:
            stats['likelihood'] += 1
            values = r.read(track+0x68+index*0x30,'<4f')
            count = r.read(obj+0x16521,'<B')[0]
            if count and r.read(track+0x2c,'<H')[0] <= r.read(cfg+0xd8d+kind*16,'<B')[0]:
                slot, free = 0, 0
                while slot < count+free:
                    other = obj+0xf3e0+slot*0x25c
                    status = r.read(other+0x3c,'<I')[0]
                    age = r.read(other+0x2c,'<H')[0]
                    if status == 0:
                        if slot > 46:
                            stats['exhausted'] += 1
                            break
                        free += 1
                    elif status == 3 or age > 1:
                        other_index = r.read(other+0x259,'<B')[0]
                        if status != 3:
                            other_index = (other_index+9)%10
                        other_kind = r.read(other+0x78+other_index*0x30,'<I')[0]
                        policy = cfg+other_kind*16
                        if r.read(policy+0xd8c,'<B')[0] == 1 and contains(r.read(other+0x80+other_index*0x30,'<4f'),bounds):
                            doubled = age > r.read(policy+0xd8e,'<B')[0]
                            values = adjusted(values,r.read(policy+0xd84,'<4h'),doubled)
                            stats['matched'] += 1
                            stats['doubled'] += int(doubled)
                            break
                    slot += 1
            r.write(track+8,'<4f',*values)
        uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
    for address in (0x5e61bc,0x5e6240,0x5de3b8,0x5dea9c):
        r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
