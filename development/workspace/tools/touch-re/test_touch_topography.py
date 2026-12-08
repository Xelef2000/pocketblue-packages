import os
import random
import unittest
from touch_topography import run_levels


class TopographyTests(unittest.TestCase):
    def test_failure_semantics_and_partial_outputs(self):
        recorded = []
        for scan_status, merge_status, expected in ((1, 0, 0), (0, 7, 7), (0, 0, 0)):
            recorded.clear()
            result = run_levels([.1, .2, .3], lambda t: None,
                                lambda: scan_status, lambda: merge_status, recorded.append)
            self.assertEqual(result, expected)
            self.assertEqual(recorded, [0, 1, 2] if not (scan_status or merge_status) else [])
        scans = iter((0, 1))
        recorded.clear()
        self.assertEqual(run_levels([1, 2, 3], lambda t: None,
                                    lambda: next(scans), lambda: 0, recorded.append), 0)
        self.assertEqual(recorded, [0])


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class TopographyOracleTests(unittest.TestCase):
    def test_full_object_and_blob_memory(self):
        from stock_runtime import StockRuntime
        from reference_touch_topography_hook import calculate
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, heat, blob, cfg = (r.alloc(n) for n in (0x19640, 288*16, 0xb0, 0x100))
        rng = random.Random(2026110705)
        stats = dict(scans=0, scan_failures=0, merged=0, merge_failures=0, completed_levels=0)
        for i in range(1200):
            r.uc.mem_write(obj, rng.randbytes(0x19640))
            r.uc.mem_write(heat, rng.randbytes(288*16))
            r.uc.mem_write(blob, rng.randbytes(0xb0))
            r.write(obj+0x16608, '<Q', cfg)
            r.write(obj+0x16634, '<3f', *(rng.uniform(-.2, .6) for _ in range(3)))
            r.write(cfg+8, '<2f', rng.uniform(-.5, .5), rng.uniform(-.5, .5))
            r.write(obj+0xc590, '<256f', *(rng.uniform(-.5, 1.) for _ in range(256)))
            r.uc.mem_write(obj+0xf0fa, bytes(rng.randrange(3) for _ in range(256)))
            r.write(blob+0x30, '<4H', 2, 2, rng.randrange(2, 13), rng.randrange(2, 13))
            r.write(blob+0x41, '<B', rng.randrange(3))
            r.write(obj+0xf3cb, '<16b', -1, -1, 0, 1, 0, -1, -1, -1,
                    1, 1, 0, -1, 0, 1, 1, 1)
            if i == 0:
                # More isolated selected cells than the 16-blob capacity:
                # confirms the native swallowed scan-error behavior in memory.
                r.uc.mem_write(obj, bytes((x+y) % 2 for y in range(16) for x in range(288)))
                r.uc.mem_write(obj+0xf0fa, bytes(range(256)))
                r.uc.mem_write(heat, bytes(288*16))
                r.write(obj+0xc590, '<256f', *([1.]*256))
                r.write(obj+0x16634, '<3f', .2, .2, .2)
                r.write(cfg+8, '<2f', .5, .5)
                r.write(blob+0x30, '<4H', 2, 2, 12, 12)
                r.write(blob+0x41, '<B', 1)
            areas = ((obj, 0x19640), (blob, 0xb0))
            before = [bytes(r.uc.mem_read(p, n)) for p, n in areas]
            expected_return = calculate(r, obj, heat, blob, stats)
            expected = [bytes(r.uc.mem_read(p, n)) for p, n in areas]
            for (p, _), data in zip(areas, before):
                r.uc.mem_write(p, data)
            returned = r.call(0x5e3d28, obj, heat, blob)
            self.assertEqual(returned, expected_return, ('return', i))
            for k, ((p, n), data) in enumerate(zip(areas, expected)):
                actual = bytes(r.uc.mem_read(p, n))
                if actual != data:
                    first = next(j for j, (a, b) in enumerate(zip(actual, data)) if a != b)
                    self.fail(('memory', i, k, hex(first), actual[first:first+8], data[first:first+8]))
        self.assertGreater(stats['scan_failures'], 0)
        self.assertGreater(stats['completed_levels'], 0)
