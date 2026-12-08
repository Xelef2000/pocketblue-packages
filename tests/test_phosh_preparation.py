#!/usr/bin/env python3
"""Regression coverage for rejecting the port's incompatible tiled mapping."""
import importlib.machinery
import importlib.util
from pathlib import Path
import unittest

PACKAGE = Path(__file__).resolve().parents[1] / 'surface-duo2/phosh'
loader = importlib.machinery.SourceFileLoader('phosh_check', str(PACKAGE / 'surface-duo2-phosh-check'))
spec = importlib.util.spec_from_loader(loader.name, loader)
check = importlib.util.module_from_spec(spec)
loader.exec_module(check)


class MappingChecks(unittest.TestCase):
    def test_current_mutter_left_is_rejected(self):
        self.assertTrue(check.check_properties({
            'WL_OUTPUT': 'DSI-1', 'LIBINPUT_CALIBRATION_MATRIX': '0.5 0 0 0 1 0',
        }, 'DSI-1'))

    def test_current_mutter_right_has_two_errors(self):
        self.assertEqual(len(check.check_properties({
            'WL_OUTPUT': 'DSI-1', 'LIBINPUT_CALIBRATION_MATRIX': '0.5 0 0.5 0 1 0',
        }, 'DSI-2')), 2)

    def test_independent_outputs(self):
        for output in ('DSI-1', 'DSI-2'):
            self.assertEqual(check.check_properties({'WL_OUTPUT': output}, output), [])
            self.assertEqual(check.check_properties({
                'WL_OUTPUT': output, 'LIBINPUT_CALIBRATION_MATRIX': '1.0 0 0 0 1.0 0',
            }, output), [])

    def test_unknown_and_malformed_properties_fail(self):
        self.assertTrue(check.check_properties({}, 'DSI-1'))
        for value in ('garbage', 'nan 0 0 0 1 0', '1 0 0', ''):
            self.assertTrue(check.check_properties({
                'WL_OUTPUT': 'DSI-1', 'LIBINPUT_CALIBRATION_MATRIX': value,
            }, 'DSI-1'))


if __name__ == '__main__':
    unittest.main()
