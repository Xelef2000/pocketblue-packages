import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class DetectionPaddingTests(unittest.TestCase):
    def test_whole_padded_center_and_temporary_labels(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_padding_hook import install_reference_touch_detection_padding
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in runtimes:
            obj,track,heat,settings,region=[r.alloc(n) for n in (0x19650,0x260,288*156,16,16)]
            r.write(r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance'),'<B',1)
        stats=install_reference_touch_detection_padding(runtimes[1])
        rng=random.Random(2026110865)
        a=runtimes[0]
        for case in range(5000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj))
            blob=obj+0xca58+rng.randrange(48)*0xb0
            a.write(obj+0x16524,'<2H',16,16)
            a.write(obj+0xc570,'<Q',settings)
            a.write(obj+0xc588,'<Q',region)
            a.write(region,'<5B',rng.randrange(3),0,20,0,20)
            a.write(track,'<2f',rng.randrange(30),rng.randrange(30))
            a.write(obj+0x16534,'<B',rng.randrange(3))
            a.write(settings+8,'<H',rng.randrange(256))
            a.write(obj+0xc580,'<f',rng.choice([0.,.1,.5,1.,2.]))
            a.write(obj+0xc590,'<256f',*[rng.choice([0.,.01,.1,.5,1.]) for _ in range(256)])
            a.uc.mem_write(obj+0xf0fa,bytes(rng.randrange(4) for _ in range(256)))
            a.write(blob+0x41,'<B',rng.randrange(4))
            border=rng.choice([0,1,2])
            a.write(blob+0x49,'<B',border)
            left,top=rng.randrange(1,12),rng.randrange(1,12)
            right,bottom=left+rng.randrange(3),top+rng.randrange(3)
            if border==1:
                left,top=rng.choice([0,left]),rng.choice([0,top])
                right,bottom=rng.choice([15,right]),rng.choice([15,bottom])
            a.write(blob+0x30,'<4H',left,top,right,bottom)
            for y in range(16):
                a.uc.mem_write(obj+y*288,bytes(rng.choice([0,0,1,2,3,255]) for _ in range(16)))
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            for r in runtimes:
                r.uc.mem_write(obj,before)
                r.call(0x5e28c0,obj,blob,track,heat)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        for key in ('calls','virtual','selected','padding','marked'): self.assertGreater(stats[key],0,key)
        self.assertEqual(stats['native_fallback'],0)
