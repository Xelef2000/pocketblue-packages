import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class VirtualHeatTests(unittest.TestCase):
    def test_whole_virtual_heat(self):
        from stock_runtime import StockRuntime
        from reference_touch_virtual_heat_hook import install_reference_touch_virtual_heat
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in runtimes:frame=r.alloc(0xb900)
        stats=install_reference_touch_virtual_heat(runtimes[1]);rng=random.Random(2026110893);a=runtimes[0]
        for case in range(5000):
            before=rng.randbytes(a.heap-frame)
            x,y=rng.randrange(256),rng.choice([0,1,2,72,153,154,155,156,157,255])
            for r in runtimes:
                r.uc.mem_write(frame,before)
                shared=r.symbol('_ZZN25TouchProcessingSharedData8InstanceEvE8instance')
                r.write(shared,'<B',case%4);r.write(shared+0x2b,'<2B',x,y)
                r.write(r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance'),'<B',1)
                r.write(frame+0xaf80,'<B',case%3);r.call(0x5d0b68,0,frame)
            self.assertEqual(bytes(a.uc.mem_read(frame,a.heap-frame)),bytes(runtimes[1].uc.mem_read(frame,a.heap-frame)),case)
        self.assertEqual(stats['calls'],5000);self.assertEqual(stats['native_fallback'],0);self.assertGreater(stats['cells'],0)
