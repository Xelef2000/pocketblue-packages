"""Controller selection tests: temporary directories only, no USB writes."""
from pathlib import Path
import subprocess
import tempfile
import unittest

HELPER = Path(__file__).resolve().parents[1] / 'common/usb-network/usb-network-select-udc'


class ControllerSelection(unittest.TestCase):
    def select(self, root, requested='', seconds='0'):
        return subprocess.run(['bash', '-c',
            'source "$1"; usb_network_select_udc "$2" "$3" "$4"',
            'test', str(HELPER), str(root), requested, seconds],
            capture_output=True, text=True, timeout=3)

    def test_explicit_and_default(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'a600000.usb').mkdir()
            (root / 'a800000.usb').mkdir()
            self.assertEqual(self.select(root).stdout.strip(), 'a600000.usb')
            result = self.select(root, 'a800000.usb')
            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stdout.strip(), 'a800000.usb')

    def test_no_fallback_for_missing_explicit_controller(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'a800000.usb').mkdir()
            result = self.select(root, 'a600000.usb')
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, '')

    def test_empty_directory_and_invalid_requests(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertNotEqual(self.select(directory).returncode, 0)
            for requested in ('../elsewhere', '/tmp', 'a600000.usb;true'):
                self.assertNotEqual(self.select(directory, requested).returncode, 0)
            self.assertNotEqual(self.select(directory, seconds='-1').returncode, 0)


if __name__ == '__main__':
    unittest.main()
