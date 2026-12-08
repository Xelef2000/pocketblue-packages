import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class HeatStitchTests(unittest.TestCase):
    def test_whole_pairing_and_stitch(self):
        from stock_runtime import StockRuntime
        from reference_touch_heat_stitch_hook import install_reference_touch_heat_stitch
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)];traces=[[],[]]
        for r,trace in zip(runtimes,traces):
            parser,info,cfg=[r.alloc(n) for n in (0x7000,0x20000,128)]
            r.write(r.symbol('g_EosTraceLoggingSeverity'),'<I',0)
            for ptr in (0xc2dfc8,0xc2df88):r.write(r.read(ptr,'<Q')[0],'<B',1)
            r.write(r.read(0xc2df90,'<Q')[0],'<Q',cfg)
            def callback(uc,address,size,unused,trace=trace):
                trace.append(address);uc.reg_write(arm.UC_ARM64_REG_X0,(case%2) if address==0xc28d00 else (1-case%2));uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            for addr in (0xc28d00,0xc29260):r.uc.hook_add(UC_HOOK_CODE,callback,begin=addr,end=addr)
        stats=install_reference_touch_heat_stitch(runtimes[1]);rng=random.Random(20261108113);a=runtimes[0]
        for case in range(3000):
            a.uc.mem_write(parser,rng.randbytes(a.heap-parser));a.write(parser+0x20,'<2H',rng.choice([0,1,14,30,60]),rng.choice([0,1,15,21,31,60]))
            a.write(cfg+0x46,'<B',(case//3)%3);a.write(cfg+0x48,'<B',case%3)
            for off in (0,0xecec):
                a.write(info+off,'<B',rng.randrange(3));a.write(info+off+4,'<B',rng.randrange(3));a.write(info+off+7,'<B',rng.randrange(3));a.write(info+off+0xd0e4,'<B',rng.randrange(3))
                a.write(info+off+0xd827,'<B',rng.choice([0,1,4,8,15,16,17,31]))
            first=rng.randrange(65536);a.write(info+0xd80c,'<H',first);a.write(info+0x1c4f8,'<H',first if case%2 else rng.randrange(65536))
            before=bytes(a.uc.mem_read(parser,a.heap-parser))
            for address in (0x350b00,0x351888):
                returns=[]
                for r,trace in zip(runtimes,traces):trace.clear();r.uc.mem_write(parser,before);returns.append(r.call(address,parser,info))
                self.assertEqual(returns[0],returns[1],(case,address));self.assertEqual(traces[0],traces[1],case)
                self.assertEqual(bytes(a.uc.mem_read(parser,a.heap-parser)),bytes(runtimes[1].uc.mem_read(parser,a.heap-parser)),(case,address))
        for key,value in stats.items():
            if key!='logging_fallback':self.assertGreater(value,0,key)
