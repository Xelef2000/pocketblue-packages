import os
import random
import unittest

from pen_edge_gate import should_refresh


class EdgeGateTests(unittest.TestCase):
    def test_edges_and_guards(self):
        self.assertTrue(should_refresh(1, 0, 29, 6))
        self.assertTrue(should_refresh(28, 0, 29, 7))
        self.assertFalse(should_refresh(13, 0, 29, 6))
        self.assertFalse(should_refresh(0, 0, 29, 3))
        self.assertTrue(should_refresh(0, 0, 0, 6))
        with self.assertRaises(ValueError):
            should_refresh(256, 0, 29, 6)

    @unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
    def test_stock_gate_and_substitution(self):
        from stock_runtime import StockRuntime
        from reference_edge_gate_hook import install_reference_edge_gate
        from unicorn import UC_HOOK_CODE, arm64_const as arm
        stock = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        replacement = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        stats = install_reference_edge_gate(replacement)
        aux = stock.alloc(0xe78)
        self.assertEqual(aux, replacement.alloc(0xe78))
        for runtime in (stock, replacement):
            for address in (0x672e0c, 0x672ecc):
                runtime.uc.hook_add(UC_HOOK_CODE, lambda uc, *args: uc.emu_stop(),
                                    begin=address, end=address)
        rng = random.Random(0x672e80)
        for case in range(4000):
            lo, hi = sorted((rng.randrange(256), rng.randrange(256)))
            antenna = rng.choice((lo, hi, min(lo+1, 255), max(hi-1, 0), rng.randrange(256)))
            method = rng.choice((0, 1, 3, 6, 7, 8, 10, 0xffffffff))
            selected = should_refresh(antenna, lo, hi, method)
            for runtime in (stock, replacement):
                for register, value in ((19, aux), (27, case % 2), (22, antenna), (10, lo), (9, hi)):
                    runtime.uc.reg_write(getattr(arm, 'UC_ARM64_REG_X'+str(register)), value)
                runtime.write(aux+0xe4c+(case % 2)*4, '<I', method)
                runtime.call(0x672e80, stop_at=0x672ecc if selected else 0x672e0c)
        self.assertEqual(stats['calls'], 4000)
