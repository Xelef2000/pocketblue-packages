from pathlib import Path
import hashlib
import unittest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / 'surface-duo2/gnome-shell'


class ShellPackageTests(unittest.TestCase):
    def test_exact_source_snapshots(self):
        for name, expected in {
            'original-keyboard.js': 'df94e8906c6976734dd1b25581694f93c40fe8e38e23eaf8e3ea5f49305f9686',
            'original-unlockDialog.js': '5a8be44d14f535ba6014c1f442dd6b98d2f4f4d7b3728a7cf14e9d56c1d9e2be',
        }.items():
            self.assertEqual(hashlib.sha256((PACKAGE / name).read_bytes()).hexdigest(), expected)

    def test_only_validated_patches(self):
        spec = (PACKAGE / 'surface-duo2-shell.spec').read_text()
        self.assertIn('Patch0:         0001-keyboard-hotplug-lifecycle.patch', spec)
        self.assertIn('Patch1:         0003-unlock-dialog-late-callback-guard.patch', spec)
        self.assertNotIn('0002-', spec)
        self.assertIn('%global shell_evr 50.5-1.fc44', spec)
        self.assertIn('Requires:       gnome-shell = %{shell_evr}', spec)
        self.assertNotIn('systemctl restart', spec)

    def test_overlay_applies_to_both_shell_modes(self):
        conf = (PACKAGE / '90-surface-duo2-shell.conf').read_text()
        self.assertIn('/org/gnome/shell/ui=/usr/share/surface-duo2/gnome-shell', conf)
        spec = (PACKAGE / 'surface-duo2-shell.spec').read_text()
        self.assertIn('org.gnome.Shell@.service.d/', spec)

    def test_resume_opt_in_is_separate_package(self):
        spec = (ROOT / 'surface-duo2/input/surface-duo2-input.spec').read_text()
        base_files, resume_files = spec.split('%files\n', 1)[1].split('%files resume\n', 1)
        self.assertNotIn('enable-experimental-resume', base_files)
        self.assertIn('%config(noreplace) %{_sysconfdir}/surface-duo2/enable-experimental-resume', resume_files)
        self.assertIn('Requires:       %{name} = %{version}-%{release}', spec)


if __name__ == '__main__':
    unittest.main()
