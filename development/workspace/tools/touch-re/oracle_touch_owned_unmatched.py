"""Whole unmatched/tap audit with owned storage and read-only native entry inputs."""
import struct
from collections import Counter
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_detection_store import DetectionStore
from touch_detection_palm_map import map_cell
from touch_owned_unmatched import TapProfile,TapContext,handle_unmatched


def install(r):
    stats=dict(calls=0,actions=Counter(),reasons=Counter(),palm_queries=0)
    def entry(uc,address,size,unused):
        obj=uc.reg_read(arm.UC_ARM64_REG_X0);cfg=r.read(obj+0x16608,'<Q')[0];frame=r.read(obj+0x16538,'<Q')[0]
        store=DetectionStore();store.records=[bytes(uc.mem_read(obj+0xf3e0+i*0x25c,0x25c)) for i in range(48)]
        store.active,store.allocated=r.read(obj+0x16520,'<2B')
        context=TapContext(r.read(obj+0x19638,'<B')[0])
        profile=TapProfile(r.read(cfg+0x8d8,'<B')[0],tuple(bytes(uc.mem_read(cfg+off,20)) for off in (0xe30,0xe44)),r.read(cfg+0xe60,'<B')[0])
        flag=r.read(frame+8,'<B')[0];mode=r.read(cfg+0xe94,'<B')[0];enabled=r.read(obj+0x16530,'<B')[0]
        height,width=r.read(obj+0x16524,'<2H');spacing=r.read(cfg+0xe92,'<B')[0];shift=r.read(obj+0x1652e,'<B')[0]
        def lookup(record,gate):
            stats['palm_queries']+=1
            if not enabled or (mode==1 and not flag) or gate:return False
            position=struct.unpack_from('<2f',record,0x60+record[0x259]*0x30)
            cell=map_cell(position,(width,height),spacing,shift)
            return cell is not None and bool(r.read(obj+0xaf80+cell,'<B')[0]) and (mode==0 or bool(r.read(obj+0xba78+cell,'<B')[0]))
        region=r.read(obj+0xc588,'<Q')[0]
        actions=handle_unmatched(store,profile=profile,context=context,posture=r.read(obj+0x16580,'<B')[0],frame_flag=flag,
            detection_count=r.read(obj+0xf3de,'<B')[0],signals=r.read(obj+0xc590,'<256f'),
            virtual_region=r.read(region,'<5B') if region else None,palm_lookup=lookup)
        def returned(uc,address,size,unused):
            uc.hook_del(handle)
            actual=bytes(uc.mem_read(obj+0xf3e0,48*0x25c));expected=b''.join(store.records)
            assert actual==expected,('records',stats['calls'],[(i//0x25c,hex(i%0x25c),a,b) for i,(a,b) in enumerate(zip(actual,expected)) if a!=b][:12])
            assert r.read(obj+0x16520,'<2B')==(store.active,store.allocated)
            assert r.read(obj+0x19638,'<B')[0]==context.palm_gate
            stats['calls']+=1;stats['actions'].update(a[1] for a in actions);stats['reasons'].update(a[2] for a in actions if a[2])
        ret=uc.reg_read(arm.UC_ARM64_REG_LR);handle=uc.hook_add(UC_HOOK_CODE,returned,begin=ret,end=ret)
    r.uc.hook_add(UC_HOOK_CODE,entry,begin=0x5de180,end=0x5de180)
    return stats
