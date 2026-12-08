import os
import random
import struct
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class KalmanOracleTests(unittest.TestCase):
    def setUp(self):
        from stock_runtime import StockRuntime
        self.r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        self.rng = random.Random(2026110809)
        self.obj, self.cfg, self.process = [self.r.alloc(n) for n in (0x200, 0xb0, 40)]
        self.r.write(0xd2e3e0, '<Q', self.cfg)
        self.r.write(0xd2e400, '<Q', self.process)

    def test_axis_stateful_whole_object(self):
        from reference_touch_kalman_hook import calculate_axis
        from reference_touch_velocity_hook import put_float
        from unicorn import arm64_const as arm
        r, rng, obj, cfg = self.r, self.rng, self.obj, self.cfg
        seen = set()
        for i in range(12000):
            if i % 24 == 0:
                r.uc.mem_write(obj, rng.randbytes(0x200))
                # Deliberately nonsymmetric finite matrices expose transposition;
                # these synthetic histories are not all physical covariances.
                r.write(obj+0xb0, '<8f', *[rng.uniform(0, 100) if j % 4 in (0, 3)
                                          else rng.uniform(0, .1) for j in range(8)])
            r.write(self.process, '<10I', *[rng.choice([0, 1, 100, 2**24+1, 2**32-1]) for _ in range(10)])
            r.write(cfg+0x48, '<22f', *[rng.uniform(.01, 1000) for _ in range(22)])
            r.write(obj+0x107, '<B', rng.choice([0, 1, 3, 255]))
            args = (rng.randrange(10), rng.randrange(3), rng.randrange(10), rng.randrange(2))
            interval = struct.unpack('<f', struct.pack('<f', rng.choice([0., .001, .01, .5, 1., 10., rng.uniform(.001, 30)])))[0]
            before = bytes(r.uc.mem_read(obj, 0x200))
            seen.add(calculate_axis(r, obj, interval, *args))
            expected = bytes(r.uc.mem_read(obj, 0x200))
            r.uc.mem_write(obj, before)
            put_float(r.uc, arm.UC_ARM64_REG_S0, interval)
            r.call(0x5c9e94, obj, *args)
            self.assertEqual(bytes(r.uc.mem_read(obj, 0x200)), expected, (i, args))
        self.assertEqual(seen, {'table', 'source-one', 'separation-floor'})

    def test_indexes_threshold_equality_and_fallback(self):
        from reference_touch_kalman_hook import calculate_indexes
        r, rng, obj, cfg = self.r, self.rng, self.obj, self.cfg
        out = r.alloc(8)
        seen = [set(), set()]
        for i in range(6000):
            speeds, noises = [sorted(rng.sample(range(1, 65535), 10)) for _ in range(2)]
            r.write(cfg+0x10, '<10H', *speeds)
            r.write(cfg+0x28, '<10H', *noises)
            r.write(obj+0x70, '<f', rng.choice([0., 65536., float(rng.choice(speeds)), rng.uniform(0, 65536)]))
            r.write(obj+0x88, '<H', rng.choice([0, 65535, rng.choice(noises), rng.randrange(65536)]))
            source = rng.randrange(3)
            before = bytes(r.uc.mem_read(obj, 0x200))
            expected = calculate_indexes(r, obj, source)
            for j, value in enumerate(expected):
                seen[j].add(value)
            r.write(out, '<Q', 0xabababababababab)
            r.call(0x5c9bd8, obj, out+2, out+5, source)
            self.assertEqual(bytes(r.uc.mem_read(obj, 0x200)), before, i)
            expected_bytes = bytearray(b'\xab'*8)
            expected_bytes[2], expected_bytes[5] = expected
            self.assertEqual(bytes(r.uc.mem_read(out, 8)), bytes(expected_bytes), i)
        self.assertEqual(seen, [set(range(10)), set(range(10))])

    def test_bucket_cached_pointer_and_half_period(self):
        from reference_touch_kalman_hook import calculate_bucket
        r, rng, obj, cfg = self.r, self.rng, self.obj, self.cfg
        alternate = r.alloc(0xb0)
        for i in range(6000):
            if i % 24 == 0:
                r.uc.mem_write(obj, rng.randbytes(0x200))
                r.write(obj+0x74, '<2f', rng.uniform(0, 100), rng.uniform(0, 100))
                r.write(0xd2e440, '<Q', 0)
                r.write(0xd2e450, '<Q', 0)
            r.write(0xd2e3e0, '<Q', rng.choice([cfg, alternate]))
            for ptr in (cfg, alternate):
                r.write(ptr+8, '<H', rng.choice([0, 1, 2, 3, 4, 254, 255, 256, 65535]))
            r.write(obj+0x48, '<f', rng.choice([0., -0., rng.uniform(0, 100)]))
            before = bytes(r.uc.mem_read(obj, 0x200))
            static_before = bytes(r.uc.mem_read(0xd2e438, 32))
            calculate_bucket(r, obj)
            expected = bytes(r.uc.mem_read(obj, 0x200))
            static_expected = bytes(r.uc.mem_read(0xd2e438, 32))
            r.uc.mem_write(obj, before)
            r.uc.mem_write(0xd2e438, static_before)
            r.call(0x5c99e4, obj)
            self.assertEqual(bytes(r.uc.mem_read(obj, 0x200)), expected, i)
            self.assertEqual(bytes(r.uc.mem_read(0xd2e438, 32)), static_expected, i)
