import os
import random
import struct
import unittest
from touch_firmware_reports import FirmwareReports
from touch_packet import decode_record


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class FirmwareReportsOracleTests(unittest.TestCase):
    def test_retained_storage_and_metadata(self):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, info, source = r.alloc(128), r.alloc(0xf000), r.alloc(512)
        r.write(obj+0x14, '<Q', info)
        r.write(info+0xd930, '<I', 0)
        rng = random.Random(20261108139)
        for case in range(2000):
            width, height = rng.choice(((0, 1), (30, 21), (30, 42), (60, 42)))
            r.write(obj+0x20, '<2H', width, height)
            raw = bytearray(rng.randbytes(512))
            raw[0] = 18
            raw[4] = case % 21
            for index in range(raw[4]):
                offset = 8+index*20
                struct.pack_into('<2f', raw, offset,
                    rng.choice((0., 1., 2., 19., 28., float('nan'), float('inf'))),
                    rng.choice((0., 1., 2., 19., 28., float('nan'), float('inf'))))
                raw[offset+12] = rng.randrange(13)
            r.uc.mem_write(source, bytes(raw))
            owned = FirmwareReports()
            owned.records = [rng.randbytes(52) for _ in range(20)]
            r.uc.mem_write(info+0xd0ec, b''.join(owned.records))
            owned.position = (3., 5.)
            owned.history_flags = (1, 1)
            r.write(info+0xd8b4, '<2f', *owned.position)
            r.write(info+0xd8bc, '<2B', *owned.history_flags)
            owned.decode(decode_record(bytes(raw)).values[0], width=width, height=height)
            r.call(0x33e76c, obj, source)
            self.assertEqual(bytes(r.uc.mem_read(info+0xd0ec, 20*52)), b''.join(owned.records), case)
            self.assertEqual(r.read(info+0xd0e8, '<B')[0], owned.count, case)
            self.assertEqual(bytes(r.uc.mem_read(info+0xd8b4, 8)), struct.pack('<2f', *owned.position), case)
            self.assertEqual(r.read(info+0xd8bc, '<2B'), owned.history_flags, case)
