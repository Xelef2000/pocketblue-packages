import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class DetectionInitTests(unittest.TestCase):
    def test_whole_initialization_with_mutating_callbacks(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_init_hook import install_reference_touch_detection_init
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        traces=[[],[]]
        changed=[0]
        for r,trace in zip(runtimes,traces):
            obj,frame,cfg,params,settings,alternate=[r.alloc(n) for n in (0x19650,0xb900,0xe90,16,0x40,0x40)]
            def callback(uc,address,size,unused,r=r,trace=trace):
                args=tuple(uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in (0,1))
                trace.append((address,args))
                r.write(obj+0x16534,'<B',changed[0])
                r.write(obj+0x16618,'<Q',alternate)
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in (0xc2a600,0xc2a610):r.uc.hook_add(UC_HOOK_CODE,callback,begin=address,end=address)
        stats=install_reference_touch_detection_init(runtimes[1])
        rng=random.Random(2026110867)
        a=runtimes[0]
        for case in range(5000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj))
            for off,ptr in ((0x16608,cfg),(0x16610,params),(0x16618,settings)):a.write(obj+off,'<Q',ptr)
            a.write(params+8,'<HHB',rng.choice([0,1,2,10,65535]),rng.randrange(3),rng.choice([0,1,2,255]))
            a.write(obj+0x16628,'<H',rng.choice([0,1,2,10,65535]))
            a.write(cfg+0xe78,'<H',rng.choice([0,1,100,65535]))
            a.write(frame+0xb6c3,'<B',rng.choice([0,1,2,10,255]))
            occupied=0
            for i in range(48):
                track=obj+0xf3e0+i*0x25c
                status=0 if case%20==0 else rng.randrange(6)
                occupied+=int(bool(status))
                a.write(track+0x3c,'<I',status)
                a.write(track+0x2c,'<H',rng.choice([0,1,2,10,65535]))
                a.write(track+0x45,'<B',rng.choice([0,1,2,255]))
                a.write(track+0x259,'<B',rng.randrange(10))
                for j in range(10):a.write(track+0x78+j*0x30,'<I',rng.randrange(7))
            a.write(obj+0x16521,'<B',48 if case%20==0 else rng.randrange(occupied+1))
            changed[0]=rng.randrange(3)
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            results=[]
            for r,trace in zip(runtimes,traces):
                trace.clear();r.uc.mem_write(obj,before)
                r.call(0x5d9bc8,obj,frame)
                results.append(r.uc.reg_read(arm.UC_ARM64_REG_X0))
            self.assertEqual(results[0],results[1],case)
            self.assertEqual(traces[0],traces[1],case)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        for key,value in stats.items():self.assertGreater(value,0,key)
