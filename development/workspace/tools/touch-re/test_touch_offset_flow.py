import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class OffsetFlowTests(unittest.TestCase):
    def test_whole_alignment_with_mutating_callbacks(self):
        from stock_runtime import StockRuntime
        from reference_touch_offset_flow_hook import install_reference_touch_offset_flow
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)];traces=[[],[]];mode=[0]
        for r,trace in zip(runtimes,traces):
            obj,reports,offsets=[r.alloc(n) for n in (0xb0,16*0x34,16)]
            def callback(uc,address,size,unused,r=r,trace=trace):
                first,second=(uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_X0,arm.UC_ARM64_REG_X1))
                payload=bytes(uc.mem_read(second,24)) if address==0xc29d10 else second
                trace.append((address,first,payload))
                if address==0xc29d20:
                    r.write(obj+0xaa,'<B',mode[0]%2);r.write(obj+0x1c,'<2f',77.,88.)
                    uc.reg_write(arm.UC_ARM64_REG_X0,mode[0]%3)
                else:
                    r.write(first,'<2f',3.,4.);r.write(obj+0x3a,'<B',mode[0]%12)
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in (0xc29d10,0xc29d20):r.uc.hook_add(UC_HOOK_CODE,callback,begin=address,end=address)
        stats=install_reference_touch_offset_flow(runtimes[1]);rng=random.Random(20261108100);a=runtimes[0]
        for case in range(5000):
            mode[0]=case;a.uc.mem_write(obj,rng.randbytes(a.heap-obj));a.write(obj,'<Q',reports);a.write(obj+0xa0,'<Q',offsets)
            a.write(obj+0x18,'<6f',*(rng.uniform(-10,10) for _ in range(6)))
            a.write(obj+0x2c,'<2B',case%3,(case//3)%3);a.write(obj+0xa9,'<2B',case%3,case%2)
            a.write(obj+0x3a,'<B',case%17);a.write(offsets,'<3f',1.,2.,3.)
            for i in range(16):a.write(reports+i*0x34+0x2d,'<B',rng.randrange(3))
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            for r,trace in zip(runtimes,traces):trace.clear();r.uc.mem_write(obj,before);r.call(0x5b99e4,obj)
            self.assertEqual(traces[0],traces[1],case)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        for key,value in stats.items():self.assertGreater(value,0,key)
