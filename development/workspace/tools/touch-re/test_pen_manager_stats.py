import os, random, unittest
@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class ManagerStatsTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_manager_stats_hook import run_manager_stats
        r=StockRuntime(os.environ['DUO2_STOCK_LIBRARY']);rng=random.Random(2026110990)
        obj,source,history,area=[r.alloc(n) for n in (0x3510,0x1360,0x170,0x3000)]
        study,zero,position=area,area+0x100,area+0x200
        spans=[(obj,0x3510),(source,0x1360),(area,0x3000),(history,0x170)]
        for case in range(6000):
            for p,n in spans:r.uc.mem_write(p,rng.randbytes(n))
            r.write(obj+0x34F8,'<Q',history)
            for off,stats,outer,values in ((0x3490,study,area+0x300,area+0x400),(0x3498,zero,area+0x320,area+0xC00)):
                r.write(obj+off,'<Q',stats if rng.randrange(5) else 0)
                r.write(stats+0x10,'<Q',outer);r.write(outer,'<3Q',values,values+0x800,values+0x800);r.write(stats+0x50,'<I',256)
            r.write(obj+0x34A0,'<Q',position if rng.randrange(5) else 0)
            r.write(obj+0x294,'<I',rng.choice([0,11]));r.write(obj+0x2B0,'<I',rng.randrange(8));r.write(obj+0x2B8,'<I',rng.randrange(3))
            r.write(obj+0x288,'<2I',rng.randrange(8),rng.randrange(8))
            for off in (0x2D0,0x487,0x488,0x489,0x48A,0x48B):r.write(obj+off,'<B',rng.randrange(2))
            r.write(position+0x90,'<3Q',area+0x1400,area+0x1430,area+0x1460)
            r.write(area+0x1400,'<2IQQQ',10,110,rng.choice([0,10]),0,area+0x1800)
            r.write(area+0x1430,'<3dQQ',-5.,5.,1.,0,area+0x1A00)
            r.write(area+0x1460,'<5Q',area+0x1500,area+0x1530,area+0x1530,5,area+0x1C00)
            r.write(area+0x1500,'<6d',-10.,-2.,0.,2.,5.,10.)
            for off in (0x4FD,0x50D,0x519):r.write(obj+off,'<B',rng.randrange(2))
            for off in (0x4F5,0x505):r.write(obj+off,'<d',rng.choice([float('nan'),rng.uniform(-15,15)]))
            r.write(obj+0x515,'<I',rng.randrange(150))
            address=(0x362AEC,0x361E48,0x362C38)[case%3]
            before=[bytes(r.uc.mem_read(p,n)) for p,n in spans]
            run_manager_stats(r,address,obj,source)
            expected=[bytes(r.uc.mem_read(p,n)) for p,n in spans]
            for (p,n),data in zip(spans,before):r.uc.mem_write(p,data)
            r.call(address,obj,source)
            for index,((p,n),data) in enumerate(zip(spans,expected)):
                actual=bytes(r.uc.mem_read(p,n));self.assertEqual(actual,data,(case,index,hex(address),[(hex(i),a,b) for i,(a,b) in enumerate(zip(actual,data)) if a!=b][:12]))
