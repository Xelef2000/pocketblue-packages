import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class FeatureCompositionTests(unittest.TestCase):
    def test_whole_feature_extraction(self):
        from stock_runtime import StockRuntime
        from reference_touch_feature_routing_hook import install_reference_touch_feature_routing
        from reference_touch_feature_policy_hook import install_reference_touch_feature_policy
        from reference_touch_feature_moments_hook import install_reference_touch_feature_moments
        from reference_touch_shape_hook import install_reference_touch_shape
        from reference_touch_velocity_hook import put_float
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        traces=[[],[]]
        distance,error=[0.],[0]
        for r,trace in zip(runtimes,traces):
            obj,cfg,heat=[r.alloc(n) for n in (0x19650,0xe90,0xb800)]
            def callback(uc,address,size,unused,r=r,trace=trace):
                n=2 if address in (0xc29e80,0xc2a640) else 3
                args=tuple(uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in range(n))
                trace.append((address,args))
                if address==0xc29e80:
                    put_float(uc,arm.UC_ARM64_REG_S0,distance[0])
                elif address==0xc2a680:
                    r.write(args[2]+0x98,'<2B',3,9)
                    uc.reg_write(arm.UC_ARM64_REG_X0,error[0])
                elif address==0xc2a690:
                    r.write(args[2]+0x94,'<f',1.25)
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in (0xc29e80,0xc2a640,0xc2a650,0xc2a660,0xc2a670,0xc2a680,0xc2a690,0xc2a5e0):
                r.uc.hook_add(UC_HOOK_CODE,callback,begin=address,end=address)
        routing=install_reference_touch_feature_routing(runtimes[1])
        policy=install_reference_touch_feature_policy(runtimes[1])
        moments=install_reference_touch_feature_moments(runtimes[1])
        shape=install_reference_touch_shape(runtimes[1])
        rng=random.Random(2026110864)
        a=runtimes[0]
        callbacks=set()
        for case in range(2000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj))
            a.write(obj+0x16608,'<Q',cfg)
            a.write(obj+0xf3de,'<B',rng.randrange(6))
            a.write(obj+0x16524,'<2H',156,288)
            a.write(obj+0x16548,'<2B',rng.randrange(2),rng.randrange(2))
            a.write(obj+0x16580,'<B',rng.randrange(3))
            a.write(obj+0x16604,'<B',rng.randrange(3))
            a.write(obj+0xc590,'<256f',*[i/255 for i in range(256)])
            a.uc.mem_write(obj+0xf0fa,bytes(rng.randrange(4) for _ in range(720)))
            for off in (0xb4,0xe80,0xe82): a.write(cfg+off,'<H',rng.choice([1,10,50,100,65535]))
            for off in (0xbc,0xf4,0xe8,0xec,0xf0,0xcc): a.write(cfg+off,'<f',rng.choice([0.,.01,.04,.05,.1,.5,1.]))
            for off in range(0x49c,0x4c0,4): a.write(cfg+off,'<f',rng.uniform(0,100))
            for index in range(48):
                blob=obj+0xca58+index*0xb0
                a.write(blob+0x41,'<B',0 if case%30==0 else rng.randrange(4))
                a.write(blob+0x40,'<B',rng.randrange(6))
                a.write(blob,'<f',rng.uniform(.1,10))
                a.write(blob+8,'<2f',rng.uniform(0,100),rng.uniform(0,100))
                for off in (0x10,0x18,0x1c): a.write(blob+off,'<f',rng.uniform(.1,100))
                a.write(blob+0x38,'<H',rng.choice([1,10,50,255]))
                a.write(blob+0x30,'<4H',2,2,rng.randrange(2,7),rng.randrange(2,7))
                a.write(blob+0x43,'<B',rng.randrange(3))
                a.write(blob+0x4d,'<2B',0,0)
                for i in range(10): a.write(blob+0x50+i*6,'<HHB',0,0,0)
            distance[0]=rng.choice([0.,35.99,36.,36.01,100.])
            error[0]=rng.choice([0,0,0,1,0xffffffff])
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            results=[]
            for r,trace in zip(runtimes,traces):
                trace.clear()
                r.uc.mem_write(obj,before)
                r.call(0x5da0a0,obj,heat)
                results.append(r.uc.reg_read(arm.UC_ARM64_REG_X0))
            self.assertEqual(results[0],results[1],case)
            self.assertEqual(traces[0],traces[1],case)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
            callbacks.update(address for address,args in traces[0])
        self.assertEqual(callbacks,{0xc29e80,0xc2a640,0xc2a650,0xc2a660,0xc2a670,0xc2a680,0xc2a690,0xc2a5e0})
        self.assertEqual(set(policy['routes']),{'normal','large','overflow','weak'})
        self.assertGreater(moments['calls'],0)
        self.assertGreater(shape['calls'],0)
        for key,value in routing.items(): self.assertGreater(value,0,key)
