import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class FeaturePolicyTests(unittest.TestCase):
    def test_feature_policy_blocks(self):
        from stock_runtime import StockRuntime
        from reference_touch_feature_policy_hook import install_reference_touch_feature_policy
        from reference_touch_velocity_hook import put_float
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        stages={0x5da194:(0x5da1cc,0x5da22c),0x5da1d4:(0x5da1e4,0x5da22c),
                0x5da22c:(0x5da138,0x5da83c,0x5da288,0x5da320),0x5da288:(0x5da150,),
                0x5da388:(0x5da40c,),0x5da40c:(0x5da4d8,0x5da4e0)}
        rng=random.Random(2026110863)
        for start,stops in stages.items():
            runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
            for r in runtimes:
                obj,cfg,heat=[r.alloc(n) for n in (0x19650,0xe90,288*156)]
                def stop(uc,address,size,unused): uc.emu_stop()
                for pc in stops: r.uc.hook_add(UC_HOOK_CODE,stop,begin=pc,end=pc)
            install_reference_touch_feature_policy(runtimes[1],only=(start,))
            observed=set()
            a=runtimes[0]
            for case in range(3000):
                a.uc.mem_write(obj,rng.randbytes(a.heap-obj))
                blob=obj+0xca58+rng.randrange(48)*0xb0
                a.write(obj+0x16608,'<Q',cfg)
                a.write(obj+0x16548,'<2B',rng.randrange(3),rng.randrange(3))
                a.write(obj+0x16580,'<B',rng.randrange(3))
                a.write(obj+0xc590,'<256f',*[rng.choice([0.,.02,.04,.05,.1,.5,1.]) for _ in range(256)])
                a.write(blob,'<f',rng.uniform(.01,10))
                a.write(blob+8,'<2f',rng.uniform(0,100),rng.uniform(0,100))
                for off in (0x10,0x18,0x1c): a.write(blob+off,'<f',rng.uniform(.1,100))
                a.write(blob+0x38,'<H',rng.choice([0,1,10,50,255,1000]))
                a.write(blob+0x30,'<4H',rng.randrange(10),rng.randrange(10),rng.choice([9,100,1000]),rng.choice([9,100,1000]))
                a.write(blob+0x43,'<B',rng.randrange(3))
                a.write(blob+0x4d,'<B',rng.randrange(11))
                for i in range(10): a.write(blob+0x50+i*6,'<HHB',rng.randrange(288),rng.randrange(156),rng.randrange(3))
                for off in (0xb4,0xe80,0xe82): a.write(cfg+off,'<H',rng.choice([1,10,50,100,65535]))
                for off in (0xbc,0xf4,0xe8,0xec,0xf0): a.write(cfg+off,'<f',rng.choice([0.,.01,.04,.05,.1,.5,1.]))
                for off in range(0x49c,0x4c0,4): a.write(cfg+off,'<f',rng.uniform(-1000,1000))
                before=bytes(a.uc.mem_read(obj,a.heap-obj))
                distance=rng.choice([0.,35.99,36.,36.01,100.])
                outcomes=[]
                for r in runtimes:
                    r.uc.mem_write(obj,before)
                    r.write(0x50ff100-8,'<Q',obj+0x16548)
                    r.write(0x50ff010,'<Q',blob+0x54)
                    for i,v in {8:cfg,19:obj,20:heat,21:blob,22:10,23:3,24:1,25:2,26:7,27:0x3d23d70a,28:blob+0x54,29:0x50ff100}.items():
                        r.uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
                    for i,v in {0:distance,8:1.,9:2.,10:-4.,11:3.,12:4.,13:5.,14:6.,15:7.}.items():
                        put_float(r.uc,getattr(arm,'UC_ARM64_REG_S'+str(i)),v)
                    r.uc.reg_write(arm.UC_ARM64_REG_SP,0x50ff000)
                    r.uc.reg_write(arm.UC_ARM64_REG_LR,r.stop)
                    r.uc.emu_start(start,r.stop,count=10000)
                    pc=r.uc.reg_read(arm.UC_ARM64_REG_PC)
                    self.assertIn(pc,stops)
                    live=[r.uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in range(19,30)]
                    # Preserved moments remain live until ellipse calculation.
                    live.extend(r.uc.reg_read(getattr(arm,'UC_ARM64_REG_S'+str(i))) for i in (8,9,10,11,12,13,14))
                    if start==0x5da194: live.append(r.uc.reg_read(arm.UC_ARM64_REG_X0))
                    if start==0x5da22c and pc==0x5da288: live.append(r.uc.reg_read(arm.UC_ARM64_REG_X8))
                    if start==0x5da388: live.append(r.uc.reg_read(arm.UC_ARM64_REG_Q15))
                    if start==0x5da40c and pc==0x5da4d8:
                        live.extend(r.uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in (0,1,2))
                    outcomes.append((pc,live))
                self.assertEqual(outcomes[0],outcomes[1],(case,hex(start)))
                observed.add(outcomes[0][0])
                self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),(case,hex(start)))
            self.assertEqual(observed,set(stops),hex(start))
