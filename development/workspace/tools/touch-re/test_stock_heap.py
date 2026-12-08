import os
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock library not supplied')
class HeapTests(unittest.TestCase):
    def test_bounds_and_preserved_addresses(self):
        from stock_runtime import StockRuntime
        for capacity in (32, 64):
            r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'], heap_capacity_mib=capacity)
            self.assertEqual(r.alloc(0x1000000), 0x2000000)
            self.assertEqual(r.alloc(0x1000000), 0x3000000)
            if capacity == 64:
                self.assertEqual(r.alloc(0x1000000), 0x8000000)
                self.assertEqual(r.alloc(0x1000000), 0x9000000)
            before = r.heap, r.heap_used_bytes
            with self.assertRaises(RuntimeError):
                r.alloc(1)
            self.assertEqual((r.heap, r.heap_used_bytes), before)
            self.assertEqual(r.heap_used_bytes, capacity * 1024 * 1024)

    def test_alignment_and_invalid_size(self):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        self.assertEqual(r.alloc(0), 0x2000000)
        self.assertEqual(r.alloc(1), 0x2000010)
        before = r.heap
        for n in (-1, 0x1000001):
            with self.assertRaises(RuntimeError):
                r.alloc(n)
            self.assertEqual(r.heap, before)
