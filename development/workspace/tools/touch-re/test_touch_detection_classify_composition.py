import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class DetectionClassifyCompositionTests(unittest.TestCase):
    def test_whole_classifier_with_mutating_callbacks(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_classify_input_hook import install_reference_touch_detection_classify_input
        from reference_touch_detection_classify_policy_hook import install_reference_touch_detection_classify_policy
        from reference_touch_detection_relief_hook import install_reference_touch_detection_relief
        from reference_touch_detection_palm_write_hook import install_reference_touch_detection_palm_write
        from reference_touch_detection_classify_routing_hook import install_reference_touch_detection_classify_routing
        from unicorn import UC_HOOK_CODE, arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        traces=[[],[]]
        returned,new_index,new_age,clean_kind=[0],[0],[0],[0]
        for r,trace in zip(runtimes,traces):
            obj,cfg,frame=[r.alloc(n) for n in (0x19650,0x1100,16)]
            def callback(uc,address,size,unused,r=r,trace=trace):
                args=tuple(uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in range(2 if address==0xc2a860 else 4 if address in (0xc2a840,0xc2a850) else 3))
                trace.append((address,args))
                track=args[1]
                if address==0xc2a830:
                    index=r.read(track+0x259,'<B')[0]
                    uc.mem_write(track+8,bytes(uc.mem_read(track+0x68+index*0x30,16)))
                elif address==0xc2a860:
                    index=r.read(track+0x259,'<B')[0]
                    r.write(track+0x78+index*0x30,'<I',clean_kind[0])
                else:
                    r.write(track+0x259,'<B',new_index[0])
                    r.write(track+0x2c,'<H',new_age[0])
                    uc.reg_write(arm.UC_ARM64_REG_X0,returned[0])
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in (0xc2a830,0xc2a840,0xc2a850,0xc2a860):
                r.uc.hook_add(UC_HOOK_CODE,callback,begin=address,end=address)
        routing_stats=install_reference_touch_detection_classify_routing(runtimes[1])
        input_stats=install_reference_touch_detection_classify_input(runtimes[1])
        policy_stats=install_reference_touch_detection_classify_policy(runtimes[1])
        relief_stats=install_reference_touch_detection_relief(runtimes[1])
        palm_stats=install_reference_touch_detection_palm_write(runtimes[1])
        rng=random.Random(2026110854)
        a=runtimes[0]
        calls=set()
        for case in range(2000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj))
            a.write(obj+0x16608,'<Q',cfg)
            a.write(obj+0x16538,'<Q',frame)
            a.write(frame,'<2f',rng.randrange(20),rng.randrange(20))
            a.write(frame+8,'<B',rng.randrange(3))
            a.write(obj+0x16521,'<B',rng.randrange(10))
            for off in (0x16520,0xf3de,0x16580,0x16534,0x19630,0x16530):
                a.write(obj+off,'<B',rng.randrange(3))
            a.write(obj+0x1652e,'<B',rng.choice([0,1,2,3,31,32]))
            a.uc.mem_write(obj+0xf0fa,bytes(rng.randrange(4) for _ in range(256)))
            for i in range(256):
                a.write(obj+0xc590+i*4,'<f',rng.choice([0.,.1,.15,.2,1.]))
            for i in range(8):
                blob=obj+0xca58+i*0xb0
                a.write(blob+0x30,'<4H',rng.randrange(4),rng.randrange(4),rng.randrange(8),rng.randrange(8))
                a.write(blob+0x41,'<B',rng.randrange(4))
                a.write(blob+0x43,'<B',rng.randrange(3))
            for i in range(48):
                track=obj+0xf3e0+i*0x25c
                a.write(track+0x3c,'<I',0 if i==47 or case%20==0 else rng.choice([0,1,1,2,3,4,5]))
                a.write(track+0x30,'<H',rng.randrange(8))
                a.write(track+0x259,'<B',rng.randrange(10))
                a.write(track+0x2c,'<H',rng.choice([0,1,2,5,6,10]))
                a.write(track+0x2e,'<H',rng.randrange(21))
                a.write(track+0x254,'<H',rng.randrange(6))
                a.write(track,'<2f',rng.randrange(20),rng.randrange(20))
                a.write(track+0x1c,'<2f',rng.uniform(-5,5),rng.uniform(-5,5))
                for off in (0x40,0x42,0x43,0x44):
                    a.write(track+off,'<B',rng.randrange(3))
                for j in range(10):
                    a.write(track+0x78+j*0x30,'<I',rng.randrange(6))
                    a.write(track+0x68+j*0x30,'<4f',*[rng.choice([0.,5.,10.,15.]) for _ in range(4)])
            for off in (0x8d8,0xe68):
                a.write(cfg+off,'<B',rng.randrange(3))
            a.write(cfg+0x8f3,'<B',rng.randrange(6))
            for off in (0x8e4,0x8e8):
                a.write(cfg+off,'<f',rng.choice([0.,.1,.15,.2,1.]))
            for off in (0x8ec,0x8ee,0xe64):
                a.write(cfg+off,'<H',rng.randrange(6))
            a.write(cfg+0xe66,'<H',rng.choice([0,10,100,1000]))
            for off in (0xe1c,0xe28):
                a.write(cfg+off,'<4h',*[rng.randrange(-5,6) for _ in range(4)])
            for kind in range(6):
                a.write(cfg+0xde4+kind*2,'<H',rng.randrange(5))
                a.write(cfg+0xdf4+kind*2,'<H',rng.choice([5,10,20,65535]))
                for target in range(4):
                    a.write(cfg+0x928+kind*0xc0+target*0x30,'<B',rng.randrange(6))
            returned[0]=rng.choice([0,1,2,257])
            new_index[0]=rng.randrange(10)
            new_age[0]=rng.choice([0,1,2,5,10])
            clean_kind[0]=rng.randrange(6)
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            results=[]
            for r,trace in zip(runtimes,traces):
                trace.clear()
                r.uc.mem_write(obj,before)
                r.call(0x5de294,obj)
                results.append(r.uc.reg_read(arm.UC_ARM64_REG_X0))
            self.assertEqual(results[0],results[1],case)
            self.assertEqual(traces[0],traces[1],case)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
            calls.update(address for address,args in traces[0])
        self.assertEqual(calls,{0xc2a830,0xc2a840,0xc2a850,0xc2a860})
        self.assertGreater(input_stats['history_candidates'],0)
        self.assertGreater(policy_stats['palm_routes'],0)
        self.assertGreater(relief_stats['inline_refresh'],0)
        self.assertGreater(palm_stats['writes'],0)

        for key,count in routing_stats.items():
            self.assertGreater(count,0,key)
