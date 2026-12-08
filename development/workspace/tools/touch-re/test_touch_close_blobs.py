import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class CloseBlobsTests(unittest.TestCase):
    def test_whole_pair_grouping(self):
        from stock_runtime import StockRuntime
        from reference_touch_close_blobs_hook import install_reference_touch_close_blobs
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in runtimes:obj,reports,settings=[r.alloc(n) for n in (0x19650,48*0x34+16,16)]
        stats=install_reference_touch_close_blobs(runtimes[1])
        rng=random.Random(2026110872)
        a=runtimes[0]
        for case in range(5000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj))
            count=rng.choice([34,42,48]) if case%20==0 else rng.randrange(21)
            a.write(obj+0xc570,'<Q',settings)
            a.write(settings,'<f',rng.choice([0.,1.,2.,10.,100.]))
            a.write(reports,'<B',count)
            for i in range(count):
                report=reports+4+i*0x34
                a.write(report,'<2f',i*100. if count>20 else rng.randrange(10),rng.randrange(10))
                a.write(report+0x26,'<2B',rng.choice([0,1,1,2,3,7]),rng.randrange(8))
                a.write(report+0x2f,'<B',rng.randrange(48))
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            for r in runtimes:
                r.uc.mem_write(obj,before)
                r.call(0x5e00a8,obj,reports)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        self.assertEqual(stats['calls'],5000)
        self.assertGreater(stats['pairs'],0)
        self.assertEqual(stats['native_fallback'],0)
