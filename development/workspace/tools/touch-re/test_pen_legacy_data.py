import os
import random
import struct
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class LegacyDataOracleTests(unittest.TestCase):
    def test_all_words_and_fragment_conflicts(self):
        from stock_runtime import StockRuntime
        from pen_legacy_data import parse_data

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj = r.alloc(0x40)
        rng = random.Random(2026110914)
        for word in range(65536):
            data = bytearray(rng.randbytes(0x40))
            struct.pack_into("<H", data, 8, word)
            r.uc.mem_write(obj, bytes(data))
            expected = parse_data(data)
            r.call(0x692484, obj, obj)
            self.assertEqual(bytes(r.uc.mem_read(obj, len(data))), expected, word)

    def test_pulse_framing(self):
        from stock_runtime import StockRuntime
        from pen_legacy_data import add_bit

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj = r.alloc(8)
        rng = random.Random(2026110915)
        for case in range(4000):
            word, count, pulse = (
                rng.randrange(65536),
                rng.randrange(65536),
                rng.randrange(8),
            )
            r.write(obj, "<2H", word, count)
            ok, expected_word, expected_count = add_bit(word, count, pulse)
            result = r.call(0x6920D4, 0, obj, obj + 2, pulse)
            self.assertEqual(bool(result & 1), ok, case)
            self.assertEqual(r.read(obj, "<2H"), (expected_word, expected_count), case)
