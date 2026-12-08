import os, random, unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class FeatureTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_analog_zero_features_hook import run_zero_features

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        rng = random.Random(2026110972)
        source, out, extra = [r.alloc(0x300) for _ in range(3)]
        spans = [(x, 0x300) for x in (source, out, extra)]
        for case in range(12000):
            for x, n in spans:
                r.uc.mem_write(x, rng.randbytes(n))
            r.write(source, "<36f", *[rng.uniform(0, 1e6) for _ in range(36)])
            address = (0x694DAC, 0x6950B0, 0x6944A4)[case % 3]
            if address == 0x6950B0:
                r.write(out, "<2i", rng.randrange(-16, 17), rng.randrange(-16, 17))
            before = [bytes(r.uc.mem_read(x, n)) for x, n in spans]
            run_zero_features(r, address, source, out, extra)
            expected = [bytes(r.uc.mem_read(x, n)) for x, n in spans]
            for (x, n), data in zip(spans, before):
                r.uc.mem_write(x, data)
            r.call(address, source, out, extra)
            for index, ((x, n), data) in enumerate(zip(spans, expected)):
                actual = bytes(r.uc.mem_read(x, n))
                self.assertEqual(
                    actual,
                    data,
                    (
                        case,
                        index,
                        hex(address),
                        [
                            (hex(i), a, b)
                            for i, (a, b) in enumerate(zip(actual, data))
                            if a != b
                        ][:16],
                    ),
                )
