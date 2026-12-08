import os
import random
import unittest
from touch_cell_grouping import group_cell


class CellGroupingTests(unittest.TestCase):
    def test_join_link_deduplication_and_failure(self):
        events = []
        def run(link_result):
            return group_cell(5, 5, (2, 2, 12, 12),
                [-1, -1, 0, 1], [0, -1, -1, -1], [1, 1, 0, -1], [0, 1, 1, 1],
                True, lambda x, y: 1., .5,
                lambda x, y: 1 if (x, y) == (4, 5) else 2,
                lambda label: events.append(('join', label)),
                lambda a, b: events.append(('link', a, b)) or link_result,
                lambda: self.fail('Unexpected creation'))
        self.assertEqual(run(0), 0)
        self.assertEqual(events, [('join', 1), ('link', 1, 2)])
        events.clear()
        self.assertEqual(run(0xffffffff), 0xffffffff)
        self.assertEqual(events, [('join', 1), ('link', 1, 2)])

    def test_strong_future_can_seed_weak_cell(self):
        events = []
        result = group_cell(2, 2, (2, 2, 12, 12),
            [-1, -1, 0, 1], [0, -1, -1, -1], [1, 1, 0, -1], [0, 1, 1, 1],
            True, lambda x, y: 1. if (x, y) == (3, 2) else 0., .5,
            lambda x, y: 0, lambda label: self.fail('Unexpected join'),
            lambda a, b: self.fail('Unexpected link'), lambda: events.append('create') or 0)
        self.assertEqual(result, 0)
        self.assertEqual(events, ['create'])


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class CellGroupingOracleTests(unittest.TestCase):
    def test_full_memory_and_error_paths(self):
        from stock_runtime import StockRuntime
        from reference_touch_cell_grouping_hook import calculate
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, inp, heat, labels, pairs, blobs, cfg = (r.alloc(n) for n in
            (0x19640, 0x50, 288*16, 256, 32, 4*0xb0, 0x100))
        r.write(obj+0x16608, '<Q', cfg)
        rng = random.Random(2026110703)
        stats = dict(joined=0, linked=0, created=0)
        errors = 0
        for i in range(6000):
            r.uc.mem_write(inp, rng.randbytes(0x50))
            r.write(inp, '<3Q', heat, labels, pairs)
            r.write(inp+0x20, '<Q', blobs)
            r.write(inp+0x28, '<f', rng.uniform(-.5, 1.))
            r.write(inp+0x2c, '<2i', 0, 0)
            r.write(inp+0x34, '<4H', 2, 2, 12, 12)
            r.write(inp+0x3c, '<h', rng.randrange(-1, 5))
            capacity = rng.randrange(1, 17)
            r.write(inp+0x3e, '<2H', capacity, rng.randrange(capacity))
            r.write(inp+0x46, '<H', 16)
            r.write(inp+0x48, '<B', rng.randrange(4))
            r.write(inp+0x4b, '<2B', 4, rng.randrange(2))
            r.uc.mem_write(heat, rng.randbytes(288*16))
            r.uc.mem_write(labels, bytes(rng.randrange(5) for _ in range(256)))
            r.uc.mem_write(pairs, rng.randbytes(32))
            r.uc.mem_write(blobs, rng.randbytes(4*0xb0))
            for j in range(4):
                r.write(blobs+j*0xb0, '<8f', *(rng.uniform(-10, 10) for _ in range(8)))
            r.write(obj+0xc590, '<256f', *(rng.choice((-.5, 0., .5, 1.)) for _ in range(256)))
            r.write(cfg+8, '<f', rng.choice((-.5, 0., .5, 1.)))
            r.write(obj+0xf3cb, '<16b', -1, -1, 0, 1, 0, -1, -1, -1,
                    1, 1, 0, -1, 0, 1, 1, 1)
            if i % 2:
                r.write(obj+0xf3cb, '<16b', *(rng.randrange(-1, 2) for _ in range(16)))
            x, y, sample = rng.randrange(2, 13), rng.randrange(2, 13), rng.randrange(256)
            areas = ((inp, 0x50), (labels, 256), (pairs, 32), (blobs, 4*0xb0), (obj+0xf3cb, 16))
            before = [bytes(r.uc.mem_read(p, n)) for p, n in areas]
            expected_return = calculate(r, obj, inp, x, y, sample, stats)
            errors += int(expected_return != 0)
            expected = [bytes(r.uc.mem_read(p, n)) for p, n in areas]
            for (p, _), data in zip(areas, before):
                r.uc.mem_write(p, data)
            returned = r.call(0x5e3fa4, obj, inp, x, y, sample)
            self.assertEqual(returned, expected_return, ('return', i, x, y))
            for k, ((p, n), data) in enumerate(zip(areas, expected)):
                self.assertEqual(bytes(r.uc.mem_read(p, n)), data, ('area', i, k, x, y))
        self.assertTrue(all(value > 0 for value in stats.values()), stats)
        self.assertGreater(errors, 0)
