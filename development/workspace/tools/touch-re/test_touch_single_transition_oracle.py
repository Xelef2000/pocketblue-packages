import os
import random
import struct
import unittest
from touch_detection_store import DetectionStore
from touch_single_transition import seed_single_contact


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class SingleTransitionOracleTests(unittest.TestCase):
    def test_complete_transition_seed(self):
        from stock_runtime import StockRuntime
        r=StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj,frame,region=(r.alloc(n) for n in (0x19650,0xb900,16))
        r.write(r.symbol('g_EosTraceLoggingSeverity'),'<I',0)
        r.write(r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance'),'<B',1)
        shared=r.symbol('_ZZN25TouchProcessingSharedData8InstanceEvE8instance')
        r.write(obj+0xc588,'<Q',region);rng=random.Random(20261108137)
        for case in range(2000):
            store=DetectionStore()
            for i in range(48):
                record=bytearray(rng.randbytes(0x25c));status=rng.randrange(5)
                struct.pack_into('<I',record,0x3c,status);store.records[i]=bytes(record)
                store.active+=status in (1,2);store.allocated+=status!=0
            report=bytearray(rng.randbytes(52));struct.pack_into('<3f',report,8,rng.uniform(0,30),rng.uniform(0,42),rng.uniform(0,5))
            r.uc.mem_write(obj+0xf3e0,b''.join(store.records));r.write(obj+0x16520,'<2B',store.active,store.allocated);r.uc.mem_write(frame+0xaf88,bytes(report))
            palm=rng.randrange(2);virtual=(case%2,0,20,0,20);source=rng.randrange(3);flag=rng.randrange(2);history=tuple(rng.randrange(3) for _ in range(2))
            r.write(obj+0x16580,'<B',palm);r.write(region,'<5B',*virtual);r.write(frame+0xb6e5,'<B',source);r.write(shared+0x1d,'<B',flag);r.write(frame+0xb758,'<2B',*history)
            old_sequence=rng.randrange(65536);sequence=rng.randrange(65536);r.write(obj+0x1662e,'<H',old_sequence);r.write(frame+0xb6a8,'<H',sequence)
            opened=seed_single_contact(store,report,palm_active=palm,virtual_region=virtual,source=source,shared_flag=flag,history_flags=history)
            r.call(0x5e5130,obj,frame)
            actual=bytes(r.uc.mem_read(obj+0xf3e0,48*0x25c));expected=b''.join(store.records)
            if actual!=expected:
                off=next(i for i,(a,b) in enumerate(zip(actual,expected)) if a!=b)
                self.fail((case,off//0x25c,hex(off%0x25c),actual[off:off+16].hex(),expected[off:off+16].hex()))
            self.assertEqual(r.read(obj+0x16520,'<2B'),(store.active,store.allocated),case)
            self.assertEqual(r.read(obj+0x1662e,'<H')[0],sequence if opened else old_sequence,case)
