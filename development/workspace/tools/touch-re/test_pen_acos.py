import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_ANDROID_LIBM"), "private libm oracle not supplied"
)
class AcosOracleTests(unittest.TestCase):
    def test_binary32_results(self):
        from pen_acos import acos_bits, bits
        from stock_acosf import StockAcosf

        oracle = StockAcosf(os.environ["DUO2_ANDROID_LIBM"])
        rng = random.Random(2026110931)
        words = [0, 0x80000000, 0x7F800000, 0xFF800000, 0x7FC12345, 0xFF812345]
        for edge in (0x32800000, 0x3F000000, 0x3F800000):
            for delta in range(-256, 257):
                words.extend([edge + delta, (edge + delta) | 0x80000000])
        words.extend(rng.getrandbits(32) for _ in range(20000))
        words.extend(bits(rng.uniform(-1, 1)) for _ in range(20000))
        for case, word in enumerate(words):
            expected, _ = oracle.evaluate(word)
            self.assertEqual(acos_bits(word), expected, (case, hex(word)))
