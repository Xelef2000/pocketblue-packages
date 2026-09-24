from pathlib import Path
import runpy
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "surface-duo2/input"
API = runpy.run_path(str(SOURCE / "surface-duo2-input"))


class InputDiscovery(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def device(self, name, identity):
        path = self.root / name / "device"
        path.mkdir(parents=True)
        (path / "uevent").write_text(f"HID_ID={identity}\n")

    def test_enumeration_order_independent(self):
        self.device("hidraw0", "0003:0000045E:00000C1E")
        self.device("hidraw7", "001C:0000045E:00000C1D")
        self.assertEqual(API["select_node"](self.root), Path("/dev/hidraw7"))

    def test_missing_or_duplicate_fails(self):
        with self.assertRaises(ValueError):
            API["select_node"](self.root)
        for name in ("hidraw1", "hidraw4"):
            self.device(name, "001C:0000045E:00000C1D")
        with self.assertRaises(ValueError):
            API["select_node"](self.root)

    def test_malformed_or_other_device_does_not_match(self):
        self.device("hidraw2", "bad")
        self.device("hidraw3", "001C:0000045E:00000C1E")
        for name in ("hidraw2", "hidraw3", "hidraw99", "other"):
            self.assertFalse(API["is_d6"](name, self.root))

    def test_worker_and_target_gates(self):
        for name in ("iptsd-duo2@.service", "surface-duo2-input.target"):
            text = (SOURCE / name).read_text()
            self.assertIn("AssertPathExists=/etc/surface-duo2/enable-experimental-input", text)
            self.assertNotIn("[Install]", text)


if __name__ == "__main__":
    unittest.main()
