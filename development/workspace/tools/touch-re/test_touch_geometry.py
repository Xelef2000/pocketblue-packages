import os
import random
import struct
import unittest
from touch_geometry import antenna_to_mm, f32


class GeometryTests(unittest.TestCase):
    def config(self):
        return dict(pitches=(4., 5.), lengths=(80., 150.), counts=(21, 30),
                    edge_counts=(0, 0), edge_pitches=(2., 3.), flips=(0, 0))

    def test_regular_flip_and_seam(self):
        c = self.config()
        self.assertEqual(antenna_to_mm(3, 0, **c), 12)
        c['flips'] = (1, 0)
        self.assertEqual(antenna_to_mm(3, 0, **c), 68)
        c['flips'] = (0, 0)
        c.update(topology=2, seam_axis=0, seam_threshold=20., seam_index=21, seam_origin=83.)
        self.assertEqual(antenna_to_mm(20, 0, **c), 80)
        self.assertEqual(antenna_to_mm(21, 0, **c), 83)

    def test_edge_shift_applies_to_other_axis(self):
        c = self.config()
        c['edge_counts'] = (2, 0)
        self.assertEqual(antenna_to_mm(0, 1, **c), 2.5)
        self.assertEqual(antenna_to_mm(0, 0, **c), 1.)
        self.assertEqual(antenna_to_mm(-1, 0, **c), -1.)

    def test_invalid(self):
        with self.assertRaises(ValueError):
            antenna_to_mm(float('nan'), 0, **self.config())
        with self.assertRaises(ValueError):
            antenna_to_mm(0, 2, **self.config())


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class GeometryOracleTests(unittest.TestCase):
    def test_random_and_boundaries(self):
        from stock_runtime import StockRuntime
        from unicorn import arm64_const as arm
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, cfg = r.alloc(0x90), r.alloc(0x90)
        r.write(obj+0x40, '<Q', cfg)
        rng = random.Random(2026110501)
        for i in range(6000):
            axis = i % 2
            c = dict(pitches=tuple(f32(rng.uniform(.1, 10)) for _ in range(2)),
                     lengths=tuple(f32(rng.uniform(20, 300)) for _ in range(2)),
                     counts=tuple(rng.randint(4, 100) for _ in range(2)),
                     edge_counts=tuple(rng.randint(0, 3) if i % 3 else 0 for _ in range(2)),
                     edge_pitches=tuple(rng.uniform(.1, 10) for _ in range(2)),
                     flips=(i % 3, (i//3) % 3), topology=i % 3, seam_axis=(i//3) % 2,
                     seam_threshold=f32(rng.uniform(10, 40)), seam_index=rng.randint(10, 40),
                     seam_origin=f32(rng.uniform(40, 150)))
            x = f32(rng.uniform(-5, 110))
            if i % 4 == 0:
                x = rng.choice((0., -.5, c['seam_threshold'], float(c['seam_index']),
                                c['edge_counts'][axis]-.5, c['counts'][axis]-.5))
            for offset, fmt, values in ((0x40, '<2f', c['pitches']), (0x28, '<2f', c['lengths']),
                    (0x54, '<2H', c['counts']), (0x70, '<2H', c['edge_counts']),
                    (0x60, '<2d', c['edge_pitches']), (0x48, '<2B', c['flips'])):
                r.write(cfg+offset, fmt, *values)
            for offset, fmt, value in ((0x48, '<I', c['topology']), (0x58, '<I', c['seam_axis']),
                    (0x64, '<f', c['seam_threshold']), (0x68, '<H', c['seam_index']),
                    (0x6c, '<f', c['seam_origin'])):
                r.write(obj+offset, fmt, value)
            before = bytes(r.uc.mem_read(obj, 0x90))+bytes(r.uc.mem_read(cfg, 0x90))
            r.uc.reg_write(arm.UC_ARM64_REG_S0, struct.unpack('<I', struct.pack('<f', x))[0])
            r.call(0x5ba000, obj, axis)
            actual = r.uc.reg_read(arm.UC_ARM64_REG_S0)
            expected = struct.unpack('<I', struct.pack('<f', antenna_to_mm(x, axis, **c)))[0]
            self.assertEqual(actual, expected, (i, x, c))
            self.assertEqual(before, bytes(r.uc.mem_read(obj, 0x90))+bytes(r.uc.mem_read(cfg, 0x90)))
