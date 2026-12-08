import os
import random
import struct
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class TouchPacketOracleTests(unittest.TestCase):
    def test_decoded_fields_against_native_handlers(self):
        from stock_runtime import StockRuntime
        from touch_packet import decode_record
        r=StockRuntime(os.environ['DUO2_STOCK_LIBRARY']);obj,info,source=[r.alloc(n) for n in (128,0xf000,512)];rng=random.Random(20261108121)
        for case in range(3000):
            r.uc.mem_write(obj,rng.randbytes(r.heap-obj));r.write(obj+0x14,'<Q',info);r.write(obj+0x20,'<2H',30,21);r.write(info+0xd930,'<I',0)
            packet=bytes([3,0,8,0])+rng.randbytes(7)+bytes([case%5]);r.uc.mem_write(source,packet)
            update=decode_record(packet);self.assertEqual(r.call(0x33d8b8,obj,source),0);self.assertEqual(bytes(r.uc.mem_read(info+0x88,8)),update.values[0])
            count=case%17;packet=bytes([4,0,4+count*4,0,count,case%256,0,0])+rng.randbytes(count*4);r.uc.mem_write(source,packet);r.write(obj+0x1c,'<I',case%2)
            update=decode_record(packet);self.assertEqual(r.call(0x33d8dc,obj,source),0)
            self.assertEqual(r.read(info+0xd827,'<B')[0],count);self.assertEqual(r.read(info+0xd828,'<'+str(count)+'H'),update.values[1]);self.assertEqual(r.read(obj+0x41+case%2,'<B')[0],update.values[0])
            count=case%21;records=[]
            for _ in range(count):
                records.append(struct.pack('<2f',rng.uniform(-10,60),rng.uniform(-10,60))+rng.randbytes(4)+bytes([rng.randrange(13)])+rng.randbytes(7))
            packet=struct.pack('<BBH4B',18,0,4+20*count,count,0,0,0)+b''.join(records);r.uc.mem_write(source,packet)
            update=decode_record(packet);self.assertEqual(r.call(0x33e76c,obj,source),0)
            accepted=[b for b in update.values[0] if b.classification not in (9,10)];self.assertEqual(r.read(info+0xd0e8,'<B')[0],len(accepted))
            for i,b in enumerate(accepted):
                p=info+0xd0ec+i*52
                self.assertEqual(r.read(p,'<2f'),(b.x,b.y));self.assertEqual(r.read(p+0x18,'<4H'),b.bounds)
                self.assertEqual(r.read(p+0x26,'<5B'),(b.classification,b.flags,b.flags,b.noise,b.area))
                self.assertEqual(r.read(p+0x20,'<2H'),(b.age,b.age));self.assertEqual(r.read(p+0x2e,'<B')[0],b.border_flags)
