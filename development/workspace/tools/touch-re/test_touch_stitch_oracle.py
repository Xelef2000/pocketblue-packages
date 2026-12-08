"""Private stock predicate sanity checks; not independent algorithm parity."""
import importlib.util
import os
from pathlib import Path
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class StitchOracleTests(unittest.TestCase):
    def test_validity_requires_both_heat_frames_and_matching_cycle(self):
        spec = importlib.util.spec_from_file_location('touch_core', Path(__file__).with_name('probe-core.py'))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        r, _, _ = module.initialize_core(os.environ['DUO2_STOCK_LIBRARY'])
        parser, infos = r.alloc(0x7000), r.alloc(2*0xecec)
        r.call(0x33c1d0, parser)
        for index in range(2):
            info = infos+index*0xecec
            r.write(info, '<B', 1)
            r.write(info+0xd0e4, '<B', 1)
            r.write(info+0xd80c, '<H', 100)
        self.assertEqual(r.call(0x350b00, parser, infos) & 1, 1)
        self.assertEqual(r.read(parser+0x6bbf, '<I')[0], 100)
        r.write(infos+0xecec+0xd0e4, '<B', 0)
        self.assertEqual(r.call(0x350b00, parser, infos) & 1, 0)
        r.write(infos+0xecec+0xd0e4, '<B', 1)
        r.write(infos+0xd80c, '<H', 101)
        self.assertEqual(r.call(0x350b00, parser, infos) & 1, 0)
        r.write(infos+0xecec+0xd80c, '<H', 101)
        self.assertEqual(r.call(0x350b00, parser, infos) & 1, 1)
