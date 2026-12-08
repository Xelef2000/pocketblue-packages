"""Whole palm-map decay and palm-state update helpers."""
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_detection_palm_state import decay_maps,palm_state


def install_reference_touch_detection_palm_state(r):
    stats=dict(map_calls=0,routes={},state_calls=0,active=0,native_fallback=0)
    guard=r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance')
    shared=r.symbol('_ZZN25TouchProcessingSharedData8InstanceEvE8instance')
    def bridge(uc,address,size,unused):
        obj,frame=(uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_X0,arm.UC_ARM64_REG_X1))
        if address==0x5db300:
            first,second,remaining,previous,route=decay_maps(bytes(uc.mem_read(obj+0xaf80,0xaf8)),bytes(uc.mem_read(obj+0xba78,0xaf8)),
                enabled=r.read(obj+0x16530,'<B')[0],remaining=r.read(obj+0x1652f,'<B')[0],
                previous=r.read(obj+0x16630,'<H')[0],current=r.read(frame+0xb6a8,'<H')[0],limit=r.read(obj+0x1652c,'<H')[0],
                rows=r.read(obj+0x16528,'<H')[0],cols=r.read(obj+0x1652a,'<H')[0])
            uc.mem_write(obj+0xaf80,first);uc.mem_write(obj+0xba78,second)
            r.write(obj+0x1652f,'<B',remaining);r.write(obj+0x16630,'<H',previous)
            stats['map_calls']+=1
            stats['routes'][route]=stats['routes'].get(route,0)+1
        else:
            if not r.read(guard,'<B')[0]&1:
                stats['native_fallback']+=1
                return
            cfg=r.read(obj+0x16608,'<Q')[0]
            current=r.read(frame+4,'<H')[0]
            remaining,active=palm_state(current,r.read(obj+0x1657e,'<H')[0],r.read(obj+0x1657a,'<H')[0],
                r.read(cfg+0xe7a,'<H')[0],r.read(obj+0x16549,'<B')[0],r.read(obj+0x16535,'<B')[0],r.read(cfg+0xe98,'<B')[0])
            r.write(obj+0x1657c,'<H',current);r.write(obj+0x1657a,'<H',remaining)
            r.write(obj+0x16580,'<BH',active,0)
            r.write(shared+0x28,'<HB',current,active)
            stats['state_calls']+=1
            stats['active']+=active
        uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
    for address in (0x5db300,0x5db1cc): r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
