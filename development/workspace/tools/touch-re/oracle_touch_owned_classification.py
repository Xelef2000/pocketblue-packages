"""Whole owned class-pass audit, including palm lookup and inline map writes."""
import struct
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_detection_store import DetectionStore
from touch_owned_classification import classify_tracks
from touch_detection_palm_map import map_cell
from touch_detection_palm_write import cells
from oracle_touch_class_policy import read_policy


def install(r):
    stats=dict(calls=0,tracks=0,palm_queries=0,palm_writes=0,cells=0)
    def entry(uc,address,size,unused):
        obj=uc.reg_read(arm.UC_ARM64_REG_X0);cfg=r.read(obj+0x16608,'<Q')[0];frame=r.read(obj+0x16538,'<Q')[0]
        store=DetectionStore();store.records=[bytes(uc.mem_read(obj+0xf3e0+i*0x25c,0x25c)) for i in range(48)]
        store.active,store.allocated=r.read(obj+0x16520,'<2B');blobs=[bytes(uc.mem_read(obj+0xca58+i*0xb0,0xb0)) for i in range(48)]
        first=bytearray(uc.mem_read(obj+0xaf80,2808));second=bytearray(uc.mem_read(obj+0xba78,2808))
        remaining=r.read(obj+0x1652f,'<B')[0];enabled=r.read(obj+0x16530,'<B')[0]
        flag=r.read(frame+8,'<B')[0];mode=r.read(cfg+0xe94,'<B')[0];gated=r.read(obj+0x19638,'<B')[0]
        height,width=r.read(obj+0x16524,'<2H');spacing=r.read(cfg+0xe92,'<B')[0];shift=r.read(obj+0x1652e,'<B')[0]
        def lookup(record):
            stats['palm_queries']+=1
            if not enabled or (mode==1 and not flag) or gated:return False
            position=struct.unpack_from('<2f',record,0x60+record[0x259]*0x30)
            cell=map_cell(position,(width,height),spacing,shift)
            return cell is not None and bool(first[cell]) and (mode==0 or bool(second[cell]))
        def write(blob,flag):
            nonlocal remaining
            if not enabled:return
            stats['palm_writes']+=1;remaining=(r.read(obj+0x1652c,'<H')[0]//10)&255
            for cell in cells(struct.unpack_from('<4H',blob,0x30),shift,
                    lambda x,y:r.read(obj+y*288+x,'<B')[0],lambda label:r.read(obj+0xf0fa+label,'<B')[0],blob[0x41]):
                first[cell]=remaining;second[cell]=flag;stats['cells']+=1
        region=r.read(obj+0xc588,'<Q')[0]
        classify_tracks(store,blobs,profile=read_policy(r,obj),signals=r.read(obj+0xc590,'<256f'),posture=r.read(obj+0x16580,'<B')[0],
            high_noise=r.read(obj+0x16534,'<B')[0],frame_flag=flag,frame_position=r.read(frame,'<2f'),
            detection_count=r.read(obj+0xf3de,'<B')[0],virtual_region=r.read(region,'<5B') if region else None,palm_lookup=lookup,palm_write=write)
        def returned(uc,address,size,unused):
            uc.hook_del(handle)
            actual=bytes(uc.mem_read(obj+0xf3e0,48*0x25c));expected=b''.join(store.records)
            assert actual==expected,('records',stats['calls'],[(i//0x25c,hex(i%0x25c),a,b) for i,(a,b) in enumerate(zip(actual,expected)) if a!=b][:12])
            assert bytes(uc.mem_read(obj+0xaf80,2808))==bytes(first),('first',stats)
            assert bytes(uc.mem_read(obj+0xba78,2808))==bytes(second),('second',stats)
            assert r.read(obj+0x1652f,'<B')[0]==remaining
            stats['calls']+=1;stats['tracks']+=store.allocated
        ret=uc.reg_read(arm.UC_ARM64_REG_LR);handle=uc.hook_add(UC_HOOK_CODE,returned,begin=ret,end=ret)
    r.uc.hook_add(UC_HOOK_CODE,entry,begin=0x5de294,end=0x5de294)
    return stats
