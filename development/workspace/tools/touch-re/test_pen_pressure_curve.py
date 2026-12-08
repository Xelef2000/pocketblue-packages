import os
import random
import struct
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class PressureCurveOracleTests(unittest.TestCase):
    def test_all_input_words_and_profiles(self):
        from stock_runtime import StockRuntime
        from pen_pressure_curve import adjust_pressure
        from reference_pen_pressure_curve_hook import coefficients

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj, output = r.alloc(0x40), r.alloc(2)
        constants = coefficients(r)
        rng = random.Random(2026110922)
        for pressure in range(65536):
            mode = pressure % 3
            profile = struct.pack(
                "<I4h", mode, *(rng.randrange(-50, 51) for _ in range(4))
            )
            r.uc.mem_write(obj + 0x1C, profile)
            r.write(output, "<H", pressure)
            expected = adjust_pressure(pressure, profile, constants)
            r.call(0x686150, obj, output)
            self.assertEqual(
                r.read(output, "<H")[0], expected, (pressure, profile.hex())
            )
