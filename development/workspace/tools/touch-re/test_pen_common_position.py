import os
import random
import unittest


class CommonPositionOracleTests(unittest.TestCase):
    @unittest.skipUnless(
        os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
    )
    def test_stock_and_replacement(self):
        from stock_runtime import StockRuntime
        from reference_pen_common_position_hook import (
            install_reference_pen_common_position,
        )

        stock = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        reference = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        install_reference_pen_common_position(reference)
        blocks = []
        for r in (stock, reference):
            blocks.append([r.alloc(n) for n in (0x1700, 0x200, 0x1348, 0x600, 0x200)])
            blocks[-1][3] = blocks[-1][2] + 0x558
            r.write(r.read(0xC2E3A8, "<Q")[0], "<Q", blocks[-1][-1])
            r.write(r.read(0xC2DF98, "<Q")[0], "<I", 0)
        rng = random.Random(2026110938)
        for case in range(1000):
            hover = case % 3
            counts = (rng.randrange(20, 100), rng.randrange(20, 100))
            windows = []
            for transmitter in range(2):
                pair = []
                for axis in range(2):
                    center = rng.choice(
                        (0, counts[axis] - 1, rng.randrange(counts[axis]))
                    )
                    real = [rng.randrange(-32768, 32768) for _ in range(9)]
                    imag = [rng.randrange(-32768, 32768) for _ in range(9)]
                    if case % 13 == 0:
                        real = imag = [0] * 9
                    pair.append((real, imag, center))
                windows.append(pair)
            coefficients = tuple((rng.random() * 2, rng.random() * 2) for _ in range(2))
            for r, (obj, out, inp, dfts, config) in zip((stock, reference), blocks):
                r.uc.mem_write(obj, bytes([0x5A]) * 0x1700)
                r.uc.mem_write(out, bytes([0xA5]) * 0x200)
                r.write(obj + 0x1694, "<2H", *counts)
                for axis in range(2):
                    r.write(
                        config + 0x140 + hover * 16 + axis * 8,
                        "<2f",
                        *coefficients[axis],
                    )
                    r.write(inp + 7 + axis * 2, "<2B", 0, counts[axis] - 1)
                for transmitter, pair in enumerate(windows):
                    for axis, (real, imag, center) in enumerate(pair):
                        # Noncontiguous selectors catch hard-coded tip/ring offsets.
                        selector = 3 + transmitter * 5 + axis
                        r.write(inp + 0x12E4 + transmitter * 2 + axis, "<B", selector)
                        dft = dfts + (0x300 if axis == 0 else 0) + selector * 0x30
                        r.write(dft + 8, "<9h", *real)
                        r.write(dft + 0x1A, "<9h", *imag)
                        r.write(dft + 0x2C, "<bbB", center - 4, center + 4, center)
                mode = case % 8
                r.write(inp + 0x18, "<B", mode)
                r.write(inp + 0x1320 + mode * 4, "<I", case % 6)
                r.write(obj + 0x94, "<I", case % 6)
                r.write(r.symbol("_ZN12PenHistoryDb9mInstanceE"), "<B", hover)
            for r, ptrs in zip((stock, reference), blocks):
                r.call(0x682340, *ptrs[:3])
            for index, size in ((0, 0x1700), (1, 0x200), (2, 0x1348), (3, 0x600)):
                self.assertEqual(
                    bytes(stock.uc.mem_read(blocks[0][index], size)),
                    bytes(reference.uc.mem_read(blocks[1][index], size)),
                    (case, index),
                )
