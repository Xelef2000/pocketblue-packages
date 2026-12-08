import os
import random
import struct
import unittest
from touch_detection_store import DetectionStore
from touch_owned_pen_rejection import PenRejectionProfile,PenRejectionState,PenFrame,reject_pen


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class PenRejectionOracleTests(unittest.TestCase):
    def test_whole_rejection_learning_and_histograms(self):
        from stock_runtime import StockRuntime
        r=StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj,frameptr,cfg=(r.alloc(n) for n in (0x19650,0xb900,0xea0))
        r.write(obj+0x16608,'<Q',cfg);r.write(r.symbol('g_EosTraceLoggingSeverity'),'<I',0)
        rng=random.Random(20261108136)
        for case in range(2000):
            profile=PenRejectionProfile(bool(case%2),bool(case%3),tuple(rng.randrange(2) for _ in range(2)),(30,42),(3.,26.,3.,38.),rng.randrange(2),(-10,10,-30,30,-60,60),rng.randrange(20))
            state=PenRejectionState(rng.randrange(2**32),rng.choice((0,1,698,699,700)),rng.randrange(-180,181),rng.randrange(2))
            frame=PenFrame(rng.randrange(2),(10.,20.),rng.choice((0,90,180,270)),rng.randrange(2),rng.choice((65535,rng.randrange(36000))),rng.randrange(2),rng.choice((75,140,141,235,236,345,346,360,361,400)),
                rng.randrange(2**32),rng.randrange(2**32),rng.randrange(2**32),[rng.randrange(2**32) for _ in range(16)])
            r.write(cfg+0xe95,'<3B',int(profile.radial_enabled),int(profile.border_enabled),profile.margin);r.write(cfg+0xe86,'<6h',*profile.sector_offsets)
            r.write(obj+0x165d8,'<2B',*profile.flips);r.write(obj+0x165e4,'<2H',*profile.dimensions);r.write(obj+0x1960c,'<4f',*profile.bounds);r.write(obj+0x16604,'<B',profile.angle_mode)
            r.write(obj+0x1961c,'<2IhB',state.total,state.count,state.learned,state.active)
            r.write(frameptr+0xb7d0,'<2fB',*frame.position,frame.present);r.write(frameptr+0xb7dc,'<IHB',frame.category,frame.orientation,frame.side);r.write(frameptr+0xb7e4,'<2H',frame.angle,frame.valid)
            r.write(frameptr+0xb76c,'<16I',*frame.histogram);r.write(frameptr+0xb7ac,'<3I',frame.radial_count,frame.border_count,frame.processed_count)
            store=DetectionStore()
            for i in range(48):
                record=bytearray(0x25c);status=rng.randrange(5);ring=rng.randrange(10)
                struct.pack_into('<I',record,0x3c,status);record[0x259]=ring
                struct.pack_into('<2f',record,0,rng.uniform(-2,32),rng.uniform(-2,44));struct.pack_into('<H',record,0x2e,rng.choice((0,15,16,100,32767,32768,65535)))
                for j in range(10):struct.pack_into('<I',record,0x78+j*0x30,rng.randrange(6))
                store.records[i]=bytes(record);store.active+=status in (1,2);store.allocated+=status!=0
            r.uc.mem_write(obj+0xf3e0,b''.join(store.records));r.write(obj+0x16520,'<2B',store.active,store.allocated)
            reject_pen(store,profile=profile,state=state,frame=frame);r.call(0x5ded24,obj,frameptr)
            self.assertEqual(bytes(r.uc.mem_read(obj+0xf3e0,48*0x25c)),b''.join(store.records),case)
            self.assertEqual(r.read(obj+0x1961c,'<2IhB'),(state.total,state.count,state.learned,state.active),case)
            self.assertEqual(r.read(frameptr+0xb7ac,'<3I'),(frame.radial_count,frame.border_count,frame.processed_count),case)
            self.assertEqual(r.read(frameptr+0xb76c,'<16I'),tuple(frame.histogram),case)
