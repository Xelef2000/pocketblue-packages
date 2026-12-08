import struct
import unittest
from pen_estimator_fixture import FIELDS, validate_estimator_state


class EstimatorFixtureTests(unittest.TestCase):
    def test_layout_and_nonfinite_bits(self):
        state = {'estimator_state_version': 1}
        spans = []
        for name, (offset, fmt) in FIELDS.items():
            state[name+'_hex'] = bytes(struct.calcsize(fmt)).hex()
            spans.append((offset, offset+struct.calcsize(fmt)))
        spans.sort()
        self.assertTrue(all(left[1] <= right[0] for left, right in zip(spans, spans[1:])))
        values = struct.pack('<10d', float('nan'), float('inf'), -0., *([0.]*7))
        state['estimator_tip_amplitudes_hex'] = values.hex()
        self.assertEqual(validate_estimator_state(state)[0x6e0], values)
        state['estimator_tip_amplitudes_hex'] = struct.pack('<10d', *([1e10]*10)).hex()
        with self.assertRaises(ValueError):
            validate_estimator_state(state)

    def test_requires_explicit_new_snapshot(self):
        with self.assertRaises(ValueError):
            validate_estimator_state({})
