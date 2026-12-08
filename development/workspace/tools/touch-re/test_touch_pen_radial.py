import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class PenRadialTests(unittest.TestCase):
    def test_whole_radial(self):
        from stock_runtime import StockRuntime
        from reference_touch_pen_radial_hook import install_reference_touch_pen_radial
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in runtimes:obj,frame,track,cfg=[r.alloc(n) for n in (0x19650,0xb900,0x25c,0x1000)];r.write(r.symbol('g_EosTraceLoggingSeverity'),'<i',0)
        stats=install_reference_touch_pen_radial(runtimes[1])
        rng=random.Random(2026110887);a=runtimes[0]
        for case in range(8000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj))
            a.write(obj+0x16608,'<Q',cfg)
            a.write(obj+0x165d8,'<2B',rng.randrange(2),rng.randrange(2));a.write(obj+0x16604,'<B',rng.randrange(3))
            a.write(track,'<2f',rng.choice([-1.,0.,1.,10.])+rng.choice([0.,0.125]),rng.choice([-1.,0.,1.,10.]))
            a.write(frame+0xb7d0,'<2f',rng.choice([-1.,0.,1.]),rng.choice([-1.,0.,1.]))
            a.write(track+0x259,'<B',rng.randrange(10))
            a.write(frame+0xb7e4,'<2H',rng.choice([0,100,9000,35999,65534,65535]),rng.randrange(3))
            a.write(frame+0xb7e0,'<H',rng.choice([0,90,180,270,360,65535]));a.write(frame+0xb7e2,'<B',rng.randrange(3))
            a.write(obj+0x19624,'<h',rng.choice([-32768,-360,-11,-10,0,10,11,360,32767]));a.write(obj+0x19626,'<B',rng.randrange(3))
            a.write(cfg+0xe95,'<3B',rng.randrange(3),0,rng.randrange(3))
            a.write(cfg+0xe86,'<6h',*(rng.choice([-32768,-360,-1,0,1,90,180,359,360,32767]) for _ in range(6)))
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            for r in runtimes:r.uc.mem_write(obj,before);r.call(0x5e7d7c,obj,frame,track)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        self.assertEqual(stats['calls'],8000);self.assertEqual(stats['native_fallback'],0)
        for key,value in stats.items():
            if key!='native_fallback':self.assertGreater(value,0,key)
