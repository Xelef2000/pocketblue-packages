import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class DetectionClassifyInputTests(unittest.TestCase):
    def test_six_bounded_blocks(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_classify_input_hook import install_reference_touch_detection_classify_input
        from unicorn import UC_HOOK_CODE, arm64_const as arm
        stages={0x5de450:((0x5de4a4,0x5de358),(8,)),
                0x5de4e4:((0x5de52c,0x5de33c),(1,13)),
                0x5de52c:((0x5de5f0,),(3,6,12,13)),
                0x5de620:((0x5de65c,0x5de85c),(3,13)),
                0x5de65c:((0x5de6bc,),(0,1,2,3,22)),
                0x5de6f4:((0x5de7ec,),(3,8,12,13,23))}
        rng=random.Random(2026110852)
        totals={}
        for start,(stops,live) in stages.items():
            runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
            for r in runtimes:
                obj,cfg,current_cfg,frame,blob=[r.alloc(n) for n in (0x19650,0xe80,0xe80,16,0xc0)]
                def stop(uc,address,size,unused):
                    uc.emu_stop()
                for pc in stops:
                    r.uc.hook_add(UC_HOOK_CODE,stop,begin=pc,end=pc)
            stats=install_reference_touch_detection_classify_input(runtimes[1],only=(start,))
            a=runtimes[0]
            observed=set()
            for case in range(2500):
                a.uc.mem_write(obj,rng.randbytes(a.heap-obj))
                slot,index=rng.randrange(48),rng.randrange(10)
                track=obj+0xf3e0+slot*0x25c
                a.write(obj+0x16608,'<Q',current_cfg)
                a.write(obj+0x16538,'<Q',frame)
                a.write(frame,'<2f',rng.randrange(20),rng.randrange(20))
                a.write(frame+8,'<B',rng.randrange(3))
                a.write(track,'<2f',rng.randrange(20),rng.randrange(20))
                a.write(current_cfg+0xe66,'<H',rng.choice([0,1,10,100,65535]))
                age=rng.choice([0,1,2,5,6,255,65535])
                a.write(track+0x2c,'<H',age)
                a.write(track+0x2e,'<H',rng.randrange(10))
                a.write(cfg+0x8ee,'<H',rng.randrange(10))
                strength_index=rng.randrange(256)
                a.write(track+0x36,'<B',strength_index)
                a.write(obj+0xc590+strength_index*4,'<f',rng.choice([0.,.1,.15,.2,1.]))
                a.write(cfg+0x8e4,'<f',rng.choice([0.,.1,.15,.2,1.]))
                a.write(cfg+0x8f3,'<B',rng.choice([0,1,2,5,255]))
                for off in (0x40,0x43,0x44):
                    a.write(track+off,'<B',rng.randrange(3))
                for off in (8,0x68+index*0x30):
                    a.write(track+off,'<4f',*[rng.choice([-100.,0.,1.,5.,9.99,10.,20.,rng.uniform(-100,100)]) for _ in range(4)])
                for off in (0xe1c,0xe28):
                    a.write(cfg+off,'<4h',*[rng.choice([-32768,-10,0,10,32767]) for _ in range(4)])
                current=rng.randrange(6)
                before=bytes(a.uc.mem_read(obj,a.heap-obj))
                outcomes=[]
                for r in runtimes:
                    r.uc.mem_write(obj,before)
                    r.write(0x50ff038,'<Q',cfg)
                    r.write(0x50ff028,'<Q',blob)
                    r.write(0x50ff108,'<Q',track)
                    regs={1:0x25c,3:2,8:age if start==0x5de6f4 else track-0xf3e0,12:0x30,13:cfg,
                          19:obj,21:slot,22:index,23:current,26:obj+0x16520,28:3,29:0x50ff100}
                    for i,v in regs.items():
                        r.uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
                    r.uc.reg_write(arm.UC_ARM64_REG_S8,0x41200000)
                    r.uc.reg_write(arm.UC_ARM64_REG_SP,0x50ff000)
                    r.uc.reg_write(arm.UC_ARM64_REG_LR,r.stop)
                    r.uc.emu_start(start,r.stop,count=10000)
                    pc=r.uc.reg_read(arm.UC_ARM64_REG_PC)
                    self.assertIn(pc,stops)
                    outcomes.append((pc,tuple(r.uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in live)))
                self.assertEqual(outcomes[0],outcomes[1],(case,hex(start)))
                observed.add(outcomes[0][0])
                self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),(case,hex(start)))
            self.assertEqual(observed,set(stops))
            for key,value in stats.items():
                totals[key]=totals.get(key,0)+value
        for key,value in totals.items():
            self.assertGreater(value,0,key)
