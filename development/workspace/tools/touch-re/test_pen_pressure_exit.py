import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class PressureExitOracleTests(unittest.TestCase):
    def test_exit_and_free_list(self):
        from stock_runtime import StockRuntime
        from reference_pressure_exit_hook import apply
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, manager, output, bounds = (r.alloc(n) for n in (0x180,0xd00,16,16))
        nodes = [r.alloc(0xc0) for _ in range(10)]
        rng = random.Random(2026110904)
        r.write(bounds,'<4i',-10000,10000,-10000,10000)
        for i in range(4000):
            r.uc.mem_write(obj,rng.randbytes(0x180))
            r.uc.mem_write(output,rng.randbytes(16))
            r.write(obj+8,'<Q',manager)
            count = rng.randrange(9)
            r.write(obj+0x10,'<Q',nodes[0] if count else 0)
            r.write(obj+0x98,'<HHh',rng.randrange(65536),rng.randrange(65536),rng.randint(-32768,32767))
            r.write(obj+0xa5,'<2B',rng.randrange(2),count)
            r.write(manager+0xc80,'<Q',nodes[-1])
            for j,ptr in enumerate(nodes):
                r.uc.mem_write(ptr,rng.randbytes(0xc0))
                r.write(ptr+0x18,'<Q',nodes[j+1] if j+1<count else 0)
                r.write(ptr,'<2i',*(rng.randint(-10500,10500) for _ in range(2)))
                r.write(ptr+0xa8,'<I',rng.choice((0,1,2,2)))
                r.write(ptr+0x98,'<I',rng.choice((0,1,1,1,2,2)))
            addresses=[obj,manager+0xc80,output,*nodes]
            sizes=[0x180,8,16,*([0xc0]*10)]
            initial=[bytes(r.uc.mem_read(p,n)) for p,n in zip(addresses,sizes)]
            expected_return=apply(r,obj,output,bounds)
            expected=[bytes(r.uc.mem_read(p,n)) for p,n in zip(addresses,sizes)]
            for p,data in zip(addresses,initial):r.uc.mem_write(p,data)
            result=r.call(0x5ebc20,obj,output,bounds)
            self.assertEqual(result,expected_return,i)
            for p,data in zip(addresses,expected):
                actual=bytes(r.uc.mem_read(p,len(data)))
                self.assertEqual(actual,data,(i,hex(p),[(hex(j),a,b) for j,(a,b) in enumerate(zip(actual,data)) if a!=b][:10]))
