import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class TrackingFlagsTests(unittest.TestCase):
    def test_whole_flags_prediction(self):
        from stock_runtime import StockRuntime
        from reference_touch_tracking_flags_hook import install_reference_touch_tracking_flags
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)];traces=[[],[]]
        for r,trace in zip(runtimes,traces):
            obj,prepare,tracks,cfg=[r.alloc(n) for n in (0x2800,32,12*0x1f0,16)]
            def callback(uc,address,size,unused,trace=trace):
                trace.append(uc.reg_read(arm.UC_ARM64_REG_X0))
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            r.uc.hook_add(UC_HOOK_CODE,callback,begin=0xc2a090,end=0xc2a090)
        stats=install_reference_touch_tracking_flags(runtimes[1]);rng=random.Random(20261108102);a=runtimes[0]
        for case in range(5000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj));count=case%13
            a.write(obj,'<Q',tracks if count else 0);a.write(obj+16,'<B',case%3)
            a.write(obj+0x2700,'<Q',cfg);a.write(cfg+4,'<f',rng.choice([0.,1.,10.]));a.write(obj+0x90,'<f',rng.choice([0.,1.,10.,float('nan')]))
            a.write(obj+0x2718,'<2B',rng.randrange(3),rng.randrange(3))
            a.write(prepare+16,'<B',rng.randrange(3));a.write(prepare+0x1a,'<5B',*(rng.randrange(3) for _ in range(5)))
            a.write(prepare+0x14,'<f',rng.choice([0.,0.01,1.,10.]))
            for i in range(count):
                track=tracks+i*0x1f0;a.write(track+0x190,'<Q',track+0x1f0 if i+1<count else 0)
                a.write(track+0xd4,'<I',rng.randrange(7));a.write(track+0x18,'<4f',*(rng.uniform(-100,100) for _ in range(4)))
                a.write(track+0x58,'<2f',rng.uniform(-10,10),rng.uniform(-10,10))
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            for r,trace in zip(runtimes,traces):trace.clear();r.uc.mem_write(obj,before);r.call(0x5c5714,obj,prepare)
            self.assertEqual(traces[0],traces[1],case)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        for key,value in stats.items():self.assertGreater(value,0,key)
