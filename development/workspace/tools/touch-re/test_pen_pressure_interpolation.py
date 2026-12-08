import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class PressureInterpolationOracleTests(unittest.TestCase):
    def test_complete_pressure_history(self):
        from stock_runtime import StockRuntime
        from reference_pressure_interpolation_hook import apply
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, cfg = r.alloc(0x180), r.alloc(0x100)
        nodes = [r.alloc(0xc0) for _ in range(9)]
        rng = random.Random(2026110902)
        for i in range(6000):
            r.uc.mem_write(obj, rng.randbytes(0x180))
            r.write(obj, '<Q', cfg)
            r.write(cfg+0x6c, '<H', rng.randrange(65536))
            r.write(obj+0x98, '<HHh', rng.randrange(65536), rng.randrange(65536), rng.randint(-32768,32767))
            r.write(obj+0xa0, '<I', rng.choice((0,1,2,4)))
            r.write(obj+0xa4, '<3B', rng.randrange(2), rng.randrange(2), rng.randrange(256))
            count = rng.randrange(9)
            r.write(obj+0x10, '<Q', nodes[0] if count else 0)
            for j, ptr in enumerate(nodes):
                r.uc.mem_write(ptr, rng.randbytes(0xc0))
                r.write(ptr+0x18, '<Q', nodes[j+1] if j+1 < count else 0)
                r.write(ptr+0xa8, '<I', rng.randrange(5))
            report = nodes[rng.randrange(count)] if count and i % 3 == 0 else nodes[-1]
            addresses = [obj, *nodes]
            sizes = [0x180, *([0xc0]*9)]
            initial = [bytes(r.uc.mem_read(p,n)) for p,n in zip(addresses,sizes)]
            leaf, force = i % 2 == 0, bool(rng.randrange(2))
            apply(r,obj,report,leaf=leaf,force=force)
            expected = [bytes(r.uc.mem_read(p,n)) for p,n in zip(addresses,sizes)]
            for p,data in zip(addresses,initial):r.uc.mem_write(p,data)
            r.call(0x5ecc68 if leaf else 0x5ec268,obj,report,int(force))
            for p,data in zip(addresses,expected):
                actual=bytes(r.uc.mem_read(p,len(data)))
                self.assertEqual(actual,data,(i,hex(p),[(hex(j),a,b) for j,(a,b) in enumerate(zip(actual,data)) if a!=b][:10]))
