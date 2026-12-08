"""Input assembly policy bridges; native callbacks and ABI scaffolding remain."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_detection_fill import terminal_contact, history_evidence_route, history_delay, consume_history, has_weak_neighbor


def install_reference_touch_detection_fill(r,only=None):
    stats=dict(current=0,terminal=0,evidence=0,delay=0,consume=0,weak=0,weak_found=0)
    def bridge(uc,address,size,unused):
        def get(i): return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def put(i,v): uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v&0xffffffffffffffff)
        obj,slot=get(20),get(22)
        track=obj+0xf3e0+slot*0x25c
        sp=uc.reg_read(arm.UC_ARM64_REG_SP)
        if address==0x5df9f4:
            kind=get(9)&0xffffffff
            pc=0x5dfc8c if kind in (0,2) else 0x5dfa04 if kind==3 else 0x5dfe04
            stats['current']+=1
        elif address in (0x5dfb1c,0x5dfe04):
            limit=r.read(r.read(sp+0x20,'<Q')[0],'<H')[0]
            terminal=terminal_contact(r.read(track+0x46,'<B')[0],r.read(track+0x2c,'<H')[0],limit)
            pc=(0x5dfb4c if terminal else 0x5dfbec) if address==0x5dfb1c else (0x5dfe34 if terminal else 0x5e0030)
            stats['terminal']+=1
        elif address==0x5dfbec:
            history=track+0x60+(get(8)&0xffffffff)*0x30
            evidence=[r.read(history+off,'<f')[0] for off in (8,16,20)]
            route=history_evidence_route(evidence,get(9)&0xffffffff)
            pc=dict(close=0x5dfc44,activate=0x5e003c,report=0x5dfc70)[route]
            stats['evidence']+=1
        elif address==0x5dfc70:
            consecutive=r.read(track+0x34,'<H')[0]
            cfg=r.read(obj+0x16608,'<Q')[0]
            put(26,get(19)&0xffffffff)
            put(8,history_delay(consecutive,r.read(cfg+0xe5f,'<B')[0]))
            if consecutive>=3:
                ptr=get(23)+2
                r.write(ptr,'<B',(r.read(ptr,'<B')[0]+1)&255)
            pc=0x5dfed4
            stats['delay']+=1
        elif address==0x5dfed4:
            put(25,0x25c)
            put(19,track+0x41)
            r.write(sp+0x60,'<Q',0)
            remaining=r.read(track+0x41,'<B')[0]
            consumed=consume_history(remaining,get(8)&255)
            if consumed is None:
                pc=0x5dff04
            else:
                r.write(track+0x41,'<B',consumed)
                put(8,consumed)
                pc=0x5dff48
            stats['consume']+=1
        else:
            cfg=r.read(obj+0x16608,'<Q')[0]
            height,width=r.read(obj+0x16524,'<2H')
            weak=has_weak_neighbor(r.read(sp+0x60,'<2f'),(width,height),r.read(cfg+12,'<f')[0],bytes(uc.mem_read(get(21),288*156)))
            pc=0x5dfde8 if weak else 0x5dfe90
            stats['weak']+=1
            stats['weak_found']+=int(weak)
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    addresses=(0x5df9f4,0x5dfb1c,0x5dfe04,0x5dfbec,0x5dfc70,0x5dfed4,0x5dfd3c)
    for address in addresses:
        if only is None or address in only:
            r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
