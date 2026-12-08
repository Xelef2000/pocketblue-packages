import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class CclPolicyTests(unittest.TestCase):
    def test_whole_ccl_logic_with_mutating_callbacks(self):
        from stock_runtime import StockRuntime
        from reference_touch_ccl_policy_hook import install_reference_touch_ccl_policy
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        traces=[[],[]]
        results=[0,0]
        values=[0,0,0,0,0]
        for r,trace in zip(runtimes,traces):
            obj,frame,cfg=[r.alloc(n) for n in (0x19650,0xb900,0xe90)]
            def callback(uc,address,size,unused,r=r,trace=trace):
                args=tuple(uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in range(3 if address==0xc2a5e0 else 2))
                trace.append((address,args,bytes(uc.mem_read(args[1],0x50)) if address!=0xc2a5e0 else b''))
                if address!=0xc2a5e0:
                    inp=args[1]
                    r.write(inp+0x40,'<2H',values[0],values[1])
                    r.write(inp+0x49,'<B',values[2])
                    r.write(inp+0x3c,'<h',values[3])
                    r.write(inp+0x4b,'<B',values[4])
                    uc.reg_write(arm.UC_ARM64_REG_X0,results[address==0xc2a630])
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in (0xc2a620,0xc2a630,0xc2a5e0):r.uc.hook_add(UC_HOOK_CODE,callback,begin=address,end=address)
        stats=install_reference_touch_ccl_policy(runtimes[1])
        rng=random.Random(2026110868)
        a=runtimes[0]
        for case in range(6000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj))
            a.write(obj+0x16608,'<Q',cfg)
            a.write(obj+0x16524,'<2H',rng.choice([1,10,156]),rng.choice([1,10,288]))
            a.write(obj+0x16532,'<H',rng.choice([0,1,10,100,65535]))
            a.write(cfg,'<2f',rng.uniform(0,1),rng.uniform(0,1))
            count=rng.randrange(1,11)
            a.write(cfg+0x10,'<I',count)
            for i in range(count):a.write(cfg+0x14+i*8,'<fI',rng.uniform(0,1),rng.choice([0,1,10,100,65535]))
            a.write(cfg+0xb6,'<H',rng.choice([0,1,10,100,65535]))
            values[:]=[rng.randrange(65536),rng.randrange(101),rng.randrange(49),rng.choice([-1,0,1,47,48,100]),rng.choice([0,1,48,255])]
            results[:]=[rng.choice([0,0,0,1,0xffffffff]),rng.choice([0,0,1,0xffffffff])]
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            returned=[]
            for r,trace in zip(runtimes,traces):
                trace.clear();r.uc.mem_write(obj,before)
                r.call(0x5d9e64,obj,frame)
                returned.append(r.uc.reg_read(arm.UC_ARM64_REG_X0))
            self.assertEqual(returned[0],returned[1],case)
            self.assertEqual(traces[0],traces[1],case)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        for key,value in stats.items():self.assertTrue(value,key)
