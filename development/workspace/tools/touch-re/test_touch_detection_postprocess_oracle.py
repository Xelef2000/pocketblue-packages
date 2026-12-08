import os
import random
import struct
import unittest
from touch_detection_store import DetectionStore
from touch_palm_state import PalmProfile,PalmState
from touch_detection_postprocess import DetectionPostprocess


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class PostprocessOracleTests(unittest.TestCase):
    def test_whole_owned_postprocess(self):
        from stock_runtime import StockRuntime
        r=StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj,cfg=(r.alloc(n) for n in (0x19650,0xe80))
        r.write(obj+0x16608,'<Q',cfg)
        r.write(r.symbol('g_EosTraceLoggingSeverity'),'<I',0)
        rng=random.Random(20261108127)
        for case in range(3000):
            store=DetectionStore();palm=PalmState(PalmProfile(True,100,21,15,1,(30,42),2,100,0))
            post=DetectionPostprocess();post.state=rng.randbytes(59)
            for index in range(48):
                record=bytearray(rng.randbytes(0x25c));status=rng.randrange(5)
                struct.pack_into('<I',record,0x3c,status);record[0x259]=rng.randrange(10)
                struct.pack_into('<I',record,0x78+record[0x259]*0x30,rng.choice((1,1,5,4,0)))
                store.records[index]=bytes(record);store.active+=status in (1,2);store.allocated+=status!=0
            palm.remaining,palm.current,palm.previous=(rng.randrange(65536) for _ in range(3));palm.active=rng.randrange(2)
            state=bytearray(post.state);struct.pack_into('<3HB2B',state,48,palm.remaining,palm.current,palm.previous,palm.active,0,0)
            r.uc.mem_write(obj+0xf3e0,b''.join(store.records));r.write(obj+0x16520,'<2B',store.active,store.allocated)
            r.uc.mem_write(obj+0x1654a,bytes(state));r.write(cfg+0xe7a,'<H',palm.profile.duration)
            post.run(store,palm);r.call(0x5dab48,obj)
            self.assertEqual(bytes(r.uc.mem_read(obj+0xf3e0,48*0x25c)),b''.join(store.records),case)
            self.assertEqual(bytes(r.uc.mem_read(obj+0x1654a,59)),post.state,case)
            self.assertEqual(r.read(obj+0x16520,'<2B'),(store.active,store.allocated),case)
