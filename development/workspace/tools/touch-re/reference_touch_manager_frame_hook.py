"""Frame detection gates, project selection and transition dispatch."""
from unicorn import UC_HOOK_CODE,arm64_const as arm


def install_reference_touch_manager_frame(r):
    projects=r.symbol('_ZN17ProjectTuningMngr25mppProjectTuningMngrArrayE')
    severity=r.symbol('g_EosTraceLoggingSeverity')
    stats=dict(calls=0,detection=0,cleared=0,projects=0,errors=0,transitions=0)
    def bridge(uc,address,size,unused):
        def get(i):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def put(i,v):uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
        obj,frame=get(20),get(19)
        if address==0x5d0808:
            stats['calls']+=1;r.write(frame+0xb768,'<B',0)
            if r.read(frame+0xb75d,'<B')[0]==1:
                put(0,obj);put(1,frame);pc=0x5d0828;stats['detection']+=1
            elif not r.read(frame+0xb75c,'<B')[0]:
                if r.read(severity,'<i')[0]>4:pc=0x5d0838
                else:r.write(frame+0xaf84,'<B',0);pc=0x5d08f4
                stats['cleared']+=1
            else:pc=0x5d08f4
        elif address==0x5d08f4:
            index=r.read(obj+0x19768,'<I')[0];array=r.read(projects,'<Q')[0]
            put(0,r.read(array+index*8,'<Q')[0]);put(1,get(23));put(2,frame);put(3,get(21));put(4,get(22))
            stats['projects']+=1;pc=0x5d0920
        elif address==0x5d0924:
            result=get(0)&0xffffffff;put(22,result)
            r.write(get(21)+8,'<I',r.read(frame+0xb7cc,'<I')[0])
            pc=0x5d0960 if result else 0x5d0934
            stats['errors']+=bool(result)
        else:
            pc=0x5d0960
            if get(0)&1:
                put(0,obj);put(1,frame);pc=0x5d095c;stats['transitions']+=1
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (0x5d0808,0x5d08f4,0x5d0924,0x5d0950):r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
