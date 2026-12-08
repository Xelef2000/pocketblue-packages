"""Offline migration checks: all paths are temporary; no device access."""
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('migration', Path(__file__).parents[1] / 'stage-packaged-deployment.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class Migration(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.etc = self.root / 'new/etc'
        self.base = self.root / 'backup'
        self.base.mkdir()
        self.override = self.etc / 'systemd/system/duo2-rust-input.target'
        self.override.parent.mkdir(parents=True)
        self.override.write_text('local trial unit\n')
        self.overrides = {'systemd/system/duo2-rust-input.target': m.sha(self.override)}
        self.wants = self.etc / 'systemd/system/multi-user.target.wants'
        self.wants.mkdir()
        self.link = self.wants / 'duo2-rust-input.target'
        self.link.symlink_to('/etc/systemd/system/duo2-rust-input.target')
        (self.etc / 'surface-duo2').mkdir()
        for marker in ('enable-experimental-input', 'enable-experimental-resume'):
            (self.etc / 'surface-duo2' / marker).touch()
        self.original = self.root / 'private-calibration'
        self.original.mkdir()
        (self.original / 'manifest.json').write_text('{}')
        self.calibration = self.root / 'stable-calibration'
        self.old = self.root / 'old/etc/systemd/system/duo2-rust-input.target'
        self.old.parent.mkdir(parents=True)
        self.old.write_text('working rollback unit\n')

    def invoke(self):
        # Exercise the real tar backup, but never invoke host SELinux tools.
        real_run = m.run
        def safe_run(*args):
            if args[0] == 'tar':
                return real_run(*args)
            self.assertIn(args[0], ('setfiles', 'restorecon'))
        with patch.object(m, 'run', side_effect=safe_run), patch.object(m.os, 'sync'):
            m.migrate_etc(self.etc, self.overrides, self.base, self.calibration, self.original)

    def test_migrates_only_new_etc_and_preserves_private_data(self):
        self.invoke()
        self.assertFalse(self.override.exists())
        self.assertEqual(self.link.readlink(), Path('/usr/lib/systemd/system/duo2-rust-input.target'))
        self.assertEqual(self.calibration.resolve(), self.original)
        self.assertEqual((self.original / 'manifest.json').read_text(), '{}')
        self.assertEqual(self.old.read_text(), 'working rollback unit\n')
        self.assertTrue((self.base / 'staged-etc-before.tar').is_file())

    def test_changed_override_refuses_before_any_mutation(self):
        self.override.write_text('user changed this\n')
        with self.assertRaisesRegex(RuntimeError, 'override differs'):
            self.invoke()
        self.assertEqual(self.override.read_text(), 'user changed this\n')
        self.assertFalse((self.base / 'staged-etc-before.tar').exists())
        self.assertFalse(self.calibration.is_symlink())

    def test_mixed_boot_ownership_refuses_before_any_mutation(self):
        (self.wants / 'surface-duo2-input.target').symlink_to('/missing/original-target')
        with self.assertRaisesRegex(RuntimeError, 'original target still enabled'):
            self.invoke()
        self.assertTrue(self.override.exists())
        self.assertFalse((self.base / 'staged-etc-before.tar').exists())

    def test_missing_calibration_refuses_before_any_mutation(self):
        (self.original / 'manifest.json').unlink()
        with self.assertRaisesRegex(RuntimeError, 'private calibration missing'):
            self.invoke()
        self.assertTrue(self.override.exists())
        self.assertFalse((self.base / 'staged-etc-before.tar').exists())


if __name__ == '__main__':
    unittest.main()
