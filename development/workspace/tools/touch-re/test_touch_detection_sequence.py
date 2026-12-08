import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class DetectionSequenceTests(unittest.TestCase):
    def test_whole_tracking_with_mutating_callbacks(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_sequence_hook import install_reference_touch_detection_sequence
        from unicorn import UC_HOOK_CODE, arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        traces=[[],[]]
        results=[0,0]
        counter=[0]
        for r,trace in zip(runtimes,traces):
            obj,frame,cfg,params=[r.alloc(n) for n in (0x19650,0xb6b0,0xf00,16)]
            def callback(uc,address,size,unused,r=r,trace=trace):
                args=tuple(uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in range(3 if address==0xc2a6f0 else 1))
                trace.append((address,args,r.read(obj+0x1662e,'<H')[0]))
                if address==0xc2a6f0:
                    r.write(args[1]+0x3c,'<I',0)
                    r.write(obj+0x16520,'<2B',counter[0],counter[0])
                else:
                    r.write(obj+0x19630,'<B',(r.read(obj+0x19630,'<B')[0]+1)&255)
                    uc.reg_write(arm.UC_ARM64_REG_X0,results[address==0xc2a710] if address!=0xc2a720 else 0x12345678)
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in (0xc2a6f0,0xc2a700,0xc2a710,0xc2a720):
                r.uc.hook_add(UC_HOOK_CODE,callback,begin=address,end=address)
        stats=install_reference_touch_detection_sequence(runtimes[1])
        rng=random.Random(2026110859)
        a=runtimes[0]
        for case in range(4000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj))
            a.write(obj+0x16608,'<Q',cfg)
            a.write(obj+0x16610,'<Q',params)
            previous=rng.choice([0,1,65530,65535,rng.randrange(65536)])
            current=(previous+rng.choice([0,1,5,6,7,100,65535]))&65535
            a.write(obj+0x1662e,'<H',previous)
            a.write(frame+0xb6a8,'<H',current)
            a.write(cfg+0xea6,'<H',rng.choice([0,1,1,2]))
            a.write(params+8,'<H',rng.choice([0,1,5,6,100,65535]))
            a.write(obj+0x1962c,'<I',rng.choice([0,1,0xffffffff]))
            results[:]=[rng.choice([0,0,1,256,1<<32]),rng.choice([0,0,1,256,1<<32])]
            counter[0]=rng.choice([0,0,1,255])
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            outcomes=[]
            for r,trace in zip(runtimes,traces):
                trace.clear()
                r.uc.mem_write(obj,before)
                r.call(0x5daa38,obj,frame)
                outcomes.append(r.uc.reg_read(arm.UC_ARM64_REG_X0))
            self.assertEqual(outcomes[0],outcomes[1],case)
            self.assertEqual(traces[0],traces[1],case)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        for key,value in stats.items(): self.assertGreater(value,0,key)
