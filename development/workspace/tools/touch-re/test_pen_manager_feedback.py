import os, random, unittest
@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class ManagerFeedbackTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_manager_feedback_hook import make_manager_feedback,send_debug_identity
        r=StockRuntime(os.environ['DUO2_STOCK_LIBRARY']);rng=random.Random(2026110991)
        source,history,cfg=[r.alloc(n) for n in (0x1360,0x170,0xA100)]
        obj=0xD1D630;r.write(0xD20B40,'<B',1)
        get=lambda p:r.read(p,'<Q')[0]
        feedback,guard=get(0xC2E080),get(0xC2E078)
        r.write(get(0xC2DF88),'<B',1);r.write(get(0xC2DF90),'<Q',cfg)
        run=make_manager_feedback(r)
        spans=[(obj,0x3510),(source,0x1360),(history,0x170),(feedback,0x350),(guard,8),(0xD1D620,4)]
        for case in range(9000):
            for p,n in spans:r.uc.mem_write(p,rng.randbytes(n))
            r.write(obj+0x34F8,'<Q',history);r.write(guard,'<Q',rng.randrange(2))
            r.write(feedback+0x25A,'<2B',0,rng.randrange(2));r.write(feedback+0x348,'<B',rng.randrange(2));r.write(cfg+0xA062,'<B',rng.randrange(2))
            r.write(obj+0x482,'<B',rng.randrange(2));r.write(obj+0x474,'<I',rng.choice([0,1,2,3]))
            r.write(source+0x30,'<I',rng.randrange(40))
            address=0x360958 if case%2 else 0x2FA048
            args=[obj,source] if case%2 else [feedback,rng.choice([0,1,2,3])]
            before=[bytes(r.uc.mem_read(p,n)) for p,n in spans]
            (run if case%2 else lambda *a:send_debug_identity(r,*a))(*args)
            expected=[bytes(r.uc.mem_read(p,n)) for p,n in spans]
            for (p,n),data in zip(spans,before):r.uc.mem_write(p,data)
            r.call(address,*args)
            for index,((p,n),data) in enumerate(zip(spans,expected)):
                actual=bytes(r.uc.mem_read(p,n));self.assertEqual(actual,data,(case,index,hex(address),[(hex(i),a,b) for i,(a,b) in enumerate(zip(actual,data)) if a!=b][:12]))
