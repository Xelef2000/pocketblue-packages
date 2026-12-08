import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class DetectionProximityFlowTests(unittest.TestCase):
    def test_whole_handler_with_mutating_callbacks(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_proximity_flow_hook import install_reference_touch_detection_proximity_flow
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        traces=[[],[]];mode=[0]
        for r,trace in zip(runtimes,traces):
            obj,frame,cfg,radii=[r.alloc(n) for n in (0x19650,0xb900,0x1000,16)]
            def callback(uc,address,size,unused,r=r,trace=trace):
                target=uc.reg_read(arm.UC_ARM64_REG_X1)
                changed=uc.reg_read(arm.UC_ARM64_REG_X2)
                ring=r.read(target+0x259,'<B')[0]
                trace.append((address,target,uc.reg_read(arm.UC_ARM64_REG_S0) if address==0xc2a8a0 else None))
                ring=(ring+1)%10;r.write(target+0x259,'<B',ring)
                if address==0xc2a8a0:
                    flag=(mode[0]%3) if len(trace)<12 else 0
                    r.write(changed,'<B',flag)
                    r.write(target+0x78+ring*0x30,'<I',(mode[0]//3)%6)
                    r.write(cfg+0x8f0,'<H',65535)
                    r.write(radii,'<3f',100.,200.,300.)
                else:
                    r.write(target+0x78+ring*0x30,'<I',2)
                    uc.reg_write(arm.UC_ARM64_REG_X0,mode[0]%4)
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in (0xc2a8a0,0xc2a8b0):r.uc.hook_add(UC_HOOK_CODE,callback,begin=address,end=address)
        stats=install_reference_touch_detection_proximity_flow(runtimes[1])
        rng=random.Random(2026110882);a=runtimes[0]
        for case in range(5000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj));mode[0]=case%36
            a.write(obj+0x16608,'<Q',cfg);a.write(obj+0x16588,'<Q',radii)
            a.write(radii,'<3f',1.,2.,3.);a.write(cfg+0x8f0,'<H',rng.choice([0,1,10,65535]))
            a.write(obj+0x16535,'<B',rng.randrange(3));a.write(obj+0x19639,'<B',rng.randrange(4))
            a.write(frame+0xb7cc,'<I',rng.randrange(4))
            active=0
            for i in range(48):
                track=obj+0xf3e0+i*0x25c
                state=rng.randrange(5) if i<12 else 0;active+=state in (1,2)
                a.write(track+0x3c,'<I',state);a.write(track+0x259,'<B',rng.randrange(10))
                a.write(track+0x2c,'<H',rng.choice([0,1,2,10,65535]));a.write(track+0x34,'<H',rng.choice([0,1,9,10,65535]))
                for j in range(10):a.write(track+0x78+j*0x30,'<I',rng.randrange(6))
            a.write(obj+0x16520,'<B',active)
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            for r,trace in zip(runtimes,traces):
                trace.clear();r.uc.mem_write(obj,before);r.call(0x5def84,obj,frame)
            self.assertEqual(traces[0],traces[1],case)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        for key,value in stats.items():
            if key=='radii':self.assertTrue(all(value))
            else:self.assertGreater(value,0,key)
