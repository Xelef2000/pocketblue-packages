import os
import random
import struct
import unittest
from touch_track_filters import blob_size, coordinate_iir, distance_bucket


class FilterTests(unittest.TestCase):
    def test_gates_and_wrapping(self):
        self.assertEqual(blob_size((3., 4.), (0, 0, 65535, 65535), .5, 0, 1), (0., 0.))
        self.assertEqual(blob_size((3., 4.), (0, 0, 1, 1), .5, 1, 2), (3., 4.))
        self.assertEqual(coordinate_iir((1., 2.), (3., 4.), .5, 2), (1., 2.))
        self.assertEqual(distance_bucket(255, 4., 5., 2., 0, 0), (0, 2., 2., 2.))


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class FilterOracleTests(unittest.TestCase):
    def test_whole_objects_and_stateful_histories(self):
        from stock_runtime import StockRuntime
        from unicorn import arm64_const as arm
        from reference_touch_track_filters_hook import calculate, ADDRESSES, INLINE, inline_calculate
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, report, cfg, velocity = r.alloc(0x200), r.alloc(0x40), r.alloc(16), r.alloc(16)
        r.write(0xd2e408, '<Q', cfg)
        r.write(0xd2e3e8, '<Q', velocity)
        rng = random.Random(2026110804)
        for address, name in ADDRESSES.items():
            for i in range(4000):
                # Keep the prior oracle output between history steps, including
                # a config change without resetting the cached half-period.
                if i % 32 == 0 or name not in ('iir', 'bucket'):
                    r.uc.mem_write(obj, rng.randbytes(0x200))
                    for offset in (0x18, 0x50, 0x80, 0x168, 0x1d8, 0x1e0):
                        r.write(obj+offset, '<2f', rng.uniform(-100., 100.), rng.uniform(-100., 100.))
                    r.write(0xd2e430, '<Q', 0)
                    r.write(0xd2e428, '<H', 0)
                r.uc.mem_write(report, rng.randbytes(0x40))
                r.write(report, '<2f', rng.choice([0., -0., rng.uniform(-200., 200.)]), rng.uniform(-200., 200.))
                r.write(report+0x30, '<B', i % 3)
                alpha = rng.choice([0., 1., rng.uniform(-.5, 1.5)])
                r.write(cfg, '<fB', alpha, i % 3)
                r.write(obj+0x15a, '<B', i % 3)
                r.write(obj+0x15c, '<f', alpha)
                r.write(velocity+8, '<H', rng.choice([0, 1, 2, 8, 13, 255, 256, 65535]))
                distance = struct.unpack('<f', struct.pack('<f', rng.uniform(-10., 100.)))[0]
                before = bytes(r.uc.mem_read(obj, 0x200))
                global_before = bytes(r.uc.mem_read(0xd2e428, 16))
                calculate(r, name, obj, report, distance)
                expected = bytes(r.uc.mem_read(obj, 0x200))
                global_expected = bytes(r.uc.mem_read(0xd2e428, 16))
                r.uc.mem_write(obj, before)
                r.uc.mem_write(0xd2e428, global_before)
                r.uc.reg_write(arm.UC_ARM64_REG_S0, struct.unpack('<I', struct.pack('<f', distance))[0])
                r.call(address, obj, report)
                self.assertEqual(bytes(r.uc.mem_read(obj, 0x200)), expected, (name, i))
                self.assertEqual(bytes(r.uc.mem_read(0xd2e428, 16)), global_expected, (name, i))

                r.uc.mem_write(obj, before)
                r.uc.mem_write(0xd2e428, global_before)
                inline_calculate(r, name, obj, report, distance)
                inline_expected = bytes(r.uc.mem_read(obj, 0x200))
                inline_global = bytes(r.uc.mem_read(0xd2e428, 16))
                r.uc.mem_write(obj, before)
                r.uc.mem_write(0xd2e428, global_before)
                r.uc.reg_write(arm.UC_ARM64_REG_X19, obj)
                r.uc.reg_write(arm.UC_ARM64_REG_X20, report)
                r.uc.reg_write(arm.UC_ARM64_REG_X8, 0xd2e000)
                r.uc.reg_write(arm.UC_ARM64_REG_S10, 0x3f800000)
                r.uc.reg_write(arm.UC_ARM64_REG_S0, struct.unpack('<I', struct.pack('<f', distance))[0])
                start, end = next((a, b) for a, (n, b) in INLINE.items() if n == name)
                r.call(start, stop_at=end)
                self.assertEqual(bytes(r.uc.mem_read(obj, 0x200)), inline_expected, ('inline', name, i))
                self.assertEqual(bytes(r.uc.mem_read(0xd2e428, 16)), inline_global, ('inline', name, i))
                if name == 'iir':
                    self.assertEqual(r.uc.reg_read(arm.UC_ARM64_REG_D0), r.read(obj+0x160, '<Q')[0])
                elif name == 'rectangle':
                    self.assertEqual(r.uc.reg_read(arm.UC_ARM64_REG_W8), r.read(obj+0xd4, '<I')[0])
                    self.assertEqual(r.uc.reg_read(arm.UC_ARM64_REG_S8), 0)
                    self.assertEqual(r.uc.reg_read(arm.UC_ARM64_REG_S11), 0)
