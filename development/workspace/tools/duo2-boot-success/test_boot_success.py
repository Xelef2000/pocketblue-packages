import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('marker', Path(__file__).with_name('duo2-boot-success.py'))
marker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(marker)

class BootSuccessTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.disk = Path(self.temp.name) / 'disk'
        self.disk.touch()
        subprocess.run(['truncate', '-s', '64M', self.disk], check=True)
        layout = ('label: gpt\nunit: sectors\n'
                  'start=2048, size=4096, name="boot_a", attrs="GUID:48,49,50,52,53"\n'
                  'start=6144, size=4096, name="boot_b", attrs="GUID:49,52,53"\n')
        subprocess.run(['sfdisk', '--sector-size', '4096', self.disk], input=layout,
                       text=True, stdout=subprocess.DEVNULL, check=True)

    def read(self):
        return marker.read_gpt(self.disk, 4096, self.disk.stat().st_size)

    def test_set_success_preserves_other_entries(self):
        before = self.read()
        self.assertEqual(marker.selected_slot(before, 1), 'a')
        subprocess.run(['sfdisk', '--sector-size', '4096', '--no-tell-kernel',
                        '--part-attrs', self.disk, '1', '48,49,50,52,53,54'],
                       check=True, stdout=subprocess.DEVNULL)
        expected = dict(before)
        expected['boot_a'] = (1, before['boot_a'][1] | marker.SUCCESS)
        self.assertEqual(self.read(), expected)

    def test_rejects_bad_backup_and_conflicting_lun(self):
        with self.assertRaises(ValueError):
            marker.selected_slot(self.read(), 2)
        with self.disk.open('r+b') as f:
            f.seek(-4096, 2)
            f.write(b'BAD GPT!')
        with self.assertRaises(ValueError):
            self.read()

    def test_rejects_both_active_and_unbootable(self):
        entries = self.read()
        entries['boot_b'] = (2, entries['boot_b'][1] | marker.ACTIVE)
        with self.assertRaises(ValueError):
            marker.selected_slot(entries, 1)
        entries = self.read()
        entries['boot_a'] = (1, entries['boot_a'][1] | marker.UNBOOTABLE)
        with self.assertRaises(ValueError):
            marker.selected_slot(entries, 1)

if __name__ == '__main__':
    unittest.main()
