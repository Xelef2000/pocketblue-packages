import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class HostPacketTests(unittest.TestCase):
    def test_whole_host_batch(self):
        from stock_runtime import StockRuntime
        from reference_touch_host_packet_hook import install_reference_touch_host_packet
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)];traces=[[],[]]
        for r,trace in zip(runtimes,traces):
            obj,source,device,service,vtable=[r.alloc(n) for n in (64,32*24,16,16,64)]
            r.write(r.symbol('g_EosTraceLoggingSeverity'),'<I',0);r.write(r.read(0xc2dfc0,'<Q')[0],'<B',0)
            def callback(uc,address,size,unused,r=r,trace=trace):
                def reg(i):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
                if address==0xc28340:
                    trace.append((address,reg(0),reg(1)));index=sum(row[0]==address for row in trace)-1
                    r.write(source+index*32+8,'<H',99);r.write(source+index*32+16,'<I',case);r.write(device,'<Q',case*123)
                    uc.reg_write(arm.UC_ARM64_REG_X0,(case*1777777)&0xffffffff)
                else:trace.append((address,reg(0),reg(2),bytes(uc.mem_read(reg(1),reg(2)*31))))
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            for addr in (0xc28340,0xc29e70):r.uc.hook_add(UC_HOOK_CODE,callback,begin=addr,end=addr)
        stats=install_reference_touch_host_packet(runtimes[1]);rng=random.Random(20261108120);a=runtimes[0]
        for case in range(4000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj));a.write(obj+8,'<Q',service);a.write(service,'<Q',vtable);a.write(vtable+40,'<Q',0xc29e70)
            for i in range(24):a.write(source+i*32+8,'<H',rng.choice([0,1,254,65535]))
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            for r,trace in zip(runtimes,traces):trace.clear();r.uc.mem_write(obj,before);r.call(0x2d99d4,obj,source,case%24,device)
            self.assertEqual(traces[0],traces[1],case);self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        for key,value in stats.items():self.assertGreater(value,0,key)
