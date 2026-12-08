"""Whole detector report assembly audit with explicit native entry inputs."""
import struct
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_detection_store import DetectionStore
from touch_detector_reports import ReportProfile,DetectionReports,assemble_reports
from touch_detection_palm_map import map_cell


def install(r):
    stats=dict(calls=0,reports=0,palm_queries=0)
    def entry(uc,address,size,unused):
        obj,output,heatptr=(uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in range(3))
        cfg=r.read(obj+0x16608,'<Q')[0];frame=r.read(obj+0x16538,'<Q')[0]
        store=DetectionStore();store.records=[bytes(uc.mem_read(obj+0xf3e0+i*0x25c,0x25c)) for i in range(48)]
        store.active,store.allocated=r.read(obj+0x16520,'<2B');blobs=[bytes(uc.mem_read(obj+0xca58+i*0xb0,0xb0)) for i in range(48)]
        height,width=r.read(obj+0x16524,'<2H')
        profile=ReportProfile((width,height),r.read(obj+0xc590,'<256f'),r.read(obj+0xc98c,'<'+str(height)+'B'),
            r.read(obj+0x19632,'<H')[0],r.read(cfg+0xe5f,'<B')[0],r.read(cfg+0xe74,'<H')[0],*r.read(cfg+0xe6c,'<2f'),r.read(cfg+12,'<f')[0])
        reports=DetectionReports(bytes(uc.mem_read(output,4+48*52)));before=reports.count
        flag=r.read(frame+8,'<B')[0];mode=r.read(cfg+0xe94,'<B')[0];enabled=r.read(obj+0x16530,'<B')[0];gate=r.read(obj+0x19638,'<B')[0]
        spacing=r.read(cfg+0xe92,'<B')[0];shift=r.read(obj+0x1652e,'<B')[0]
        def lookup(record):
            stats['palm_queries']+=1
            if not enabled or (mode==1 and not flag) or gate:return False
            cell=map_cell(struct.unpack_from('<2f',record,0x60+record[0x259]*0x30),(width,height),spacing,shift)
            return cell is not None and bool(r.read(obj+0xaf80+cell,'<B')[0]) and (mode==0 or bool(r.read(obj+0xba78+cell,'<B')[0]))
        region=r.read(obj+0xc588,'<Q')[0]
        assemble_reports(store,blobs,reports,profile=profile,heat=bytes(uc.mem_read(heatptr,288*156)),labels=bytes(uc.mem_read(obj,288*156)),
            parents=bytes(uc.mem_read(obj+0xf0fa,256)),rows=bytes(uc.mem_read(r.read(obj+0xca28,'<Q')[0],256)),
            noise=r.read(obj+0x16532,'<H')[0],source=r.read(obj+0xf3de,'<B')[0],posture=r.read(obj+0x16580,'<B')[0],
            virtual_region=r.read(region,'<5B') if region else None,palm_lookup=lookup)
        def returned(uc,address,size,unused):
            uc.hook_del(handle)
            for name,ptr,expected in (('reports',output,bytes(reports.data)),('tracks',obj+0xf3e0,b''.join(store.records))):
                actual=bytes(uc.mem_read(ptr,len(expected)))
                assert actual==expected,(name,stats['calls'],[(hex(i),a,b) for i,(a,b) in enumerate(zip(actual,expected)) if a!=b][:12])
            assert r.read(obj+0x16520,'<2B')==(store.active,store.allocated)
            stats['calls']+=1;stats['reports']+=reports.count-before
        ret=uc.reg_read(arm.UC_ARM64_REG_LR);handle=uc.hook_add(UC_HOOK_CODE,returned,begin=ret,end=ret)
    r.uc.hook_add(UC_HOOK_CODE,entry,begin=0x5df8d0,end=0x5df8d0)
    return stats
