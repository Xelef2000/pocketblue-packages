"""Verify scoped stock project initialization and predictor registry wiring."""
import importlib.util
import os
import math
import struct
from pathlib import Path
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock library not supplied')
class ProjectModelTests(unittest.TestCase):
    def test_zeta_registry_has_original_predictors(self):
        spec = importlib.util.spec_from_file_location('pen_init', Path(__file__).with_name('probe-pen-init.py'))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        r, manager, _ = module.initialize(os.environ['DUO2_STOCK_LIBRARY'],
                                          stats_counters=True, project_models=True)
        database = r.symbol('_ZZN21ConfigurationDataBase8InstanceEvE8instance')
        self.assertEqual(r.read(database, '<Q')[0], r.symbol('PS_CFG_DATA_Zeta'))
        self.assertEqual(r.read(database + 56, '<I')[0], 3101)
        symbols = {address: name for name, address in r.symbols.items()}

        def nodes(root):
            seen = set()
            def walk(node):
                if not node:
                    return
                self.assertNotIn(node, seen)
                seen.add(node)
                self.assertLessEqual(len(seen), 32)
                yield from walk(r.read(node, '<Q')[0])
                yield node
                yield from walk(r.read(node + 8, '<Q')[0])
            return list(walk(root))

        models = nodes(r.read(database + 16, '<Q')[0])
        self.assertEqual([r.read(n + 32, '<I')[0] for n in models], list(range(5)))
        self.assertEqual(r.read(database + 24, '<Q')[0], len(models))
        for model in models:
            kind = r.read(model + 32, '<I')[0]
            vendors = nodes(r.read(model + 48, '<Q')[0])
            self.assertEqual(r.read(model + 56, '<Q')[0], len(vendors))
            self.assertEqual([r.read(n + 32, '<B')[0] for n in vendors],
                             [9, 16, 19] if kind < 2 else [16, 19])
            for vendor in vendors:
                for pointer in r.read(vendor + 40, '<QQ'):
                    name = symbols[pointer]
                    self.assertIn('Zeta', name)
                    self.assertIn('predictEP5Entry', name)
        self.assertEqual(r.read(manager + 0x3318, '<Q')[0], r.symbol('PS_CFG_DATA_Zeta') + 0x11c)

    def test_speed_history_initializer(self):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        r.call(0x6621c8)
        start, end, capacity = r.read(r.symbol('_ZN25PenSpeedEstimationManager20mSpeedHistoryWeightsE'), '<QQQ')
        count = r.read(r.symbol('_ZN25PenSpeedEstimationManager18mSpeedHistoryCountE'), '<Q')[0]
        self.assertEqual(count, 3)
        self.assertEqual(end - start, count * 4)
        self.assertGreaterEqual(capacity, end)
        weights = r.read(start, '<3f')
        self.assertTrue(all(math.isfinite(x) and x > 0 for x in weights))
        maximum = r.read(r.symbol('_ZN25PenSpeedEstimationManager45mMaxSpeedBeforeQuantizationHimetricToMillisecE'), '<f')[0]
        inverse = r.read(r.symbol('_ZN25PenSpeedEstimationManager33mInvertMaxSpeedBeforeQuantizationE'), '<f')[0]
        self.assertEqual(inverse, struct.unpack('<f', struct.pack('<f', 1 / maximum))[0])


if __name__ == '__main__':
    unittest.main()
