import itertools
import os
import random
import unittest

from pen_legacy_buttons import LegacyHysteresis, analyze_button, combine_port


class LegacyButtonTests(unittest.TestCase):
    def test_sign_and_preservation(self):
        self.assertEqual(analyze_button(0, 0, 16, 0, 16, 0), (1, 0))
        self.assertEqual(analyze_button(0, 0, 16, 0, -16, 0), (0, 1))
        self.assertEqual(analyze_button(1, 1, 0, 0, 0, 0), (1, 1))

    def test_hold_then_switch(self):
        s = LegacyHysteresis()
        for _ in range(3):
            s.update(0, 3, 0, 0)
        self.assertEqual(s.update(1, 3, 1, 0), (0, 0))
        self.assertEqual(s.update(1, 3, 1, 0), (0, 0))
        self.assertEqual(s.update(1, 3, 1, 0), (1, 0))


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock library not supplied')
class StockLegacyButtonTests(unittest.TestCase):
    def setUp(self):
        from stock_runtime import StockRuntime
        self.r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        self.obj, self.cfg, self.port, self.a, self.b = (self.r.alloc(n) for n in (64, 0x300, 4, 1, 1))
        self.r.write(self.obj + 0x20, '<Q', self.cfg)

    def test_signal_decision(self):
        rng, r = random.Random(91), self.r
        values = (-32768, -32767, -17, -16, -1, 0, 1, 15, 16, 32767)
        cases = list(itertools.product(values, repeat=4))
        cases.extend(tuple(rng.randrange(-32768, 32768) for _ in range(4)) for _ in range(2000))
        for i, components in enumerate(cases):
            a, b = i % 2, (i // 2) % 2
            r.write(self.a, '<B', a)
            r.write(self.b, '<B', b)
            r.call(0x691d40, self.obj, self.a, self.b, *(v & 0xffffffff for v in components))
            self.assertEqual((r.read(self.a, '<B')[0], r.read(self.b, '<B')[0]),
                             analyze_button(a, b, *components))

    def test_port_combination(self):
        r = self.r
        for port, prev, a, b, m1, m2 in itertools.product(range(3), range(3), range(2), range(2), (0, 4, 8, 128), (0, 4, 8, 128)):
            r.write(self.port, '<I', port)
            r.write(self.obj + 0x30, '<I', prev)
            r.write(self.cfg + 0x24c, '<BB', m1, m2)
            r.write(self.a, '<B', a)
            r.write(self.b, '<B', b)
            r.call(0x691d78, self.obj, self.port, self.a, self.b)
            self.assertEqual((r.read(self.port, '<I')[0], r.read(self.a, '<B')[0], r.read(self.b, '<B')[0]),
                             combine_port(port, prev, a, b, m1, m2))

    def test_hysteresis_states(self):
        r, rng = self.r, random.Random(92)
        for _ in range(6000):
            s = LegacyHysteresis()
            s.count_zero, s.count_one = rng.randrange(256), rng.randrange(256)
            s.previous, s.valid = rng.randrange(3), bool(rng.randrange(2))
            port, mode = rng.randrange(3), rng.choice((0, 1, 2, 3, 3, 3, 255))
            a, b = rng.randrange(2), rng.randrange(2)
            m1, m2 = rng.choice((0, 4, 8, 128)), rng.choice((0, 4, 8, 128))
            r.write(self.obj + 0x2a, '<BBB', s.count_zero, s.count_one, s.valid)
            r.write(self.obj + 0x30, '<I', s.previous)
            r.write(self.cfg + 0x24c, '<BB', m1, m2)
            r.write(self.port, '<I', port)
            r.write(self.a, '<B', a)
            r.write(self.b, '<B', b)
            r.call(0x691ea8, self.obj, self.port, mode, self.a, self.b)
            expected = s.update(port, mode, a, b, m1, m2)
            self.assertEqual((r.read(self.a, '<B')[0], r.read(self.b, '<B')[0]), expected)
            self.assertEqual(r.read(self.obj + 0x2a, '<BBB'), (s.count_zero, s.count_one, s.valid))
            self.assertEqual(r.read(self.obj + 0x30, '<I')[0], s.previous)
