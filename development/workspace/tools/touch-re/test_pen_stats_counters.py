import os, random, struct, unittest
@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class StatsCounterTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from unicorn import arm64_const as arm
        from reference_pen_stats_counters_hook import run_stats, ADDRESSES
        r=StockRuntime(os.environ['DUO2_STOCK_LIBRARY']);rng=random.Random(2026110988)
        obj,outer,counters,recent=[r.alloc(n) for n in (0x100,24,0x800,241)]
        spans=[(obj,0x100),(counters,0x800),(recent,241)]
        for case in range(14000):
            for p,n in spans:r.uc.mem_write(p,rng.randbytes(n))
            r.write(obj+0x10,'<Q',outer);r.write(outer,'<3Q',counters,counters+0x800,counters+0x800)
            r.write(obj+0x50,'<I',rng.randrange(257));r.write(recent+6,'<B',rng.randrange(9))
            for i in range(8):r.write(recent+18+i*29,'<f',rng.choice([rng.uniform(-100,100),3.4028234663852886e38,-3.4028234663852886e38,float('nan'),float('inf'),float('-inf')]))
            address=ADDRESSES[case%len(ADDRESSES)]
            args=[obj,*[rng.choice([0,1,2,3,rng.getrandbits(32)]) for _ in range(4)]]
            if address in (0x3A2E28,0x3A28A4):args[1]=rng.randrange(300)
            if address==0x3A9E50:args[1]=recent
            floats=[rng.choice([float('nan'),float('inf'),float('-inf'),rng.uniform(-150,200)]) for _ in range(2)]
            before=[bytes(r.uc.mem_read(p,n)) for p,n in spans]
            run_stats(r,address,args,floats)
            expected=[bytes(r.uc.mem_read(p,n)) for p,n in spans]
            for (p,n),data in zip(spans,before):r.uc.mem_write(p,data)
            for reg,value in zip((arm.UC_ARM64_REG_S0,arm.UC_ARM64_REG_S1),floats):r.uc.reg_write(reg,struct.unpack('<I',struct.pack('<f',value))[0])
            r.call(address,*args)
            for index,((p,n),data) in enumerate(zip(spans,expected)):
                actual=bytes(r.uc.mem_read(p,n));self.assertEqual(actual,data,(case,index,hex(address),[(hex(i),a,b) for i,(a,b) in enumerate(zip(actual,data)) if a!=b][:12]))
