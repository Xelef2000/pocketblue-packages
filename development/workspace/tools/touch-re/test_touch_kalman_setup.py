import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class KalmanSetupOracleTests(unittest.TestCase):
    def test_initialization_and_bypass_whole_object(self):
        from stock_runtime import StockRuntime
        from unicorn import arm64_const as arm
        from reference_touch_kalman_setup_hook import calculate_initialization
        from reference_touch_velocity_hook import put_float
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        rng = random.Random(2026110810)
        obj, process = r.alloc(0x200), r.alloc(40)
        r.write(0xd2e400, '<Q', process)
        seen = set()
        for i in range(6000):
            r.uc.mem_write(obj, rng.randbytes(0x200))
            r.write(process, '<10I', *[rng.choice([0, 1, 2**24+1, 2**32-1, rng.randrange(1000000)]) for _ in range(10)])
            r.write(obj+0xda, '<B', rng.choice([0, 1, 2, 255]))
            r.write(obj+0x8c, '<B', rng.randrange(10))
            put_float(r.uc, arm.UC_ARM64_REG_S8, rng.choice([0., -0., .001, .1, 10., rng.uniform(0, 100)]))
            from reference_touch_velocity_hook import get_float
            interval = get_float(r.uc, arm.UC_ARM64_REG_S8)
            before = bytes(r.uc.mem_read(obj, 0x200))
            seen.add(calculate_initialization(r, obj, interval))
            expected = bytes(r.uc.mem_read(obj, 0x200))
            expected_reg = r.uc.reg_read(arm.UC_ARM64_REG_W1)
            r.uc.mem_write(obj, before)
            r.uc.reg_write(arm.UC_ARM64_REG_X20, obj)
            r.call(0x5c960c, stop_at=0x5c96b0)
            self.assertEqual(bytes(r.uc.mem_read(obj, 0x200)), expected, i)
            self.assertEqual(r.uc.reg_read(arm.UC_ARM64_REG_W1), expected_reg, i)
        self.assertEqual(seen, {False, True})

    def test_snr_routing_whole_object_and_live_register(self):
        from stock_runtime import StockRuntime
        from unicorn import arm64_const as arm
        from reference_touch_kalman_setup_hook import calculate_snr
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        rng = random.Random(2026110811)
        obj, frame, cfg, region, thresholds, snrs = [r.alloc(n) for n in (0x200, 0x40, 0xb0, 0x300, 1024, 512)]
        r.write(0xd2e3e0, '<Q', cfg)
        seen = set()
        for i in range(10000):
            r.uc.mem_write(obj, rng.randbytes(0x200))
            r.write(obj+0x1e8, '<Q', region)
            mode, count, source = rng.choice([0, 1, 2, 3, 255]), rng.choice([0, 1, 2, 3, 30, 255]), rng.randrange(3)
            r.write(region, '<B', mode)
            r.uc.mem_write(region+0x1e4, rng.randbytes(256))
            r.write(frame+0x10, '<2Q', thresholds, snrs)
            r.write(frame+0x20, '<B', count)
            values = sorted([float(rng.randrange(200)) for _ in range(255)], reverse=True)
            r.write(thresholds, '<255f', *values)
            r.write(snrs, '<256H', *[rng.randrange(65536) for _ in range(256)])
            r.write(cfg+0x3c, '<H', rng.randrange(65536))
            r.write(obj+0x3c, '<f', rng.choice([0., 200., rng.choice(values), rng.uniform(-1, 201)]))
            r.write(obj+0x44, '<f', rng.choice([0., -.5, .5, 254.499, rng.uniform(0, 254)]))
            expected, path, _ = calculate_snr(r, obj, frame, source)
            seen.add(path)
            before = bytes(r.uc.mem_read(obj, 0x200))
            r.uc.reg_write(arm.UC_ARM64_REG_X20, obj)
            r.uc.reg_write(arm.UC_ARM64_REG_X21, frame)
            r.uc.reg_write(arm.UC_ARM64_REG_W19, source)
            r.call(0x5c955c, stop_at=0x5c95f4)
            self.assertEqual(r.uc.reg_read(arm.UC_ARM64_REG_W8), expected, (i, mode, count))
            self.assertEqual(bytes(r.uc.mem_read(obj, 0x200)), before, i)
        self.assertEqual(seen, {'source-one', 'thresholds', 'row-map'})
