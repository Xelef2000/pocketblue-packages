import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class RawHeatTests(unittest.TestCase):
    def test_raw_sections_and_stride(self):
        from stock_runtime import StockRuntime
        from reference_touch_raw_heat_hook import install_reference_touch_raw_heat
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in runtimes:
            obj,parser,source,out,cfg=[r.alloc(n) for n in (0x20000,128,8192,16,256)]
            r.write(r.read(0xc2df88,'<Q')[0],'<B',1);r.write(r.read(0xc2df90,'<Q')[0],'<Q',cfg)
        stats=install_reference_touch_raw_heat(runtimes[1]);rng=random.Random(20261108114);a=runtimes[0]
        for case in range(4000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj));region=case%2;rows,cols=rng.choice([1,10,21]),rng.choice([1,15,30])
            a.write(cfg+region*0x3c+0x3c,'<2H',rows,cols);a.write(source+6,'<2B',1,8)
            if case%3==0:a.write(source,'<I',rows*cols+16);a.write(source+8,'<2I',0,rows*cols)
            else:
                cursor=source+8
                for _ in range(case%8):
                    length=rng.randrange(cols+1);a.write(cursor,'<2I',rng.randrange(rows)*cols,length);cursor+=8+length
                a.write(source,'<I',cursor-source)
                if case%8==0:a.write(source+12,'<I',0)
            before=bytes(a.uc.mem_read(obj,a.heap-obj));returns=[]
            for r in runtimes:r.uc.mem_write(obj,before);returns.append(r.call(0x337d0c,obj,source,region,out,out+8))
            self.assertEqual(returns[0],returns[1],case);self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
            a.write(parser+0x14,'<Q',obj);a.write(parser+0x1c,'<I',case%4);a.write(parser+0x20,'<2H',cols,rows)
            before=bytes(a.uc.mem_read(obj,a.heap-obj));returns=[];data=obj+0x2164 if case%5==0 else source
            for r in runtimes:r.uc.mem_write(obj,before);returns.append(r.call(0x34f0a0,parser,data))
            self.assertEqual(returns[0],returns[1],case);self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        for key,value in stats.items():
            if key!='fallback':self.assertGreater(value,0,key)
        self.assertEqual(stats['fallback'],0)
