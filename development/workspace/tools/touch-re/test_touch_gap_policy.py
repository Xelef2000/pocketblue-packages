import os
import random
import unittest
import struct


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class GapPolicyTests(unittest.TestCase):
    def test_gap_state_and_bounds(self):
        from stock_runtime import StockRuntime
        from reference_touch_gap_policy_hook import install_reference_touch_gap_policy
        from unicorn import arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in runtimes:track,cfg=r.alloc(0x200),r.alloc(128)
        stats=install_reference_touch_gap_policy(runtimes[1]);rng=random.Random(20261108106);a=runtimes[0]
        values=[0.,-1.,4.,8.,10.,100.,float('nan'),float('inf'),-float('inf')]
        for case in range(7000):
            a.uc.mem_write(track,rng.randbytes(a.heap-track));a.write(track+0x198,'<I',case%4);a.write(track+0x1a0,'<Q',cfg);a.write(track+0x1c8,'<I',case%2)
            a.write(track+0x1c2,'<4B',*(rng.randrange(3) for _ in range(4)));a.write(track+0x1c6,'<H',rng.choice([0,1,400,65535]))
            a.write(cfg+8,'<2I',rng.choice([0,400,800,2**32-1]),800)
            a.write(track+0x38,'<2f',rng.choice(values),rng.choice(values));a.write(track+0x58,'<2f',rng.choice(values),rng.choice(values))
            before=bytes(a.uc.mem_read(track,a.heap-track));value=rng.choice(values+[800.,1200.]);margin=rng.choice([0,400,65535,65536])
            for address in (0x5c72c4,0x5c7388):
                returns=[]
                for r in runtimes:
                    r.uc.mem_write(track,before);r.uc.reg_write(arm.UC_ARM64_REG_S0,struct.unpack('<I',struct.pack('<f',value))[0]);returns.append(r.call(address,track,margin))
                if address==0x5c7388:self.assertEqual(returns[0],returns[1],case)
                self.assertEqual(bytes(a.uc.mem_read(track,a.heap-track)),bytes(runtimes[1].uc.mem_read(track,a.heap-track)),(case,address))
        for key,value in stats.items():self.assertGreater(value,0,key)
