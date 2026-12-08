"""Detector stage dispatch, failure cleanup and irregular-event selection."""
from unicorn import UC_HOOK_CODE,arm64_const as arm


def install_reference_touch_detection_process(r):
    gates={0x5d9860:(0x5d986c,True),0x5d9870:(0x5d987c,True),0x5d9880:(0x5d9888,False),0x5d988c:(0x5d9898,True),0x5d989c:(0x5d98a4,False),0x5d98a8:(0x5d9920,True)}
    stats=dict(stages={},failures=0,cleared=0,events=0,success=0)
    def bridge(uc,address,size,unused):
        def get(i):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
        def put(i,v):uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
        obj,frame=get(19),get(20)
        if address in gates:
            stats['stages'][hex(address)]=stats['stages'].get(hex(address),0)+1
            if get(0)&0xffffffff:
                stats['failures']+=1
                r.write(frame+0xaf84,'<B',0);r.write(frame+0xaf80,'<B',0)
                if not r.read(obj+0xca56,'<B')[0]:
                    uc.mem_write(obj+0xca30,b'\xff'*38);stats['cleared']+=1
                put(0,obj);put(1,frame+0xb6a4);put(2,0x33);pc=0x5d98ec
            else:
                pc,frame_arg=gates[address];put(0,obj)
                if frame_arg:put(1,frame)
        else:
            stats['success']+=1;pc=0x5d9950
            if r.read(frame+0xaf84,'<B')[0]==1 and r.read(frame+0xaf86,'<B')[0]==1:
                put(0,obj);put(1,frame+0xb6a4);put(2,0x34);pc=0x5d994c;stats['events']+=1
        uc.reg_write(arm.UC_ARM64_REG_PC,pc)
    for address in (*gates,0x5d9924):r.uc.hook_add(UC_HOOK_CODE,bridge,begin=address,end=address)
    return stats
