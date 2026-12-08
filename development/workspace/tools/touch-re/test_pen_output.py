"""Reference output checks and optional differential tests against stock ARM64."""
import os
import struct
import unittest
from pen_output import PenOutput, pressure_to_output


class OutputTests(unittest.TestCase):
    def test_pressure_bounds(self):
        self.assertEqual([pressure_to_output(v) for v in (0, 1, 4095, 4096, 65535)],
                         [0, 15, 65519, 65535, 65535])
        for value in (-1, 65536, 1.2):
            with self.assertRaises(ValueError):
                pressure_to_output(value)

    def test_record_sizes_are_checked(self):
        with self.assertRaises(ValueError):
            PenOutput.from_intermediate(bytes(31))
        report = PenOutput.from_intermediate(bytes(32))
        with self.assertRaises(ValueError):
            report.callback_record(unknown_prefix=b'', device_identity=bytes(8))


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock library not supplied')
class StockOutputTests(unittest.TestCase):
    def setUp(self):
        from stock_runtime import StockRuntime
        self.r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])

    def test_all_uint16_pressure_values(self):
        r = self.r
        manager, source, output = r.alloc(0x400), r.alloc(32), r.alloc(32)
        r.write(source + 0xe, '<HH', 0xffff, 0xffff)
        for pressure in range(65536):
            r.write(source + 0xc, '<H', pressure)
            r.call(0x363878, manager, source, output, 0, 0)
            self.assertEqual(r.read(output + 12, '<H')[0], pressure_to_output(pressure), pressure)

    def test_all_flags_through_reporter_and_callback(self):
        r = self.r
        reporter, source, heat = r.alloc(0x600), r.alloc(32), r.alloc(40)
        service, vtable, adaptor, device = (r.alloc(n) for n in (8, 64, 32, 16))
        r.write(service, '<Q', vtable)
        r.write(adaptor + 8, '<Q', service)
        r.write(r.symbol('g_IsShouldSendVvToolReports'), '<B', 0)
        identity = bytes.fromhex('0200000001000000')
        r.uc.mem_write(device, identity)
        callbacks = []

        def receive(this, pointer, count, *unused):
            self.assertEqual((this, count), (service, 1))
            callbacks.append(bytes(r.uc.mem_read(pointer, 31)))
            return 0

        r.callbacks['research_receive_pen'] = receive
        r.write(vtable + 0x20, '<Q', r._external_address('research_receive_pen'))
        for flags in range(256):
            raw = bytearray(32)
            raw[1] = flags
            struct.pack_into('<iiHhhH', raw, 4, -12345, 67890, 65535, -9000, 9000, 0x9876)
            struct.pack_into('<IH', raw, 24, 0x1234abcd, 0xfedc)
            reference = PenOutput.from_intermediate(raw)
            r.uc.mem_write(source, bytes(raw))
            r.call(0x393010, reporter, heat, source)
            self.assertEqual(r.read(heat, '<Q')[0], reference.counter)
            r.call(0x2d6e9c, adaptor, heat, 1, device)
            actual = callbacks.pop()
            expected = reference.callback_record(unknown_prefix=actual[:2], device_identity=identity)
            self.assertEqual(actual, expected, flags)


if __name__ == '__main__':
    unittest.main()
