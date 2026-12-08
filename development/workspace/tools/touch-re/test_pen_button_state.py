import itertools
import os
import unittest
from pen_button_state import ButtonState


class ButtonTests(unittest.TestCase):
    def test_four_samples_and_two_uncertain_inputs(self):
        b = ButtonState()
        self.assertEqual(b.update(0), 2)
        self.assertEqual([b.update(3) for _ in range(4)], [2, 2, 2, 1])
        self.assertEqual([b.update(2) for _ in range(2)], [1, 0])

    def test_invalid_input(self):
        with self.assertRaises(ValueError):
            ButtonState().update(4)


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock library not supplied')
class StockButtonTests(unittest.TestCase):
    def test_all_bounded_states_and_counter_bytes(self):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        instance = r.alloc(0x200)
        for initial, pending, counter, signal in itertools.product(range(3), range(2), range(256), range(4)):
            b = ButtonState()
            b.state, b.pending, b.count = initial, bool(pending), counter
            r.write(instance + 0xb8, '<IBB', initial, pending, counter)
            actual = r.call(0x687cb4, instance, signal) & 0xffffffff
            self.assertEqual(actual, b.update(signal), (initial, pending, counter, signal))
            self.assertEqual(r.read(instance + 0xb8, '<IBB'), (b.state, b.pending, b.count))
