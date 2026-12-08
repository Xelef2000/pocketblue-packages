import struct
import unittest
from diagnostic_voltage_seed import install


class Runtime:
    def __init__(self):
        self.uc = self
        self.hooks = {}
        self.values = {0x105c: (42,), 0x106c: (0.998,)}
        self.writes = []

    def hook_add(self, kind, callback, begin, end):
        self.hooks[begin] = callback

    def reg_read(self, register):
        return 0x1000

    def read(self, address, fmt):
        return self.values[address]

    def write(self, address, fmt, *values):
        self.writes.append((address, fmt, values))


class VoltageSeedTests(unittest.TestCase):
    def snapshot(self):
        data = bytearray(0x11c)
        struct.pack_into('<I', data, 0, 42)
        data[0x1a] = data[0x25] = 1
        struct.pack_into('<f', data, 0x26, .75)
        return {'pen_history': {'recent_db_hex': data.hex()}}

    def test_matching_pen_only_once(self):
        r = Runtime()
        result, step = install(r, self.snapshot(), 0x1000)
        for _ in range(2):
            step()
        self.assertEqual(result['applications'], 1)
        self.assertEqual(len(r.writes), 2)
        self.assertAlmostEqual(r.writes[0][2][0], 375)
        self.assertEqual(r.writes[0][2][1], 300)

    def test_other_pen_not_seeded(self):
        r = Runtime()
        r.values[0x105c] = (7,)
        result, step = install(r, self.snapshot(), 0x1000)
        step()
        self.assertEqual(result['applications'], 0)
        self.assertEqual(r.writes, [])
