import os
import random
import struct
import unittest
from touch_tracker_frame import tracking_inputs


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class TrackerFrameOracleTests(unittest.TestCase):
    def test_complete_metadata_with_source_and_interval_boundaries(self):
        from stock_runtime import StockRuntime
        r=StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj,output,inputs,general,prepare,matching,reports=[r.alloc(n) for n in (0x3000,32,32,544,32,48,52)]
        shared=r.symbol('_ZZN25TouchProcessingSharedData8InstanceEvE8instance')
        r.write(r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance'),'<B',1)
        r.write(inputs,'<2Q',general,reports)
        rng=random.Random(20261108191)
        for case in range(3000):
            raw=rng.randbytes(544)
            count=rng.choice((0,1,2,3,255));threshold=rng.randrange(65536)
            current=rng.randrange(4);previous=rng.randrange(256);irregular=case%3
            nreports=rng.randrange(49);gate=rng.randrange(256)
            r.uc.mem_write(general,raw);r.uc.mem_write(prepare,bytes(32));r.uc.mem_write(matching,bytes(48))
            r.write(shared+0x20,'<2I',previous,current);r.write(obj+0x2ea8,'<B',count)
            r.write(obj+0x2eaa,'<2H',rng.randrange(65536),threshold)
            r.write(inputs+16,'<3B',irregular,nreports,gate)
            expected=tracking_inputs(raw,report_count=nreports,gate=gate,current_source=current,
                previous_source=previous,irregular=irregular,regional_count=count,blocked_threshold=threshold)
            r.call(0x5c15fc,obj,output,inputs,prepare,matching)
            a=bytearray(r.uc.mem_read(prepare,32));b=bytearray(r.uc.mem_read(matching,48))
            self.assertEqual(struct.unpack_from('<2Q',a),(general+0x20,reports),case)
            self.assertEqual(struct.unpack_from('<3Q',b,8),(output,obj+0x2e6c,general+0x20),case)
            a[:16]=bytes(16);b[8:32]=bytes(24)
            self.assertEqual((bytes(a),bytes(b)),expected,case)
