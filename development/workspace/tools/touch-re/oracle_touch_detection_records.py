"""Read-only composed feature-stage oracle on saved recordings."""
import struct
from unicorn import UC_HOOK_CODE,arm64_const as arm
from touch_segmentation import SegmentationProfile,segment_heat
from touch_owned_features import FeatureProfile,extract_features
from touch_owned_classifier import classify_features
from oracle_touch_classifier_profile import classifier_profile
from touch_detection_store import encode_detection_blob
from reference_touch_ccl_scan_hook import ENCODING_OFFSET,ENCODING_STEP
from reference_touch_blob_moments_hook import STEP,FLOOR
from touch_detection_palm_map import unsigned_coordinate


def feature_profile(r,obj):
    cfg=r.read(obj+0x16608,'<Q')[0]
    border_cfg=r.read(obj+0x16618,'<Q')[0]
    radius_cfg=r.read(obj+0x19600,'<Q')[0]
    sizes=tuple(unsigned_coordinate(r.read(cfg+offset,'<f')[0])&255 for offset in (0x4a0,0x4a4,0x4a8))
    counts=tuple(unsigned_coordinate(r.read(cfg+offset,'<f')[0])&255 for offset in (0x4ac,0x4b0,0x4b4))
    return FeatureProfile(r.read(cfg+0xb4,'<H')[0],*r.read(cfg+0xe80,'<2H'),r.read(border_cfg+4,'<f')[0],
        r.read(obj+0x16640,'<I')[0],r.read(obj+0x16605,'<B')[0],r.read(obj+0x165ea,'<H')[0],
        r.read(obj+0x165d0,'<2f'),r.read(radius_cfg+4,'<f')[0],r.read(cfg+0xcc,'<f')[0],
        r.read(cfg+0xd0,'<3f'),r.read(cfg+0xdc,'<i')[0],r.read(cfg+0xe0,'<f')[0],
        r.read(cfg+0xf4,'<f')[0],r.read(cfg+0xbc,'<f')[0],r.read(cfg+0xe8,'<3f'),
        r.read(cfg+0xf8,'<f')[0],r.read(cfg+0xfc,'<2f'),r.read(obj+0x16604,'<B')[0],
        unsigned_coordinate(r.read(cfg+0x49c,'<f')[0])&65535,tuple(zip(counts,sizes)),r.read(cfg+0x4b8,'<2f'),10,16,240,r.read(cfg+12,'<f')[0])


def install(r):
    scans={};features={};stats=dict(calls=0,blobs=0,normal=0,large=0,rejected=0,errors=0,classifications=0,scored=0)
    def entry(uc,address,size,unused):
        obj,heat=(uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_X0,arm.UC_ARM64_REG_X1))
        height,width=r.read(obj+0x16524,'<2H')
        if address==0x5da890:
            region=r.read(obj+0xc588,'<Q')[0]
            owned=features.pop(obj)
            classified=classify_features(owned,signals=r.read(obj+0xc590,'<256f'),
                profile=classifier_profile(r,obj),height=height,high_noise=r.read(obj+0x16534,'<B')[0],
                palm_active=r.read(obj+0x16580,'<B')[0],bias=r.read(obj+0x19634,'<f')[0],
                virtual_region=r.read(region,'<5B') if region else None)
            def classification_returned(uc,address,size,unused):
                uc.hook_del(classification_handle)
                assert uc.reg_read(arm.UC_ARM64_REG_X0)==0
                for blob in classified.blobs:
                    assert bytes(uc.mem_read(obj+0xca58+blob.index*0xb0+0xa0,16))==struct.pack('<4f',*blob.scores),('scores',stats['classifications'],blob.index)
                assert r.read(obj+0xca30,'<'+str(len(classified.occupied_rows))+'H')==classified.occupied_rows
                assert r.read(obj+0xca56,'<2B')==(int(classified.occupied),)*2
                scores={blob.index:blob.scores for blob in classified.blobs}
                for index,feature in enumerate(owned.blobs):
                    expected=encode_detection_blob(feature,scores.get(index,(0.,)*4))
                    actual=bytes(uc.mem_read(obj+0xca58+index*0xb0,0xb0))
                    assert actual==expected,('record',stats['classifications'],index,[(i,a,b) for i,(a,b) in enumerate(zip(actual,expected)) if a!=b][:12])
                stats['classifications']+=1;stats['scored']+=len(classified.blobs)
            ret=uc.reg_read(arm.UC_ARM64_REG_LR)
            classification_handle=uc.hook_add(UC_HOOK_CODE,classification_returned,begin=ret,end=ret)
            return
        cfg=r.read(obj+0x16608,'<Q')[0]
        if address==0x5d9e64:
            count=r.read(cfg+0x10,'<I')[0]
            profile=SegmentationProfile(tuple(r.read(cfg+0x14+i*8,'<fI') for i in range(count)),
                *r.read(cfg,'<2f'),r.read(obj+0xc590,'<256f'),*r.read(cfg+8,'<2f'),r.read(cfg+0xb6,'<H')[0],
                ENCODING_OFFSET,ENCODING_STEP,STEP,FLOOR,tuple(r.read(obj+0xf3cb+i*4,'<4b') for i in range(4)),48,720)
            scans[obj]=segment_heat(bytes(uc.mem_read(heat,288*(height+1))),width=width,height=height,
                noise=r.read(obj+0x16532,'<H')[0],profile=profile).scan
            return
        scan=scans.pop(obj)
        pen=r.read(heat+0xb760,'<2f') if any(r.read(obj+0x16548,'<2B')) else None
        result=extract_features(scan,width=width,height=height,profile=feature_profile(r,obj),
            palm_active=r.read(obj+0x16580,'<B')[0],pen_position=pen)
        features[obj]=result
        previous_error=r.read(obj+0x19628,'<i')[0]
        def returned(uc,address,size,unused):
            uc.hook_del(handle)
            assert uc.reg_read(arm.UC_ARM64_REG_X0)==result.status,('status',stats['calls'])
            assert r.read(obj+0x19628,'<i')[0]==(result.boundary_error if result.boundary_error is not None else previous_error)
            assert r.read(obj+0xf3de,'<B')[0]==result.active_count,('active',stats['calls'])
            assert bytes(uc.mem_read(obj+0xf0fa,49))==result.roots[:49]
            assert r.read(obj+0xf3cb,'<16b')==tuple(v for vector in result.vectors for v in vector),('vectors',stats['calls'])
            for index,feature in enumerate(result.blobs):
                p=obj+0xca58+index*0xb0;blob=feature.component
                fields=[(0x24,'<2f',feature.position),(0x2c,'<f',(feature.radius,)),
                    (0x3e,'<h',(feature.angle,)),(0x40,'<2B',(blob.state,blob.label)),
                    (0x43,'<B',(feature.forced,)),(0x44,'<I4B',(feature.border,*feature.flags)),
                    (0x4d,'<3B',(len(feature.peaks),feature.active_peaks,feature.pen_rejected)),
                    (0x20,'<f',(feature.halo_sum,)),(0x8c,'<2f',feature.shape),(0x94,'<f',(feature.halo,)),
                    (0x98,'<6B',tuple(value for pair in feature.topography for value in pair)),(0x9e,'<H',(feature.area,))]
                for offset,fmt,expected in fields:
                    actual=r.read(p+offset,fmt)
                    assert struct.pack(fmt,*actual)==struct.pack(fmt,*expected),('field',stats['calls'],index,hex(offset),actual,expected)
                for peak_index,peak in enumerate(feature.peaks):
                    assert r.read(p+0x50+peak_index*6,'<2HB')==tuple(peak),('peak',stats['calls'],index,peak_index)
                stats['blobs']+=1
                if feature.forced:stats['large']+=1
                elif blob.state==5:stats['rejected']+=1
                elif blob.state==1:stats['normal']+=1
            stats['calls']+=1;stats['errors']+=bool(result.status)
        ret=uc.reg_read(arm.UC_ARM64_REG_LR)
        handle=uc.hook_add(UC_HOOK_CODE,returned,begin=ret,end=ret)
    for address in (0x5d9e64,0x5da0a0,0x5da890):r.uc.hook_add(UC_HOOK_CODE,entry,begin=address,end=address)
    return stats
