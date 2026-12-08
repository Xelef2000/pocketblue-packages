import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class HastaBitsOracleTests(unittest.TestCase):
    def test_all_hamming_words(self):
        from stock_runtime import StockRuntime
        from pen_hasta_bits import hamming

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj, output = r.alloc(0xD0), r.alloc(1)
        permutation = bytes(r.uc.mem_read(0x2A39C4, 16))
        rng = random.Random(2026110925)
        for word in range(65536):
            data = bytearray(rng.randbytes(0xD0))
            data[0x4C:0x5C] = bytes((word >> bit) & 1 for bit in range(16))
            r.uc.mem_write(obj, bytes(data))
            expected = hamming(data, permutation)
            result = r.call(0x689878, obj, output)
            self.assertEqual(
                (bool(result & 1), r.read(output, "<B")[0]), expected, word
            )
            self.assertEqual(bytes(r.uc.mem_read(obj, 0xD0)), data, word)

    def test_parse_crc_and_conversion(self):
        from stock_runtime import StockRuntime
        from pen_hasta_bits import parse_bits, crc4, convert_bits

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj, cfg, bits = r.alloc(0xD0), r.alloc(8), r.alloc(256)
        rng = random.Random(2026110926)
        for case in range(12000):
            data = bytearray(rng.randbytes(0xD0))
            data[0x4C:0x5C] = bytes(rng.randrange(2) for _ in range(16))
            r.uc.mem_write(obj, bytes(data))
            r.write(obj + 0xC0, "<Q", cfg)
            values = [
                rng.choice([-0x80000000, rng.randrange(-300, 301)]) for _ in range(16)
            ]
            r.write(obj + 0x5C, "<16i", *values)
            thresholds = [rng.randrange(65536) for _ in range(2)]
            r.write(cfg, "<2H", *thresholds)
            data = bytearray(r.uc.mem_read(obj, 0xD0))
            expected = parse_bits(data, thresholds)
            result = r.call(0x689478, obj)
            self.assertEqual(result & 255, expected, case)
            self.assertEqual(bytes(r.uc.mem_read(obj, 0xD0)), data, case)
            source = bytes(rng.randrange(2) for _ in range(256))
            r.uc.mem_write(bits, source)
            result = r.call(0x68CBF8, obj, bits)
            self.assertEqual(bool(result & 1), crc4(source[:36]), ("crc", case))
            start = rng.randrange(249)
            end = start + rng.randrange(8)
            result = r.call(0x68D304, obj, bits, start, end)
            self.assertEqual(
                result & 255, convert_bits(source, start, end), ("convert", case)
            )
