"""Read-only whole detector-to-tracker preparation audit with retained crop state."""
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_tracker_detected import TrackerDetectedProfile,TrackerDetectedState


def profile_from_native(r,obj):
    read=lambda ptr,fmt:r.read(ptr,fmt)[0]
    cfg=read(obj+0x40,'<Q');topology=read(obj+0x48,'<I')
    geometry=dict(pitches=r.read(cfg+0x40,'<2f'),lengths=r.read(cfg+0x28,'<2f'),
        counts=r.read(cfg+0x54,'<2H'),edge_counts=r.read(cfg+0x70,'<2H'),edge_pitches=r.read(cfg+0x60,'<2d'),
        flips=r.read(cfg+0x48,'<2B'),topology=topology,seam_axis=read(obj+0x58,'<I'),
        seam_threshold=read(obj+0x64,'<f'),seam_index=read(obj+0x68,'<H'),seam_origin=read(obj+0x6c,'<f'))
    ratio=r.symbol('_ZZN11AspectRatio8InstanceEvE9mInstance')
    aspect=dict(scales=r.read(ratio,'<2f'),origins=r.read(ratio+8,'<2f'),lengths=r.read(ratio+24,'<2f'),enabled=read(ratio+32,'<B'))
    region_axis,region_length=0,0.
    if topology==2:
        managers=read(r.symbol('_ZN17ProjectTuningMngr25mppProjectTuningMngrArrayE'),'<Q')
        manager=read(managers+16,'<Q');region_axis=read(manager+0x75,'<B');region_length=read(manager+0x18+region_axis*4,'<f')
    stretch_cfg=read(obj+16,'<Q');stretch=None
    if read(stretch_cfg+0x4c,'<B')==1:
        inputs=obj+0x70
        stretch=dict(coefficients=(r.read(stretch_cfg+0xc,'<8f'),r.read(stretch_cfg+0x2c,'<8f')),
            panel_lengths=r.read(inputs+8,'<2f'),total_lengths=r.read(inputs,'<2f'),gap=read(inputs+0x10,'<f'),
            stitch_axis=read(inputs+0x14,'<B'),topology=read(inputs+0x16,'<B'),stitched=read(inputs+0x17,'<B'),
            region_axis=region_axis,region_length=region_length,gain=read(0xe5ee0,'<d'),offset=read(0x292378,'<d'))
    crop_cfg=read(obj+0x30,'<Q')
    crop=dict(lengths=r.read(cfg+0x18,'<2f'),thresholds=r.read(crop_cfg+4,'<4f'),allowance=read(crop_cfg+20,'<f'),enabled=read(crop_cfg+24,'<B'))
    weak=read(obj+0x50,'<Q');mode=read(weak,'<B');count=read(weak+0x110,'<I')
    assert mode not in (0,2) or 1<=count<=256
    thresholds=r.read(read(obj+8,'<Q'),'<'+str(count-1)+'f') if mode in (0,2) else ()
    return TrackerDetectedProfile(geometry,aspect,r.read(obj+0x1c,'<2f'),read(obj+0x24,'<f'),read(obj+0x28,'<f'),
        read(obj+0x2c,'<B'),read(obj+0x2d,'<B'),r.read(read(obj+0xa0,'<Q'),'<2f') if read(obj+0xa9,'<B') else (),
        read(obj+0xaa,'<B'),topology,region_axis,region_length,stretch,crop,read(obj+0x38,'<H'),mode,thresholds,
        bytes(r.uc.mem_read(weak+0x1e4,256)) if mode not in (0,2) else b'')


def install(r):
    stats=dict(calls=0,reports=0,initial_imports=0)
    states={}
    def entry(uc,address,size,unused):
        obj,frame=(uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in range(2))
        read=lambda ptr,fmt:r.read(ptr,fmt)[0]
        if obj not in states:
            states[obj]=TrackerDetectedState(read(obj+0x98,'<B'));stats['initial_imports']+=1
        state=states[obj]
        assert state.dropped==read(obj+0x98,'<B'),('entry-state',stats['calls'])
        base=read(frame+8,'<Q');count=read(frame+0x10,'<B')
        reports=[bytes(uc.mem_read(base+i*52,52)) for i in range(count)]
        incoming=state.prepare(reports,profile=profile_from_native(r,obj),noise=r.read(read(frame,'<Q'),'<256H'),single=read(frame+0x18,'<B'))
        def returned(uc,address,size,unused):
            uc.hook_del(handle)
            assert bytes(uc.mem_read(base,count*52))==b''.join(incoming),('reports',stats['calls'])
            assert read(obj+0x98,'<B')==state.dropped
            assert read(frame+0x1e,'<B')==state.dropped
            assert read(obj+0x3a,'<B')==count
            stats['calls']+=1;stats['reports']+=count
        ret=uc.reg_read(arm.UC_ARM64_REG_LR)
        handle=uc.hook_add(UC_HOOK_CODE,returned,begin=ret,end=ret)
    r.uc.hook_add(UC_HOOK_CODE,entry,begin=0x5b9764,end=0x5b9764)
    return stats
