import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / 'surface-duo2' / 'pen-settings'


class PenSettingsPackageTests(unittest.TestCase):
    def test_metadata_is_a_quicksetting_package(self):
        metadata = json.loads((PACKAGE / 'metadata.json').read_text())
        self.assertEqual(metadata['KPackageStructure'], 'KPackage/GenericQML')
        self.assertEqual(metadata['KPlugin']['Id'],
                         'org.kde.duo2.quicksetting.pencharging')
        self.assertTrue(metadata['KPlugin']['Name'])
        self.assertTrue(metadata['KPlugin']['Description'])

    def test_card_uses_the_narrow_privileged_helper(self):
        qml = (PACKAGE / 'main.qml').read_text()
        self.assertIn('org.kde.plasma.private.mobileshell.quicksettingsplugin', qml)
        self.assertIn('/usr/bin/surface-duo2-pen-charger', qml)
        self.assertIn('sudo -n', qml)
        self.assertNotIn('pkexec', qml)
        self.assertNotIn('/sys/devices/platform/pen-charger/state', qml)

    def test_sudoers_allows_only_the_pen_charger(self):
        sudoers = (PACKAGE / '90-surface-duo2-pen-charger.sudoers').read_text()
        rules = [line for line in sudoers.splitlines()
                 if line and not line.startswith('#')]
        self.assertEqual(rules, [
            '%wheel ALL=(root) NOPASSWD: /usr/bin/surface-duo2-pen-charger',
        ])

    def test_helper_refuses_unprivileged_writes(self):
        helper = (PACKAGE / 'surface-duo2-pen-charger').read_text()
        self.assertIn('state_path=/sys/devices/platform/pen-charger/state', helper)
        self.assertIn('must be run as root to change state', helper)
        self.assertIn('enabled', helper)
        self.assertIn('disabled', helper)

    def test_spec_installs_the_loader_path(self):
        spec = (PACKAGE / 'surface-duo2-pen-settings.spec').read_text()
        self.assertIn('%{_datadir}/plasma/quicksettings/', spec)
        self.assertIn('%{_bindir}/surface-duo2-pen-charger', spec)
        self.assertIn('%{_sysconfdir}/sudoers.d/90-surface-duo2-pen-charger', spec)


if __name__ == '__main__':
    unittest.main()
