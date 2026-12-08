import os
import random
import unittest
from pen_legacy_pulse import PulseSelector, maximum_pulse


class PulseTests(unittest.TestCase):
    def test_observed_handoff_inputs(self):
        for magnitudes in ((42452, 4381, 2920, 6410), (8104, 698, 2281, 4325)):
            self.assertEqual(PulseSelector().update(*magnitudes, 100), (True, 1, 1))

    def test_saturation_and_tie(self):
        self.assertEqual(maximum_pulse(0, 0, 0), (2, 0))
        self.assertEqual(maximum_pulse(0xffffffff, 0, 0), (2, 0xffffffff))


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock library not supplied')
class StockPulseTests(unittest.TestCase):
    def test_seeded_states_and_boundary_magnitudes(self):
        from stock_runtime import StockRuntime
        r, rng = StockRuntime(os.environ['DUO2_STOCK_LIBRARY']), random.Random(93)
        obj, cfg, pulse, port = (r.alloc(n) for n in (64, 0x300, 4, 4))
        r.write(obj + 0x20, '<Q', cfg)
        boundaries = (0, 1, 2, 99, 100, 101, 0x7fffffff, 0xfffffffe, 0xffffffff)
        for index in range(8000):
            s = PulseSelector()
            s.count, s.enabled = rng.randrange(256), bool(rng.randrange(2))
            values = [rng.choice(boundaries) if index % 2 else rng.randrange(0x100000000) for _ in range(5)]
            initial = rng.randrange(5)
            r.write(obj + 0x28, '<BB', s.count, s.enabled)
            r.write(cfg + 0xe0, '<I', values[4])
            r.write(pulse, '<I', initial)
            r.write(port, '<I', 99)
            actual = r.call(0x691aac, obj, pulse, port, *values[:4])
            self.assertEqual((actual, r.read(pulse, '<I')[0], r.read(port, '<I')[0]),
                             s.update(*values, pulse=initial), (values, initial))
            self.assertEqual(r.read(obj + 0x28, '<BB'), (s.count, s.enabled))
