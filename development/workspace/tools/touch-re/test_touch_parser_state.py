import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class ParserStateTests(unittest.TestCase):
    def test_whole_cycle_and_auxiliary(self):
        from stock_runtime import StockRuntime
        from reference_touch_parser_state_hook import install_reference_touch_parser_state
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in runtimes:
            parser,info,other,source=[r.alloc(n) for n in (0x7000,0xf000,0xf000,128)]
            r.write(r.symbol('g_EosTraceLoggingSeverity'),'<I',0)
        stats=install_reference_touch_parser_state(runtimes[1]);rng=random.Random(20261108115);a=runtimes[0]
        for case in range(3000):
            a.uc.mem_write(parser,rng.randbytes(a.heap-parser));a.write(parser+0x14,'<Q',info);a.write(parser+0x1c,'<I',case%3);a.write(parser+0x48,'<B',case%3)
            a.write(source+4,'<B',case%21);a.write(source+11,'<B',case%5)
            for p in (info,other):
                for off in (0xd0e4,0x60,0x64):a.write(p+off,'<B',rng.randrange(3))
            before=bytes(a.uc.mem_read(parser,a.heap-parser))
            for address,arg in ((0x34f194,source),(0x34cb40,source),(0x34f14c,other if case%2 else info),(0x3509f0,source),(0x33d8b8,source),(0x33d8dc,source)):
                returns=[]
                for r in runtimes:r.uc.mem_write(parser,before);returns.append(r.call(address,parser,arg))
                if address in (0x3509f0,0x33d8b8,0x33d8dc):self.assertEqual(returns[0],returns[1],(case,address))
                self.assertEqual(bytes(a.uc.mem_read(parser,a.heap-parser)),bytes(runtimes[1].uc.mem_read(parser,a.heap-parser)),(case,address))
        for key,value in stats.items():
            if key!='logging_fallback':self.assertGreater(value,0,key)
