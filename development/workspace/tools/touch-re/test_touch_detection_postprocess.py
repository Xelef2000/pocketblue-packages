import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class DetectionPostprocessTests(unittest.TestCase):
    def test_whole_postprocess_with_mutating_callbacks(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_postprocess_hook import install_reference_touch_detection_postprocess
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        traces=[[],[]]
        active=[0]
        for r,trace in zip(runtimes,traces):
            obj,frame=[r.alloc(n) for n in (0x19650,0xb900)]
            def callback(uc,address,size,unused,r=r,trace=trace):
                n={0xc2a730:2,0xc2a740:2,0xc2a750:2,0xc2a760:1,0xc2a770:4,0xc2a780:3,0xc2a790:2}[address]
                args=tuple(uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in range(n))
                trace.append((address,args))
                if address==0xc2a760:r.write(obj+0x16520,'<B',active[0])
                elif address==0xc2a770:r.write(args[2],'<2f',2.25,3.5)
                elif address==0xc2a780:r.write(args[1],'<B',5)
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in (0xc2a730,0xc2a740,0xc2a750,0xc2a760,0xc2a770,0xc2a780,0xc2a790):
                r.uc.hook_add(UC_HOOK_CODE,callback,begin=address,end=address)
        stats=install_reference_touch_detection_postprocess(runtimes[1])
        rng=random.Random(2026110873)
        a=runtimes[0]
        for case in range(4000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj))
            occupied=0
            for i in range(48):
                track=obj+0xf3e0+i*0x25c
                state=0 if case%20==0 else rng.randrange(6)
                occupied+=int(bool(state))
                a.write(track+0x3c,'<I',state)
                a.write(track+0x259,'<B',rng.randrange(10))
                a.write(track+0x30,'<H',rng.randrange(48))
                a.write(track+0x2c,'<H',rng.choice([0,1,2,10,65535]))
                a.write(track+0x2e,'<H',rng.choice([0,1,29,30,65535]))
                a.write(track+0x47,'<B',rng.randrange(3))
                for j in range(10):a.write(track+0x78+j*0x30,'<I',rng.randrange(7))
            a.write(obj+0x16521,'<B',rng.randrange(occupied+1))
            active[0]=rng.randrange(10)
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            for r,trace in zip(runtimes,traces):
                trace.clear();r.uc.mem_write(obj,before)
                r.call(0x5dacbc,obj,frame)
            self.assertEqual(traces[0],traces[1],case)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        for key,value in stats.items():self.assertGreater(value,0,key)
