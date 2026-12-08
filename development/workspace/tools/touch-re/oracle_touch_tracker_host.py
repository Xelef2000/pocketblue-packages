"""Complete visible-host-frame audit for the fixed stitched topology."""
import struct
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_tracker_host import tracker_contacts


def install(r):
    stats=dict(frames=0,contacts=0)
    current=[];wrapped=[False]
    def entry(uc,address,size,unused):
        output=uc.reg_read(arm.UC_ARM64_REG_X1)
        pointer=r.read(output,'<Q')[0]
        current[:]=tracker_contacts(bytes(uc.mem_read(pointer,484)))
        if not wrapped[0]:
            old=r.callbacks['research_receive_touch_reports']
            def receive(this,pointer,count,*args):
                actual=[]
                for i in range(count):
                    raw=bytes(r.uc.mem_read(pointer+i*31,31))
                    identifier,state=struct.unpack_from('<HB',raw,2)
                    x,y,sx,sy,angle=struct.unpack_from('<4iH',raw,5)
                    actual.append(dict(id=identifier,state=state,x=x,y=y,size_x=sx,size_y=sy,angle_degrees=angle))
                assert actual==current,(stats['frames'],actual,current)
                stats['frames']+=1;stats['contacts']+=count
                return old(this,pointer,count,*args)
            r.callbacks['research_receive_touch_reports']=receive
            wrapped[0]=True
    r.uc.hook_add(UC_HOOK_CODE,entry,begin=0x395b60,end=0x395b60)
    return stats
