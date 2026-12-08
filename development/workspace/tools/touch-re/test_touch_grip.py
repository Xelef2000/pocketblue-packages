import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class GripTests(unittest.TestCase):
    def test_whole_grip(self):
        from stock_runtime import StockRuntime
        from reference_touch_grip_hook import install_reference_touch_grip,SYMBOLS
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in runtimes:base=r.alloc(0x7200)
        stats=install_reference_touch_grip(runtimes[1])
        rng=random.Random(2026110883);a=runtimes[0]
        for case in range(6000):
            a.uc.mem_write(base,rng.randbytes(a.heap-base));occupied=0
            blobs=rng.randrange(6)
            width,top=rng.randrange(8),rng.randrange(8)
            long,short=rng.choice([8,16,39]),rng.choice([8,16,72]);ignored=rng.randrange(12)
            for r in runtimes:
                enabled,borders,long_ant,bottom,short_ant,severity=[r.symbol(s) for s in SYMBOLS]
                r.write(enabled,'<B',case%10!=0);r.write(borders,'<2B',width,top)
                r.write(long_ant,'<H',long);r.write(bottom,'<B',ignored);r.write(short_ant,'<H',short);r.write(severity,'<i',0)
            for i in range(48):
                track=base+i*0x25c;status=rng.randrange(6) if i<12 else 0;occupied+=bool(status)
                a.write(track+0x3c,'<I',status)
                a.write(track,'<2f',rng.choice([-1.,0.,width-0.125,width,short-width-1.,short-width-0.875,short+1.]),rng.choice([-1.,0.,top-0.125,top,long-ignored-1.,long-ignored-1.125]))
                a.write(track+0x259,'<B',rng.randrange(10));ring=a.read(track+0x259,'<B')[0]
                a.write(track+0x78+ring*0x30,'<I',rng.choice([0,1,2,3,4,5,6,0xffffffff]))
                a.write(track+0x2c,'<H',rng.choice([0,1,2,65535]));a.write(track+0x2e,'<H',rng.choice([0,14,15,19,20,65535]))
                a.write(track+0x58,'<B',rng.choice([0,1,2,255]));a.write(track+0x5c,'<I',rng.choice([0,1,2,3,0xfffffffe,0xffffffff]))
            a.write(base+0x7141,'<B',occupied)
            before=bytes(a.uc.mem_read(base,a.heap-base))
            for r in runtimes:r.uc.mem_write(base,before);r.call(0x5e9048,base,blobs)
            self.assertEqual(bytes(a.uc.mem_read(base,a.heap-base)),bytes(runtimes[1].uc.mem_read(base,a.heap-base)),case)
        self.assertEqual(stats['calls'],6000);self.assertEqual(stats['native_fallback'],0)
        self.assertTrue(all(stats['regions']))
        self.assertEqual(set(stats['routes']),{'interior','excluded','unpaired','promoted','scored'})
