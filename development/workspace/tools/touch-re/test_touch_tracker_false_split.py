import os
import random
import struct
import unittest
from touch_tracker_store import TrackerStore
from touch_tracker_false_split import false_separation


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class TrackerFalseSplitOracleTests(unittest.TestCase):
    def test_complete_false_separation_state_changes(self):
        from stock_runtime import StockRuntime
        r=StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj,group,indices,tracks,cfg=[r.alloc(n) for n in (128,16,32,0x2740,128)]
        r.write(obj+0x38,'<Q',tracks);r.write(obj+0x50,'<Q',cfg)
        r.write(r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance'),'<B',1)
        shared=r.symbol('_ZZN25TouchProcessingSharedData8InstanceEvE8instance')
        rng=random.Random(20261108171)
        for case in range(4000):
            store=TrackerStore()
            order=rng.sample(range(20),20);count=case%10;detected=(case//10)%10
            sequence=rng.randrange(65536);previous=rng.randrange(3)
            age_limit=rng.choice((0.,10.,100.,256.,float('nan')))
            missed_limit=rng.randrange(8)
            delta,radius_step=map(lambda x:struct.unpack('<f',struct.pack('<f',x))[0],(rng.uniform(0,1),rng.uniform(0,10)))
            for i in range(20):
                record=bytearray(rng.randbytes(0x1f0))
                struct.pack_into('<I',record,0xd4,rng.choice((0,1,2,3,4,5)))
                struct.pack_into('<I',record,0x14c,rng.randrange(3));record[0x10d]=rng.randrange(4)
                struct.pack_into('<H',record,0xfc,(sequence+rng.randrange(-300,300))&65535)
                record[0x104]=rng.randrange(7)
                struct.pack_into('<f',record,0xf8,rng.uniform(0,20))
                struct.pack_into('<f',record,0x144,rng.uniform(0,20))
                store.records[i]=bytes(record)
            r.uc.mem_write(tracks+0x20,b''.join(store.records))
            r.uc.mem_write(indices,bytes(order));r.write(group+1,'<2B',detected,count)
            r.write(cfg+0x10,'<f',age_limit);r.write(cfg+0x4c,'<f',radius_step);r.write(cfg+0x57,'<B',missed_limit)
            r.write(obj+0x58,'<f',delta);r.write(shared+0x20,'<I',previous)
            expected=false_separation(store,order[:count],detected,sequence,age_limit=age_limit,
                missed_limit=missed_limit,radius_step=radius_step,delta=delta,previous_source=previous,first_index=order[0])
            actual=r.call(0x5bfe74,obj,group,sequence,indices)
            self.assertEqual(actual,int(expected),case)
            self.assertEqual(bytes(r.uc.mem_read(tracks+0x20,20*0x1f0)),b''.join(store.records),case)
