import os
import random
import unittest
from touch_palm_state import PalmProfile,PalmState


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class PalmStateOracleTests(unittest.TestCase):
    def test_stateful_native_decay_and_lifetime(self):
        from stock_runtime import StockRuntime
        r=StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj,frame,cfg=(r.alloc(n) for n in (0x19650,0xb800,0xea0))
        r.write(obj+0x16608,'<Q',cfg)
        r.write(r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance'),'<B',1)
        rng=random.Random(20261108126)
        for scenario in range(100):
            profile=PalmProfile(bool(scenario%2),rng.choice((10,100,2550)),21,15,1,(30,42),2,rng.randrange(1,100),scenario%3)
            state=PalmState(profile)
            state.first=rng.randbytes(72*39);state.second=rng.randbytes(72*39)
            state.map_remaining=rng.randrange(256);state.map_previous=rng.randrange(65536)
            r.uc.mem_write(obj+0xaf80,state.first);r.uc.mem_write(obj+0xba78,state.second)
            r.write(obj+0x1652c,'<H',profile.decay_limit);r.write(obj+0x1652f,'<2B',state.map_remaining,int(profile.enabled))
            r.write(obj+0x16630,'<H',state.map_previous);r.write(obj+0x16528,'<2H',profile.rows,profile.columns)
            r.write(obj+0x1657a,'<H',0);r.write(obj+0x1657e,'<H',0)
            r.write(cfg+0xe7a,'<H',profile.duration);r.write(cfg+0xe98,'<B',profile.configured)
            sequence=65500
            for step in range(100):
                sequence=(sequence+rng.choice((0,1,9,10,11,100)))&65535
                if step%7==0:
                    state.current=sequence;state.observe_palm()
                    r.write(obj+0x1657a,'<H',profile.duration);r.write(obj+0x1657e,'<H',sequence)
                pen,source=rng.randrange(3),rng.randrange(3)
                r.write(frame+0xb6a8,'<H',sequence);r.write(frame+4,'<H',sequence)
                r.write(obj+0x16549,'<B',pen);r.write(obj+0x16535,'<B',source)
                state.decay(sequence);r.call(0x5db300,obj,frame)
                state.advance(sequence,pen=pen,source=source);r.call(0x5db1cc,obj,frame)
                self.assertEqual(bytes(r.uc.mem_read(obj+0xaf80,72*39)),state.first)
                self.assertEqual(bytes(r.uc.mem_read(obj+0xba78,72*39)),state.second)
                self.assertEqual(r.read(obj+0x1652f,'<B')[0],state.map_remaining)
                self.assertEqual(r.read(obj+0x16630,'<H')[0],state.map_previous)
                self.assertEqual(r.read(obj+0x1657a,'<4HB')[:4],(state.remaining,state.current,state.previous,state.active))
