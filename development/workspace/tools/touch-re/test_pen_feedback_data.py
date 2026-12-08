import os, random, unittest
@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class FeedbackDataTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_feedback_data_hook import run_feedback_data
        r=StockRuntime(os.environ['DUO2_STOCK_LIBRARY']);rng=random.Random(2026110989)
        obj,source,extra,cfg=[r.alloc(n) for n in (0x350,32,12,0xA100)]
        get=lambda p:r.read(p,'<Q')[0]
        feedback,guard=get(0xC2E080),get(0xC2E078)
        manager=0xD1D630;r.write(0xD20B40,'<B',1)
        r.write(get(0xC2DF88),'<B',1);r.write(get(0xC2DF90),'<Q',cfg)
        spans=[(obj,0x350),(source,32),(extra,12),(feedback,0x350),(guard,8),(manager,0x3510)]
        for case in range(12000):
            for p,n in spans:r.uc.mem_write(p,rng.randbytes(n))
            r.write(guard,'<Q',rng.randrange(2));r.write(feedback+0x25B,'<B',rng.randrange(2));r.write(obj+0x348,'<B',rng.randrange(2))
            r.write(cfg+0xA062,'<B',rng.randrange(2));r.write(source+28,'<B',rng.choice([0,1,255]));r.write(extra+5,'<B',rng.choice([0,1,255]))
            address=0x360818 if case%2 else 0x2F6DC0
            args=[manager,rng.getrandbits(32),0] if case%2 else [obj,source,extra]
            before=[bytes(r.uc.mem_read(p,n)) for p,n in spans]
            expected_return=run_feedback_data(r,address,args)
            expected=[bytes(r.uc.mem_read(p,n)) for p,n in spans]
            for (p,n),data in zip(spans,before):r.uc.mem_write(p,data)
            actual_return=r.call(address,*args)
            if expected_return is not None:self.assertEqual(actual_return,expected_return,(case,hex(address)))
            for index,((p,n),data) in enumerate(zip(spans,expected)):
                actual=bytes(r.uc.mem_read(p,n));self.assertEqual(actual,data,(case,index,hex(address),[(hex(i),a,b) for i,(a,b) in enumerate(zip(actual,data)) if a!=b][:12]))
