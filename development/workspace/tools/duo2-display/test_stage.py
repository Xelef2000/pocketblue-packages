import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('stage_brightness', Path(__file__).with_name('stage-brightness-deployment.py'))
stage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stage)


class MigrationTests(unittest.TestCase):
    def fixture(self, root):
        etc, base = root / 'new/etc', root / 'backup'
        wants = etc / 'systemd/system/multi-user.target.wants'
        wants.mkdir(parents=True)
        base.mkdir()
        (wants / 'duo2-rust-input.target').symlink_to('/usr/lib/systemd/system/duo2-rust-input.target')
        (etc / 'surface-duo2').mkdir()
        for marker in ('enable-experimental-input', 'enable-experimental-resume'):
            (etc / 'surface-duo2' / marker).touch()
        (wants / 'duo2-lid.service').symlink_to('/usr/lib/systemd/system/duo2-lid.service')
        (etc / 'systemd/system/display-manager.service').symlink_to('/usr/lib/systemd/system/gdm.service')
        (etc / 'xdg').mkdir()
        (etc / 'xdg/kcminputrc').write_text('MapToWorkspace=true\n')
        return etc, base, wants

    def test_preserve_offline_configuration(self):
        with tempfile.TemporaryDirectory() as tmp:
            etc, base, wants = self.fixture(Path(tmp))
            original = etc / 'surface-duo2/rust-input.conf'
            original.write_text('private profile unchanged\n')
            with patch.object(stage, 'run') as run:
                stage.migrate_etc(etc, {}, base)
            self.assertEqual((wants / 'duo2-lid.service').readlink(), Path('/usr/lib/systemd/system/duo2-lid.service'))
            self.assertEqual(original.read_text(), 'private profile unchanged\n')
            self.assertEqual((etc / 'systemd/user/org.gnome.Shell@user.service.d/zzz-duo2-brightness-vendor.conf').read_text(), '[Service]\nUnsetEnvironment=LD_LIBRARY_PATH\n')
            self.assertEqual(run.call_args_list[0].args[0], 'tar')

    def test_missing_optin_changes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            etc, base, wants = self.fixture(Path(tmp))
            (etc / 'surface-duo2/enable-experimental-resume').unlink()
            with patch.object(stage, 'run') as run:
                with self.assertRaises(RuntimeError):
                    stage.migrate_etc(etc, {}, base)
                run.assert_not_called()
            self.assertTrue((wants / 'duo2-lid.service').is_symlink())

    def test_legacy_provider_switches_to_rust(self):
        with tempfile.TemporaryDirectory() as tmp:
            etc, base, wants = self.fixture(Path(tmp))
            (wants / 'duo2-rust-input.target').unlink()
            (wants / 'surface-duo2-input.target').symlink_to('/usr/lib/systemd/system/surface-duo2-input.target')
            with patch.object(stage, 'run'):
                stage.migrate_etc(etc, {}, base)
            self.assertTrue((wants / 'duo2-rust-input.target').is_symlink())
            self.assertFalse((wants / 'surface-duo2-input.target').is_symlink())

    def test_mixed_input_providers_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            etc, base, wants = self.fixture(Path(tmp))
            (wants / 'surface-duo2-input.target').symlink_to('/usr/lib/systemd/system/surface-duo2-input.target')
            with patch.object(stage, 'run') as run:
                with self.assertRaises(RuntimeError):
                    stage.migrate_etc(etc, {}, base)
                run.assert_not_called()


class OverrideTests(unittest.TestCase):
    fixture = MigrationTests.fixture

    def test_hash_mismatch_is_rejected_before_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            etc, base, wants = self.fixture(Path(tmp))
            rel = 'systemd/system/duo2-rust-touch.service.d/90-phosh-health-fix.conf'
            override = etc / rel
            override.parent.mkdir()
            override.write_text('changed')
            with patch.object(stage, 'run') as run:
                with self.assertRaises(RuntimeError):
                    stage.migrate_etc(etc, {rel: '0' * 64}, base)
                run.assert_not_called()
            self.assertEqual(override.read_text(), 'changed')

    def test_verified_override_archived_before_removal(self):
        import tarfile
        with tempfile.TemporaryDirectory() as tmp:
            etc, base, wants = self.fixture(Path(tmp))
            rel = 'systemd/system/duo2-rust-touch.service.d/90-phosh-health-fix.conf'
            override = etc / rel
            override.parent.mkdir()
            override.write_text('known override')
            stage.migrate_etc(etc, {rel: stage.sha(override)}, base)
            self.assertFalse(override.exists())
            with tarfile.open(base / 'staged-etc-before.tar') as archive:
                self.assertEqual(archive.extractfile('./' + rel).read(), b'known override')


if __name__ == '__main__':
    unittest.main()
