import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class DetectionPalmStateTests(unittest.TestCase):
    def test_complete_helpers_and_shared_state(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_palm_state_hook import install_reference_touch_detection_palm_state
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in runtimes:
            obj,frame,cfg=[r.alloc(n) for n in (0x19650,0xb800,0xea0)]
            r.write(r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance'),'<B',1)
        shared=runtimes[0].symbol('_ZZN25TouchProcessingSharedData8InstanceEvE8instance')
        stats=install_reference_touch_detection_palm_state(runtimes[1])
        rng=random.Random(2026110866)
        a=runtimes[0]
        for address in (0x5db300,0x5db1cc):
            for case in range(6000):
                a.uc.mem_write(obj,rng.randbytes(a.heap-obj))
                a.write(obj+0x16608,'<Q',cfg)
                previous=rng.choice([0,1,65530,65535,rng.randrange(65536)])
                current=(previous+rng.choice([0,1,9,10,11,19,20,100,2550,2560,65535]))&65535
                a.write(obj+0x16630,'<H',previous)
                a.write(obj+0x1657e,'<H',previous)
                a.write(frame+0xb6a8,'<H',current)
                a.write(frame+4,'<H',current)
                a.write(obj+0x1652f,'<B',rng.choice([0,1,2,10,255]))
                a.write(obj+0x16530,'<B',rng.randrange(3))
                a.write(obj+0x1652c,'<H',rng.choice([0,10,100,2550,65535]))
                a.write(obj+0x16528,'<2H',rng.choice([0,1,10,39]),rng.choice([0,1,20,72]))
                a.write(obj+0x1657a,'<H',rng.choice([0,1,100,65535]))
                a.write(cfg+0xe7a,'<H',rng.choice([0,1,10,100,65535]))
                for ptr in (obj+0x16549,obj+0x16535,cfg+0xe98): a.write(ptr,'<B',rng.randrange(3))
                before=bytes(a.uc.mem_read(obj,a.heap-obj))
                shared_before=rng.randbytes(0x80)
                for r in runtimes:
                    r.uc.mem_write(obj,before)
                    r.uc.mem_write(shared,shared_before)
                    r.write(r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance'),'<B',1)
                    r.call(address,obj,frame)
                self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),(case,hex(address)))
                self.assertEqual(bytes(a.uc.mem_read(shared,0x80)),bytes(runtimes[1].uc.mem_read(shared,0x80)),(case,hex(address)))
        self.assertEqual(set(stats['routes']),{'idle','waiting','clear','decay'})
        self.assertGreater(stats['active'],0)
        self.assertEqual(stats['native_fallback'],0)
        self.assertEqual(stats['state_calls'],6000)
