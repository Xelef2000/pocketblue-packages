import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class PenLearningTests(unittest.TestCase):
    def test_whole_learning(self):
        from stock_runtime import StockRuntime
        from reference_touch_pen_learning_hook import install_reference_touch_pen_learning
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in runtimes:obj,frame,track=[r.alloc(n) for n in (0x19650,0xb900,0x25c)];r.write(r.symbol('g_EosTraceLoggingSeverity'),'<i',0)
        stats=install_reference_touch_pen_learning(runtimes[1])
        rng=random.Random(2026110886);a=runtimes[0]
        for case in range(6000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj))
            a.write(obj+0x165d8,'<2B',rng.randrange(2),rng.randrange(2));a.write(obj+0x16604,'<B',rng.randrange(3))
            a.write(track,'<2f',rng.choice([-1.,0.,1.,10.])+rng.choice([0.,0.125]),rng.choice([-1.,0.,1.,10.]))
            a.write(frame+0xb7d0,'<2f',rng.choice([-1.,0.,1.]),rng.choice([-1.,0.,1.]))
            a.write(track+0x2e,'<H',rng.choice([0,15,16,65535]));a.write(frame+0xb7e4,'<H',rng.randrange(65536))
            a.write(obj+0x1961c,'<2I',rng.getrandbits(32),rng.choice([0,698,699,700,0xffffffff]))
            before=bytes(a.uc.mem_read(obj,a.heap-obj));returns=[]
            for r in runtimes:r.uc.mem_write(obj,before);returns.append(r.call(0x5e84cc,obj,frame,track))
            self.assertEqual(returns[0]&0xffffffff,returns[1]&0xffffffff,case)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        self.assertEqual(stats['calls'],6000);self.assertEqual(stats['native_fallback'],0);self.assertGreater(stats['learned'],0)
