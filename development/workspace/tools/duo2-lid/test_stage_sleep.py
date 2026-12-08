import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('stage_sleep', Path(__file__).with_name('stage-sleep-deployment.py'))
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
        return etc, base, wants

    def test_enable_only_offline_lid(self):
        with tempfile.TemporaryDirectory() as tmp:
            etc, base, wants = self.fixture(Path(tmp))
            original = etc / 'surface-duo2/rust-input.conf'
            original.write_text('private profile unchanged\n')
            with patch.object(stage, 'run') as run:
                stage.migrate_etc(etc, {}, base)
            self.assertEqual((wants / 'duo2-lid.service').readlink(), Path('/usr/lib/systemd/system/duo2-lid.service'))
            self.assertEqual(original.read_text(), 'private profile unchanged\n')
            self.assertEqual(run.call_args_list[0].args[0], 'tar')

    def test_missing_optin_changes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            etc, base, wants = self.fixture(Path(tmp))
            (etc / 'surface-duo2/enable-experimental-resume').unlink()
            with patch.object(stage, 'run') as run:
                with self.assertRaises(RuntimeError):
                    stage.migrate_etc(etc, {}, base)
                run.assert_not_called()
            self.assertFalse((wants / 'duo2-lid.service').is_symlink())


if __name__ == '__main__':
    unittest.main()
