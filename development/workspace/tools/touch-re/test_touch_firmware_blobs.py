import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class FirmwareBlobsTests(unittest.TestCase):
    def test_whole_blob_decode(self):
        from stock_runtime import StockRuntime
        from reference_touch_firmware_blobs_hook import install_reference_touch_firmware_blobs
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in runtimes:obj,info,source=[r.alloc(n) for n in (128,0xf000,512)]
        stats=install_reference_touch_firmware_blobs(runtimes[1]);rng=random.Random(20261108116);a=runtimes[0]
        for case in range(5000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj));a.write(obj+0x14,'<Q',info);a.write(info+0xd930,'<I',case%3);a.write(obj+0x20,'<6H',0,1,30,21,60,42)
            count=case%21;a.write(source+4,'<B',count)
            for i in range(count):
                p=source+8+i*20;a.write(p,'<2f',rng.choice([0.,1.,2.,19.,28.,float('nan'),float('inf')]),rng.choice([0.,1.,2.,19.,28.,float('nan'),float('inf')]))
                a.write(p+12,'<B',rng.randrange(13))
            before=bytes(a.uc.mem_read(obj,a.heap-obj));returns=[]
            for r in runtimes:r.uc.mem_write(obj,before);returns.append(r.call(0x33e76c,obj,source))
            self.assertEqual(returns[0],returns[1],case);self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        for key,value in stats.items():
            if key!='fallback':self.assertGreater(value,0,key)
        self.assertEqual(stats['fallback'],0)
