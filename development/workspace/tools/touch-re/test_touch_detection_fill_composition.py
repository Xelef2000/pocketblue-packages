import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class DetectionFillCompositionTests(unittest.TestCase):
    def test_whole_fill_with_mutating_callbacks(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_fill_routing_hook import install_reference_touch_detection_fill_routing
        from reference_touch_detection_fill_hook import install_reference_touch_detection_fill
        from reference_touch_detection_inline_counters_hook import install_reference_touch_detection_inline_counters
        from unicorn import UC_HOOK_CODE, arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        traces=[[],[]]
        new_index,result=[0],[0]
        for r,trace in zip(runtimes,traces):
            obj,cfg,reports,heat=[r.alloc(n) for n in (0x19650,0xf00,256*0x34+16,288*156)]
            def callback(uc,address,size,unused,r=r,trace=trace):
                def get(i): return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
                n={0xc2a6f0:3,0xc2a8b0:2,0xc2a8c0:4,0xc2a8d0:8}[address]
                args=tuple(get(i) for i in range(n))
                extra=()
                if address==0xc2a8d0:
                    sp=uc.reg_read(arm.UC_ARM64_REG_SP)
                    extra=tuple(r.read(sp+off,'<B')[0] for off in (0,8,16))+r.read(args[4],'<2I')
                trace.append((address,args,extra))
                if address==0xc2a6f0:
                    r.write(args[1]+0x3c,'<I',args[2])
                    r.write(args[1]+0x259,'<B',new_index[0])
                elif address==0xc2a8c0:
                    for i in range(10): r.write(args[2]+i*8,'<2f',float(i+1),float(i+2))
                elif address==0xc2a8d0:
                    count=r.read(args[6],'<B')[0]
                    r.write(args[1]+count*0x34,'<I',args[2])
                    r.write(args[6],'<B',(count+1)&255)
                    r.write(obj+0xf3e0+args[2]*0x25c+0x259,'<B',new_index[0])
                else:
                    uc.reg_write(arm.UC_ARM64_REG_X0,result[0])
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in (0xc2a6f0,0xc2a8b0,0xc2a8c0,0xc2a8d0):
                r.uc.hook_add(UC_HOOK_CODE,callback,begin=address,end=address)
        stats=install_reference_touch_detection_fill(runtimes[1])
        routing_stats=install_reference_touch_detection_fill_routing(runtimes[1])
        counter_stats=install_reference_touch_detection_inline_counters(runtimes[1])
        rng=random.Random(2026110858)
        a=runtimes[0]
        calls=set()
        for case in range(2000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj))
            a.write(obj+0x16608,'<Q',cfg)
            a.write(obj+0x16524,'<2H',156,288)
            a.write(obj+0x16521,'<B',rng.randrange(10))
            a.write(obj+0x19632,'<H',rng.randrange(10))
            a.write(cfg+12,'<f',rng.choice([0.,.1,.3,.5,1.]))
            a.write(cfg+0xe5f,'<B',rng.randrange(10))
            a.write(reports,'<B',rng.choice([0,0,0,1,33,34,255]))
            for i in range(8):
                blob=obj+0xca58+i*0xb0
                a.write(blob+0x4e,'<B',rng.choice([0,1,2,3,9]))
                for j in range(9): a.write(blob+0x54+j*6,'<B',rng.randrange(3))
            for i in range(48):
                track=obj+0xf3e0+i*0x25c
                a.write(track+0x3c,'<I',0 if case%20==0 else rng.choice([0,1,1,2,2,3,4,4,5]))
                a.write(track+0x30,'<H',rng.randrange(8))
                a.write(track+0x259,'<B',rng.randrange(10))
                a.write(track+0x46,'<B',rng.randrange(3))
                a.write(track+0x2c,'<H',rng.randrange(10))
                a.write(track+0x34,'<H',rng.choice([0,1,2,3,4,65535]))
                a.write(track+0x41,'<B',rng.randrange(10))
                a.write(track,'<2f',rng.randrange(20),rng.randrange(20))
                for j in range(10):
                    a.write(track+0x60+j*0x30,'<2f',rng.choice([-1.,0.,1.,20.]),rng.choice([-1.,0.,1.,20.]))
                    a.write(track+0x78+j*0x30,'<I',rng.randrange(7))
                    for off in (8,16,20):
                        a.write(track+0x60+j*0x30+off,'<f',rng.choice([-201.,-200.,-199.]))
            new_index[0]=rng.randrange(10)
            result[0]=rng.choice([0,1,2,3,256,257])
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            outcomes=[]
            for r,trace in zip(runtimes,traces):
                trace.clear()
                r.uc.mem_write(obj,before)
                r.call(0x5df8d0,obj,reports,heat)
                outcomes.append(r.uc.reg_read(arm.UC_ARM64_REG_X0))
            self.assertEqual(outcomes[0],outcomes[1],case)
            self.assertEqual(traces[0],traces[1],case)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
            calls.update(address for address,args,extra in traces[0])
        self.assertEqual(calls,{0xc2a6f0,0xc2a8b0,0xc2a8c0,0xc2a8d0})
        for key,value in stats.items(): self.assertGreater(value,0,key)
        self.assertGreater(counter_stats['calls'],0)
        for key,value in routing_stats.items(): self.assertGreater(value,0,key)
