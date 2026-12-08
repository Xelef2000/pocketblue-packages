import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class FeatureMomentsTests(unittest.TestCase):
    def test_covariance_scan_and_peak_storage(self):
        from stock_runtime import StockRuntime
        from reference_touch_feature_moments_hook import install_reference_touch_feature_moments
        from reference_touch_velocity_hook import put_float
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in runtimes:
            obj,cfg,heat=[r.alloc(n) for n in (0x19650,0xe80,288*156)]
            def stop(uc,address,size,unused): uc.emu_stop()
            r.uc.hook_add(UC_HOOK_CODE,stop,begin=0x5da368,end=0x5da368)
        stats=install_reference_touch_feature_moments(runtimes[1])
        rng=random.Random(2026110862)
        a=runtimes[0]
        for case in range(3000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj))
            blob=obj+0xca58+rng.randrange(48)*0xb0
            a.write(obj+0x16608,'<Q',cfg)
            a.write(obj+0x16524,'<2H',156,288)
            a.write(cfg+0xcc,'<f',rng.choice([0.,.01,.05,.1]))
            a.write(obj+0xc590,'<256f',*[i/255 for i in range(256)])
            a.uc.mem_write(obj+0xf0fa,bytes(rng.randrange(4) for _ in range(256)))
            left,top=rng.randrange(280),rng.randrange(148)
            a.write(blob+0x30,'<4H',left,top,max(0,left+rng.randrange(-1,6)),max(0,top+rng.randrange(-1,6)))
            # Avoid negative uint16 bounds when the origin is zero.
            if left==0 or top==0: a.write(blob+0x30,'<4H',0,0,5,5)
            a.write(blob+0x4d,'<B',rng.choice([0,1,8,9,10,255]))
            label=rng.randrange(4)
            total=rng.uniform(.01,50)
            sx,sy=rng.uniform(0,1000),rng.uniform(0,1000)
            initial_packed=rng.getrandbits(64)
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            results=[]
            for r in runtimes:
                r.uc.mem_write(obj,before)
                for i,v in {19:obj,20:heat,21:blob,23:initial_packed,24:label}.items():
                    r.uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
                for i,v in {8:1.,9:sx,10:-4.,11:sy,12:total}.items():
                    put_float(r.uc,getattr(arm,'UC_ARM64_REG_S'+str(i)),v)
                r.call(0x5da34c,stop_at=0x5da368)
                self.assertEqual(r.uc.reg_read(arm.UC_ARM64_REG_PC),0x5da368)
                results.append(tuple(r.uc.reg_read(getattr(arm,'UC_ARM64_REG_S'+str(i))) for i in (12,13,14))+(r.uc.reg_read(arm.UC_ARM64_REG_X23),r.uc.reg_read(arm.UC_ARM64_REG_X20)))
            self.assertEqual(results[0],results[1],case)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        for key,value in stats.items(): self.assertGreater(value,0,key)
