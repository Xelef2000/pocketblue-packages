from pathlib import Path
import json
import runpy
import tempfile
import unittest
from unittest.mock import patch

PACKAGE = Path(__file__).resolve().parents[1] / 'surface-duo2/wake-policy'


class WakePolicyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.run = runpy.run_path(str(PACKAGE / 'surface-duo2-wake-policy'))['run']
        self.state = self.base / 'saved.json'
        self.wake = self.base / 'wakeup'
        self.wake.write_text('enabled\n')
        self.run.__globals__.update(STATE=self.state, WAKE=self.wake, identify=lambda: None)

    def test_enabled_roundtrip(self):
        self.run('pre')
        self.assertEqual(self.wake.read_text().strip(), 'disabled')
        self.assertEqual(json.loads(self.state.read_text()), {'old': 'enabled'})
        self.run('post')
        self.assertEqual(self.wake.read_text().strip(), 'enabled')
        self.assertFalse(self.state.exists())

    def test_preserves_disabled(self):
        self.wake.write_text('disabled')
        self.run('pre')
        self.run('post')
        self.assertEqual(self.wake.read_text().strip(), 'disabled')

    def test_post_without_pre_is_noop(self):
        self.run('post')
        self.assertEqual(self.wake.read_text().strip(), 'enabled')

    def test_duplicate_pre_preserves_state(self):
        self.run('pre')
        saved = self.state.read_bytes()
        with self.assertRaises(RuntimeError):
            self.run('pre')
        self.assertEqual(saved, self.state.read_bytes())

    def test_disable_failure_retains_recovery(self):
        with patch.object(Path, 'write_text', side_effect=OSError('write failed')):
            with self.assertRaises(OSError):
                self.run('pre')
        self.assertTrue(self.state.exists())
        self.run('post')
        self.assertFalse(self.state.exists())

    def test_restore_failure_retains_recovery(self):
        self.run('pre')
        with patch.object(Path, 'write_text', side_effect=OSError('write failed')):
            with self.assertRaises(OSError):
                self.run('post')
        self.assertTrue(self.state.exists())
        self.run('post')
        self.assertEqual(self.wake.read_text().strip(), 'enabled')

    def test_invalid_saved_value_never_written(self):
        self.state.write_text('{"old":"invalid"}')
        with self.assertRaises(RuntimeError):
            self.run('post')
        self.assertEqual(self.wake.read_text().strip(), 'enabled')
        self.assertTrue(self.state.exists())

    def test_identity_failure_does_not_mutate(self):
        def fail():
            raise RuntimeError('wrong hardware')
        self.run.__globals__['identify'] = fail
        with self.assertRaises(RuntimeError):
            self.run('pre')
        self.assertFalse(self.state.exists())
        self.assertEqual(self.wake.read_text().strip(), 'enabled')

    def test_invalid_wake_value(self):
        self.wake.write_text('invalid')
        with self.assertRaises(RuntimeError):
            self.run('pre')
        self.assertFalse(self.state.exists())

    def test_package_is_opt_in_and_restores_on_failure(self):
        spec = (PACKAGE / 'surface-duo2-wake-policy.spec').read_text()
        self.assertIn('Requires:       surface-duo2-input-resume >= 0.1-4', spec)
        self.assertNotIn('systemctl restart', spec)
        unit = (PACKAGE / '90-surface-duo2-wake-policy.conf').read_text()
        self.assertIn('ExecStopPost=/usr/libexec/surface-duo2-wake-policy post', unit)
        self.assertNotIn('ExecStartPost=', unit)


if __name__ == '__main__':
    unittest.main()
