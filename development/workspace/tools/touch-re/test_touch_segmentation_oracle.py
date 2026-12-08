import os
import random
import struct
import unittest
from touch_segmentation import SegmentationProfile,segment_heat


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class SegmentationOracleTests(unittest.TestCase):
    def test_whole_initial_segmentation(self):
        from stock_runtime import StockRuntime
        from reference_touch_ccl_scan_hook import ENCODING_OFFSET,ENCODING_STEP
        from reference_touch_blob_moments_hook import STEP,FLOOR
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        r=StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj,heat,cfg=(r.alloc(n) for n in (0x19650,0xb900,0xe90))
        irregular=[]
        def callback(uc,address,size,unused):
            irregular.append(uc.reg_read(arm.UC_ARM64_REG_X2))
            uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
        r.uc.hook_add(UC_HOOK_CODE,callback,begin=0xc2a5e0,end=0xc2a5e0)
        rng=random.Random(20261108120)
        vectors=((-1,-1,0,1),(0,-1,-1,-1),(1,1,0,-1),(0,1,1,1))
        for case in range(2000):
            r.uc.mem_write(obj,bytes(0x19650))
            width,height=rng.randrange(1,13),rng.randrange(1,13)
            data=bytearray(rng.randbytes(288*16))
            # Weak synthetic signals at the physical boundary can make the
            # native unsigned neighbor read escape storage. Keep weak cases
            # interior; alternate cases exercise strong boundary contacts.
            if case%2:
                for y in range(height):
                    for x in range(width):
                        if x in (0,width-1) or y in (0,height-1):data[y*288+x]=255
            data=bytes(data);r.uc.mem_write(heat,data)
            noise=rng.randrange(100)
            r.write(obj+0x16524,'<2H',height,width);r.write(obj+0x16532,'<H',noise)
            r.write(obj+0x16608,'<Q',cfg)
            r.write(obj+0xf3cb,'<16b',*(v for vector in vectors for v in vector))
            signals=[rng.uniform(-.5,1.) for _ in range(256)]
            r.write(obj+0xc590,'<256f',*signals)
            r.write(cfg,'<4f',0.,1.,rng.uniform(-.5,.5) if case%2 else -.5,rng.uniform(-.5,.5))
            levels=[(rng.uniform(0.,.35),limit) for limit in (20,50,100)]
            r.write(cfg+0x10,'<I',len(levels))
            for i,(value,limit) in enumerate(levels):r.write(cfg+0x14+i*8,'<fI',value,limit)
            pixel_limit=rng.choice((0,1,10,100,65535));r.write(cfg+0xb6,'<H',pixel_limit)
            profile=SegmentationProfile(tuple((r.read(cfg+0x14+i*8,'<f')[0],limit) for i,(_,limit) in enumerate(levels)),
                0.,1.,r.read(obj+0xc590,'<256f'),*r.read(cfg+8,'<2f'),pixel_limit,
                ENCODING_OFFSET,ENCODING_STEP,STEP,FLOOR,vectors,48,720)
            result=segment_heat(data,width=width,height=height,noise=noise,profile=profile)
            irregular.clear();returned=r.call(0x5d9e64,obj,heat)
            self.assertEqual(returned,result.status,('return',case))
            self.assertEqual(irregular,[0x33] if result.irregular else [],('irregular',case))
            self.assertEqual(r.read(obj+0x19628,'<i')[0],result.boundary_error or 0,('error',case))
            scan=result.scan
            self.assertEqual(r.read(obj+0xc578,'<f')[0],scan.baseline,('baseline',case))
            self.assertEqual(bytes(r.uc.mem_read(obj,len(scan.labels))),scan.labels,('labels',case))
            self.assertEqual(bytes(r.uc.mem_read(obj+0xf0fa,49)),scan.roots[:49],('roots',case))
            self.assertEqual(r.read(obj+0xf3dc,'<H')[0],scan.visited if scan.finalized else 0,('pixels',case))
            self.assertEqual(r.read(obj+0xf3de,'<B')[0],scan.active_count,('active',case))
            expected=bytearray(48*0xb0)
            for index,blob in enumerate(scan.components):
                p=index*0xb0
                struct.pack_into('<8f',expected,p,*blob.moments)
                struct.pack_into('<4H3H',expected,p+0x30,*blob.bounds,blob.count,blob.max_count,blob.index)
                struct.pack_into('<4B',expected,p+0x40,blob.state,blob.label,index+1,0)
                expected[p+0x4c]=blob.minimum
            self.assertEqual(bytes(r.uc.mem_read(obj+0xca58,len(expected))),expected,('blobs',case))
