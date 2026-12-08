import os
import random
import struct
import unittest
from touch_geometry import f32
from touch_stretch import region_for_position, stretch_contact


class StretchTests(unittest.TestCase):
    def config(self):
        return dict(coefficients=((0., 0.)*4, (0., 0.)*4),
                    panel_lengths=(100., 80.), total_lengths=(204., 80.), gap=4.,
                    stitch_axis=0, topology=0, stitched=0, region_axis=0,
                    region_length=204., gain=.5, offset=0.)

    def test_region_equality_is_first_panel(self):
        self.assertEqual(region_for_position((102., 10.), 2, 0, 204.), 0)
        self.assertEqual(region_for_position((102.01, 10.), 2, 0, 204.), 1)
        self.assertEqual(region_for_position((0., 0.), 1, 0, 204.), 1)

    def test_edges_and_interior(self):
        c = self.config()
        self.assertEqual(stretch_contact((50., 40.), 4., **c), (50., 40.))
        self.assertEqual(stretch_contact((2., 78.), 4., **c), (0., 80.))
        self.assertEqual(stretch_contact((0., 80.), 4., **c), (-4., 84.))
        c.update(topology=2, stitched=1)
        self.assertEqual(stretch_contact((106., 40.), 4., **c), (104., 40.))
        self.assertEqual(stretch_contact((104., 40.), 4., **c), (102., 40.))

    def test_singular(self):
        c = self.config()
        c['gain'] = 1.
        with self.assertRaises(ValueError):
            stretch_contact((0., 0.), 4., **c)


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class StretchOracleTests(unittest.TestCase):
    def test_random_and_boundary_cases(self):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        report, cfg, inputs = r.alloc(0x34), r.alloc(0x60), r.alloc(0x20)
        projects, project = r.alloc(24), r.alloc(0x80)
        r.write(r.symbol('_ZN17ProjectTuningMngr25mppProjectTuningMngrArrayE'), '<Q', projects)
        r.write(projects+16, '<Q', project)
        gain, offset = r.read(0xe5ee0, '<d')[0], r.read(0x292378, '<d')[0]
        rng = random.Random(2026110502)
        for i in range(6000):
            axis = i % 2
            lengths = tuple(f32(rng.uniform(50., 150.)) for _ in range(2))
            gap = f32(rng.uniform(0., 8.))
            total = list(lengths)
            total[axis] = f32(2*lengths[axis]+gap)
            coeff = tuple(tuple(f32(rng.uniform(-.1, 1.)) for _ in range(8)) for _ in range(2))
            c = dict(coefficients=coeff, panel_lengths=lengths, total_lengths=total,
                     gap=gap, stitch_axis=axis, topology=i % 3, stitched=(i//3) % 2,
                     region_axis=axis, region_length=total[axis], gain=gain, offset=offset)
            radius = f32(rng.uniform(1., 10.))
            xy = tuple(f32(rng.uniform(-3, total[a]+3)) for a in (0, 1))
            if i % 4 == 0:
                xy = tuple(rng.choice((0., lengths[a], f32(total[a]*.5),
                                       f32(radius+coeff[0][a*4]))) for a in (0, 1))
            initial = rng.randbytes(0x34)
            r.uc.mem_write(report, initial)
            r.write(report, '<2f', *xy)
            r.write(report+0x10, '<f', radius)
            before = bytes(r.uc.mem_read(report, 0x34))
            r.write(cfg+0xc, '<16f', *coeff[0], *coeff[1])
            r.write(inputs, '<2f', *total)
            r.write(inputs+8, '<2f', *lengths)
            r.write(inputs+0x10, '<f', gap)
            r.write(inputs+0x14, '<4B', axis, 0, c['topology'], c['stitched'])
            r.write(project+0x18, '<2f', *total)
            r.write(project+0x75, '<B', axis)
            untouched = bytes(r.uc.mem_read(cfg, 0x60))+bytes(r.uc.mem_read(inputs, 0x20))
            r.call(0x5d5578, report, cfg, inputs)
            expected = struct.pack('<2f', *stretch_contact(xy, radius, **c))
            self.assertEqual(bytes(r.uc.mem_read(report, 8)), expected, (i, xy, radius, c))
            self.assertEqual(bytes(r.uc.mem_read(report+8, 0x2c)), before[8:])
            self.assertEqual(untouched, bytes(r.uc.mem_read(cfg, 0x60))+bytes(r.uc.mem_read(inputs, 0x20)))
