import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class DetectionClassifyPolicyTests(unittest.TestCase):
    def test_application_and_override_blocks(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_classify_policy_hook import install_reference_touch_detection_classify_policy
        from unicorn import UC_HOOK_CODE, arm64_const as arm
        stages={0x5de860:((0x5de9c0,0x5de9ec),(3,4,22,14)),
                0x5de9ec:((0x5dea94,),(0,3,17,14)),
                0x5deb38:((0x5deba8,0x5de358),(3,17,21,26))}
        rng=random.Random(2026110853)
        reasons=set()
        totals={}
        for start,(stops,live) in stages.items():
            runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
            for r in runtimes:
                obj,cfg,current_cfg,frame=[r.alloc(n) for n in (0x19650,0xe80,0xe80,16)]
                def stop(uc,address,size,unused):
                    uc.emu_stop()
                for pc in stops:
                    r.uc.hook_add(UC_HOOK_CODE,stop,begin=pc,end=pc)
            stats=install_reference_touch_detection_classify_policy(runtimes[1],only=(start,))
            a=runtimes[0]
            observed=set()
            for case in range(5000):
                a.uc.mem_write(obj,rng.randbytes(a.heap-obj))
                slot,index,blob_index=rng.randrange(48),rng.randrange(10),rng.randrange(8)
                track=obj+0xf3e0+slot*0x25c
                target,current=rng.randrange(5),rng.randrange(6)
                a.write(track+0x259,'<B',index)
                a.write(track+0x78+index*0x30,'<I',rng.randrange(6))
                a.write(obj+0x16608,'<Q',current_cfg)
                a.write(obj+0x16538,'<Q',frame)
                for ptr in (current_cfg+0x8d8,obj+0x16520,track+0x42,obj+0xf3de,obj+0x16580,
                            current_cfg+0xe68,frame+8,obj+0xca58+blob_index*0xb0+0x43,
                            obj+0x16534,obj+0x19630,obj+0x16530):
                    a.write(ptr,'<B',rng.randrange(3))
                a.write(frame,'<2f',rng.randrange(20),rng.randrange(20))
                a.write(track,'<2f',rng.randrange(20),rng.randrange(20))
                a.write(current_cfg+0xe66,'<H',rng.choice([0,1,10,100,65535]))
                a.write(current_cfg+0xe64,'<H',rng.choice([0,1,2,5,10,65535]))
                a.write(track+0x2c,'<H',rng.choice([0,1,2,5,6,255,65535]))
                a.write(track+0x2e,'<H',rng.choice([0,1,3,4,5,10,11,12,13,14,20]))
                a.write(track+0x254,'<H',rng.choice([0,1,2,3,4,65535]))
                a.write(cfg+0xde4+target*2,'<H',rng.choice([0,0,1,2,10]))
                a.write(cfg+0xdf4+target*2,'<H',rng.choice([0,1,10,20,65535]))
                strength_index=rng.randrange(256)
                a.write(track+0x36,'<B',strength_index)
                a.write(obj+0xc590+strength_index*4,'<f',rng.choice([0.,.1,.15,.2,1.]))
                a.write(cfg+0x8e8,'<f',rng.choice([0.,.1,.15,.2,1.]))
                a.write(cfg+0x8ec,'<H',rng.choice([0,1,2,5,10,65535]))
                before=bytes(a.uc.mem_read(obj,a.heap-obj))
                result=rng.choice([0,1,1,2,255,256,257])
                outcomes=[]
                for r in runtimes:
                    r.uc.mem_write(obj,before)
                    for ptr,value in ((0x50ff008,obj+0xf3de),(0x50ff010,obj+0x19630),
                                      (0x50ff100-0x30,track+0x2c),(0x50ff100-0x28,blob_index),
                                      (0x50ff108,track)):
                        r.write(ptr,'<Q',value)
                    r.write(0x50ff100-0x1c,'<I',73)
                    regs={0:result,1:0x25c,2:0xb0,3:target,4:0x30,5:0xf458,13:cfg,14:track+0x259,
                          17:72,19:obj,21:slot,22:index,23:current,26:obj+0x16520,29:0x50ff100}
                    for i,v in regs.items():
                        r.uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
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
            reasons.update(stats.pop('reasons'))
            for key,value in stats.items():
                totals[key]=totals.get(key,0)+value
        self.assertEqual(reasons,{'evidence','area','4-to-1','0-to-1','4-to-3','posture','accepted'})
        for key,value in totals.items():
            self.assertGreater(value,0,key)
