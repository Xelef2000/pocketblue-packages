"""Input assembly traversal and report dispatch; native call sites remain."""
from unicorn import UC_HOOK_CODE, arm64_const as arm


def install_reference_touch_detection_fill_routing(r):
    stats=dict(iterations=0,visited=0,limit=0,slots=0,current=0,history=0,held=0,free=0,other=0,
               split=0,single=0,peaks=0,skipped=0,held_position=0,palm=0,clear=0)
    def bridge(uc,address,size,unused):
        def get(i): return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def put(i,v): uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v&0xffffffffffffffff)
        obj,slot=get(20),get(22)
        sp=uc.reg_read(arm.UC_ARM64_REG_SP)
        if address==0x5df968:
            slot+=1
            put(22,slot)
            pc=0x5df978 if (get(28)&0xffffffff)+(get(19)&255)>(slot&0xffffffff) else 0x5e0064
            stats['iterations']+=1
        elif address==0x5df978:
            stats['visited']+=1
            if slot==47 or r.read(get(23),'<B')[0]>33:
                stats['limit']+=1
                pc=0x5e0064
            else:
                base=obj+slot*0x25c
                track=base+0xf3e0
                status=r.read(track+0x3c,'<I')[0]
                put(25,0)
                r.write(sp+0x58,'<Q',track+0x259)
                stats['slots']+=1
                if status>4:
                    pc=0x5dff94
                    stats['other']+=1
                else:
                    index=r.read(track+0x259,'<B')[0]
                    put(8,index)
                    put(9,r.read(track+0x78+index*0x30,'<I')[0])
                    put(24,track)
                    pc={0:0x5df964,1:0x5df9e8,2:0x5dfb1c,3:0x5dff94,4:0x5dfbc0}[status]
                    stats[{0:'free',1:'current',2:'history',3:'other',4:'held'}[status]]+=1
        elif address==0x5dfa20:
            split=get(19)>1
            pc=0x5dfa28 if split else 0x5dfca0
            stats['split' if split else 'single']+=1
        elif address==0x5dfa88:
            enabled=r.read(obj+get(21),'<B')[0]!=0
            pc=0x5dfa90 if enabled else 0x5dfadc
            stats['peaks' if enabled else 'skipped']+=1
        elif address in (0x5dfad0,0x5dfadc):
            if address==0x5dfadc:
                put(24,(get(24)+1)&0xffffffff)
            peak=get(23)
            if peak>7:
                pc=0x5dfb00
            else:
                peak+=1
                put(23,peak)
                put(25,get(25)+8)
                put(21,get(21)+6)
                pc=0x5dfa88 if (get(19)&0xffffffff)+(get(24)&255)>(peak&0xffffffff) else 0x5dfb00
        elif address==0x5dfbc0:
            track=obj+slot*0x25c+0xf3e0
            remaining=r.read(track+0x41,'<B')[0]
            delay=max(remaining-1,0)
            if remaining:
                r.write(track+0x41,'<B',delay)
            index=(get(8)-delay+10)%10
            position=r.read(track+0x60+index*0x30,'<Q')[0]
            put(25,track+0x41)
            put(26,get(19)&0xffffffff)
            put(19,delay)
            put(8,position)
            r.write(sp+0x60,'<Q',position)
            pc=0x5dfd3c
            stats['held_position']+=1
        else:
            palm=get(0)&1
            pc=0x5dfde8 if palm else 0x5dfea0
            stats['palm' if palm else 'clear']+=1
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x5df968,0x5df978,0x5dfa20,0x5dfa88,0x5dfad0,0x5dfadc,0x5dfbc0,0x5dfe9c):
        r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
