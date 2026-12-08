import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class TriangleStateOracleTests(unittest.TestCase):
    def test_complete_selection_and_update(self):
        from stock_runtime import StockRuntime
        from reference_triangle_hook import apply
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, report, stats, cfg = (r.alloc(n) for n in (0x180, 0xc0, 0x40, 0x100))
        rng = random.Random(2026110901)
        for i in range(6000):
            r.uc.mem_write(obj, rng.randbytes(0x180))
            r.uc.mem_write(report, rng.randbytes(0xc0))
            r.uc.mem_write(stats, rng.randbytes(0x40))
            r.write(obj, '<Q', cfg)
            r.write(cfg+0x8b, '<B', i % 5 != 0)
            r.write(cfg+0x30, '<f', rng.choice((0., .1, .5, 1., 3.)))
            methods = tuple(rng.randrange(11) for _ in range(2))
            new_methods = methods if i % 4 == 0 else tuple(rng.randrange(11) for _ in range(2))
            r.write(obj+0xe8, '<2I', *methods)
            r.write(report+0x8c, '<2I', *new_methods)
            r.write(obj+0xf0, '<B', i % 2)
            r.write(obj+0xf4, '<2i', *(rng.randint(-150, 150) for _ in range(2)))
            r.write(report+0xa0, '<I', rng.choice((0, 2, 7, 7, 8, 8)))
            for base in (obj+0x48, report+0x34):
                for j in range(10):
                    r.write(base+j*8, '<2i', *(rng.randint(-100, 100) for _ in range(2)))
            r.write(obj+0xc8, '<4i', *(rng.randint(-30, 30) for _ in range(4)))
            initial = [bytes(r.uc.mem_read(p, n)) for p, n in ((obj, 0x180), (report, 0xc0), (stats, 0x40))]
            selection = i % 2 == 0
            expected_return = apply(r, obj, report, stats, selection_only=selection)
            expected = [bytes(r.uc.mem_read(p, n)) for p, n in ((obj, 0x180), (report, 0xc0), (stats, 0x40))]
            for p, data in zip((obj, report, stats), initial):
                r.uc.mem_write(p, data)
            result = r.call(0x5ece90 if selection else 0x5ec640, obj, report, stats)
            if selection:
                self.assertEqual(result, int(expected_return), i)
            for p, data in zip((obj, report, stats), expected):
                actual = bytes(r.uc.mem_read(p, len(data)))
                self.assertEqual(actual, data, (i, hex(p), [(hex(j), a, b) for j, (a, b) in enumerate(zip(actual, data)) if a != b][:10]))
