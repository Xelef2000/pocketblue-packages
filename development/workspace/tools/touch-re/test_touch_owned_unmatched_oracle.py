import os
import random
import struct
import unittest
from touch_detection_store import DetectionStore
from touch_owned_unmatched import TapProfile,TapContext,handle_unmatched


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class UnmatchedOracleTests(unittest.TestCase):
    def test_whole_unmatched_and_tap_updates(self):
        from stock_runtime import StockRuntime
        r=StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj,cfg,frame=(r.alloc(n) for n in (0x19650,0xea0,16))
        r.write(obj+0x16608,'<Q',cfg);r.write(obj+0x16538,'<Q',frame)
        r.write(r.symbol('g_EosTraceLoggingSeverity'),'<I',0)
        rng=random.Random(20261108131);reasons=set()
        for case in range(2000):
            modes=[]
            for mode in range(2):
                data=bytearray(20);struct.pack_into('<5h',data,0,0,0,1,2,100)
                data[10:]=bytes((1,2,20,10,1,1,0,0,10,rng.randrange(1,10)));modes.append(bytes(data))
            profile=TapProfile(case%2,tuple(modes),10);context=TapContext(case%3)
            r.write(cfg+0x8d8,'<B',profile.single_mode);r.uc.mem_write(cfg+0xe30,b''.join(modes));r.write(cfg+0xe60,'<B',profile.posture_base)
            r.write(obj+0x19638,'<B',context.palm_gate);signals=(1.,)*256;r.write(obj+0xc590,'<256f',*signals)
            store=DetectionStore()
            for index in range(48):
                record=bytearray(0x25c);status=rng.randrange(5);record[0x259]=rng.randrange(10)
                struct.pack_into('<I',record,0x3c,status);struct.pack_into('<H',record,0x2c,rng.randrange(1,25));struct.pack_into('<H',record,0x254,rng.randrange(1,20))
                record[0x41]=rng.randrange(2);record[0x42]=rng.randrange(2);record[0x47]=rng.randrange(2)
                for ring in range(10):
                    struct.pack_into('<6fI',record,0x60+ring*0x30,5.,5.,20.,0.,20.,0.,4 if case%2 else rng.choice((0,1,2,4)))
                store.records[index]=bytes(record);store.active+=status in (1,2);store.allocated+=status!=0
            r.uc.mem_write(obj+0xf3e0,b''.join(store.records));r.write(obj+0x16520,'<2B',store.active,store.allocated)
            posture=rng.randrange(2);flag=rng.randrange(2);count=rng.randrange(3)
            r.write(obj+0x16580,'<B',posture);r.write(frame+8,'<B',flag);r.write(obj+0xf3de,'<B',count)
            actions=handle_unmatched(store,profile=profile,context=context,posture=posture,frame_flag=flag,detection_count=count,
                signals=signals,palm_lookup=lambda record,gate:False)
            reasons.update(a[2] for a in actions);r.call(0x5de180,obj)
            self.assertEqual(bytes(r.uc.mem_read(obj+0xf3e0,48*0x25c)),b''.join(store.records),case)
            self.assertEqual(r.read(obj+0x16520,'<2B'),(store.active,store.allocated),case)
            self.assertEqual(r.read(obj+0x19638,'<B')[0],context.palm_gate,case)
        self.assertIn('accepted',reasons)
