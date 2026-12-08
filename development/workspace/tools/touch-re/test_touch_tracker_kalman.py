import os
import random
import struct
import unittest
from touch_tracker_store import TrackerStore
from touch_tracker_kalman import TrackerKalmanProfile, update_kalman


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class TrackerKalmanOracleTests(unittest.TestCase):
    def test_complete_kalman_update(self):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, frame, cfg, process, region, thresholds_ptr, snrs_ptr = [r.alloc(n)
            for n in (0x1f0, 64, 192, 40, 0x300, 32, 512)]
        r.write(0xd2e3e0, '<Q', cfg)
        r.write(0xd2e400, '<Q', process)
        r.write(0xd2e438, '<Q', cfg)
        r.write(0xd2e440, '<Q', 1)
        r.write(0xd2e450, '<Q', 1)
        rng = random.Random(20261108149)
        seen = set()
        for case in range(4000):
            count = rng.randrange(1, 9)
            row_map = bytes(rng.randrange(count) for _ in range(256))
            profile = TrackerKalmanProfile(rng.randrange(1, 512), rng.randrange(256),
                tuple(10*(i+1) for i in range(10)), tuple(10*(i+1) for i in range(10)),
                tuple(rng.randrange(1, 100) for _ in range(10)),
                tuple(tuple(rng.choice((0.25, 0.5, 1., 5.)) for _ in range(10)) for _ in range(2)),
                rng.choice((0.25, 1., 5.)), rng.choice((0., 1., 2.)), rng.randrange(1000),
                case % 4, row_map)
            r.write(cfg+8, '<H', profile.period)
            r.write(0xd2e448, '<H', profile.half_period)
            r.write(cfg+0x10, '<10H', *profile.speed_thresholds)
            r.write(cfg+0x28, '<10H', *profile.snr_thresholds)
            r.write(cfg+0x3c, '<H', profile.single_snr)
            r.write(cfg+0x48, '<20f', *(profile.measurements[0]+profile.measurements[1]))
            r.write(cfg+0x98, '<2f', profile.single_measurement, profile.separation_floor)
            r.write(process, '<10I', *profile.process_variances)
            r.write(region, '<B', profile.region_mode)
            r.uc.mem_write(region+0x1e4, row_map)
            thresholds = tuple(float(200-i*20) for i in range(count-1))
            snrs = tuple(rng.randrange(150) for _ in range(count))
            if thresholds:
                r.write(thresholds_ptr, '<'+str(len(thresholds))+'f', *thresholds)
            r.write(snrs_ptr, '<'+str(count)+'H', *snrs)
            source = case % 3
            interval = rng.choice((0.125, 0.5, 1.))
            r.write(frame, '<B', source)
            r.write(frame+0x10, '<2Q', thresholds_ptr, snrs_ptr)
            r.write(frame+0x20, '<B', count)
            r.write(frame+0x24, '<f', interval)
            record = bytearray(rng.randbytes(0x1f0))
            struct.pack_into('<Q', record, 0x1e8, region)
            record[0xda] = rng.randrange(3)
            record[0x107] = rng.choice((1, 3))
            struct.pack_into('<f', record, 0x3c, rng.uniform(0, 210))
            struct.pack_into('<f', record, 0x44, rng.uniform(0, 100))
            struct.pack_into('<f', record, 0x48, rng.uniform(0, 200))
            struct.pack_into('<2f', record, 0x74, rng.uniform(0, 200), rng.uniform(0, 200))
            struct.pack_into('<8f', record, 0xb0, *(rng.uniform(0.1, 10) for _ in range(8)))
            store = TrackerStore()
            store.records[0] = bytes(record)
            r.uc.mem_write(obj, bytes(record))
            seen.add(update_kalman(store, 0, profile=profile, interval=interval,
                source=source, thresholds=thresholds, snrs=snrs, count=count))
            r.call(0x5c9534, obj, frame)
            self.assertEqual(bytes(r.uc.mem_read(obj, 0x1f0)), store.records[0], case)
        self.assertEqual({snr for _, snr in seen}, set(range(10)))
