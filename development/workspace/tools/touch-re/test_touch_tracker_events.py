import os
import random
import struct
import unittest
from touch_tracker_events import TrackerEventState
from touch_tracker_store import TrackerStore


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class TrackerEventsOracleTests(unittest.TestCase):
    def test_complete_timing_and_event_history(self):
        from stock_runtime import StockRuntime
        r=StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj,frame,inputs=r.alloc(0x3000),r.alloc(0xb800),r.alloc(32)
        rng=random.Random(20261108201)
        for case in range(4000):
            previous=rng.choice((rng.randrange(65536),0xffffffff,0xfffffffe))
            sequence=rng.choice((rng.randrange(65536),(previous+2)&65535))
            raw=bytearray(rng.randbytes(192));struct.pack_into('<H',raw,4,sequence)
            raw[13]=case%3
            state=TrackerEventState(previous_timing_sequence=previous,consecutive=rng.randrange(256),carried=rng.randrange(256))
            r.write(obj+0x2eb0,'<I',previous);r.uc.mem_write(frame+0xb6a4,bytes(raw))
            event=case%4;r.write(inputs+16,'<B',event)
            expected,flag=state.timing(raw,event=event)
            r.call(0x5c1918,obj,frame,inputs)
            self.assertEqual(bytes(r.uc.mem_read(frame+0xb6a4,192)),expected,case)
            self.assertEqual(r.read(inputs+16,'<B')[0],flag,case)
            self.assertEqual(r.read(obj+0x2eb0,'<I')[0],state.previous_timing_sequence,case)
            flags=tuple(rng.randrange(3) for _ in range(3))
            r.write(obj+0x2eae,'<2B',state.consecutive,state.carried)
            for offset,value in zip((0xb75d,0xaf80,0xaf84),flags):r.write(frame+offset,'<B',value)
            expected=state.history(event,*flags)
            r.call(0x5c1984,obj,frame,event)
            self.assertEqual(r.read(obj+0x2eae,'<2B'),expected,case)

    def test_sequence_retirement_and_forced_lift(self):
        from stock_runtime import StockRuntime
        r=StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj=r.alloc(0x3000);array=obj+0x748
        r.write(r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance'),'<B',1)
        shared=r.symbol('_ZZN25TouchProcessingSharedData8InstanceEvE8instance')
        rng=random.Random(20261108202)
        for case in range(2000):
            store=TrackerStore();store.order=rng.sample(range(20),case%21);store.active=rng.randrange(256)
            state=TrackerEventState(previous_sequence=rng.randrange(65536))
            sequence=(state.previous_sequence+rng.choice((0,1,9,10,11,65535)))&65535
            previous_source=rng.randrange(3)
            for i in range(20):
                record=bytearray(rng.randbytes(0x1f0))
                struct.pack_into('<I',record,0xd4,rng.randrange(7));struct.pack_into('<I',record,0x14c,rng.randrange(3))
                record[0x148]=rng.randrange(3);record[0x10d]=rng.randrange(4);record[0x190:0x198]=bytes(8)
                store.records[i]=bytes(record)
            address=lambda i:array+0x20+i*0x1f0
            r.uc.mem_write(array+0x20,b''.join(store.records));r.write(array,'<Q',address(store.order[0]) if store.order else 0)
            for a,b in zip(store.order,store.order[1:]):r.write(address(a)+0x190,'<Q',address(b))
            r.write(array+0x10,'<B',store.active);r.write(shared+0x20,'<I',previous_source)
            r.write(obj+0x2e68,'<H',state.previous_sequence)
            state.retire(store,sequence,previous_source=previous_source)
            r.call(0x5c189c,obj,sequence)
            self.assertEqual(r.read(obj+0x2e68,'<H')[0],state.previous_sequence,case)
            self.assertEqual(r.read(array+0x10,'<B')[0],store.active,case)
            node=r.read(array,'<Q')[0]
            for index in store.order:
                self.assertEqual(node,address(index),case);node=r.read(node+0x190,'<Q')[0]
            self.assertEqual(node,0,case)
            for i in range(20):
                actual=bytearray(r.uc.mem_read(address(i),0x1f0));actual[0x190:0x198]=bytes(8)
                self.assertEqual(bytes(actual),store.records[i],(case,i))
