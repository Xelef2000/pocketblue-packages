"""Prepare detected/tracked assignment coordinates; native solver callbacks remain."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_detection_match_input import assignment_position


def install_reference_touch_detection_match_input(r):
    stats=dict(calls=0,blobs=0,tracks=0,skipped_blobs=0,skipped_tracks=0,exhausted=0)
    def bridge(uc,address,size,unused):
        obj=uc.reg_read(arm.UC_ARM64_REG_X19)
        sp=uc.reg_read(arm.UC_ARM64_REG_SP)
        fp=uc.reg_read(arm.UC_ARM64_REG_X29)
        scale=r.read(obj+0x165d0,'<2f')
        blob_count=uc.reg_read(arm.UC_ARM64_REG_W1)&255
        track_count=uc.reg_read(arm.UC_ARM64_REG_W15)&255
        def prepare(count,is_blob):
            index=accepted=0
            output=r.read(sp+(8 if is_blob else 0),'<Q')[0]
            mapping=sp+0x70 if is_blob else fp-0x40
            while accepted<count:
                ptr=obj+(0xca58+index*0xb0 if is_blob else 0xf3e0+index*0x25c)
                eligible=(bool(r.read(ptr+0x41,'<B')[0]) and r.read(ptr+0x40,'<B')[0]&254!=4) if is_blob else r.read(ptr+0x3c,'<I')[0] in (1,2)
                if eligible:
                    position=r.read(ptr+(0x24 if is_blob else 0),'<2f')
                    motion=None if is_blob else r.read(ptr+0x1c,'<2f')
                    r.write(output+accepted*4,'<2H',*assignment_position(position,scale,motion))
                    r.write(mapping+accepted,'<B',index)
                    accepted+=1
                    stats['blobs' if is_blob else 'tracks']+=1
                else:
                    stats['skipped_blobs' if is_blob else 'skipped_tracks']+=1
                    if index>=47:
                        return False
                index+=1
            return True
        stats['calls']+=1
        okay=prepare(blob_count,True)
        if okay:
            if blob_count: track_count=r.read(obj+0x16520,'<B')[0]
            okay=prepare(track_count,False)
        stats['exhausted']+=int(not okay)
        uc.reg_write(arm.UC_ARM64_REG_PC,0x5de0e8 if okay else 0x5de134)
    r.uc.hook_add(UC_HOOK_CODE,bridge,begin=0x5ddf44,end=0x5ddf44)
    return stats
