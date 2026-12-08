"""Optional counter-fixture regressions; supply DUO2_STOCK_LIBRARY privately."""
import importlib.util
import os
from pathlib import Path
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock library not supplied')
class StatsFixtureTests(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location('pen_init', Path(__file__).with_name('probe-pen-init.py'))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.r, self.manager, _ = module.initialize(os.environ['DUO2_STOCK_LIBRARY'], stats_counters=True)
        self.stats = self.r.symbol('_ZZN12StatsManager8InstanceEvE8instance')
        self.pen_stats = self.r.call(0x3a0598, self.stats, 6)

    def test_initialization_order(self):
        self.assertEqual(len(self.r.research_stats_fixture), 24)
        self.assertEqual(self.r.read(self.manager + 0x3490, '<Q')[0], self.pen_stats)
        self.assertNotEqual(self.pen_stats, 0)

    def test_original_counter_update(self):
        outer = self.r.read(self.pen_stats + 0x10, '<Q')[0]
        counters = self.r.read(outer, '<Q')[0]
        self.r.call(0x3a28a4, self.pen_stats, 33, 12345, 1)
        self.assertEqual(self.r.read(counters + 33 * 8, '<I')[0], 12345)
        self.assertEqual(self.r.read(self.pen_stats + 8, '<B')[0], 1)
        self.assertEqual(self.r.read(counters + 34 * 8, '<I')[0], 0)


if __name__ == '__main__':
    unittest.main()
