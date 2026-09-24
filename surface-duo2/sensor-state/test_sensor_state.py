import concurrent.futures
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HELPER = Path(__file__).resolve().with_name("surface-duo2-sensor-state")


class SensorState(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.seed = self.root / "seed"
        self.state = self.root / "state"
        (self.seed / "registry").mkdir(parents=True)
        (self.seed / "registry/calibration.json").write_text("factory")
        (self.seed / "sns_reg_version").write_text("1")

    def run_helper(self):
        return subprocess.run([sys.executable, str(HELPER), "--seed", str(self.seed),
                               "--state", str(self.state)], text=True, capture_output=True)

    def test_seed_and_preserve_changes(self):
        self.assertEqual(self.run_helper().returncode, 0)
        target = self.state / "sensors/registry/calibration.json"
        self.assertEqual(target.read_text(), "factory")
        target.write_text("calibrated")
        (self.seed / "registry/calibration.json").write_text("new factory default")
        self.assertEqual(self.run_helper().returncode, 0)
        self.assertEqual(target.read_text(), "calibrated")

    def test_missing_seed_fails_without_partial_destination(self):
        self.seed = self.root / "missing"
        self.assertNotEqual(self.run_helper().returncode, 0)
        self.assertFalse((self.state / "sensors").exists())

    def test_symlink_in_seed_is_rejected(self):
        (self.seed / "escape").symlink_to(self.root)
        self.assertNotEqual(self.run_helper().returncode, 0)
        self.assertFalse((self.state / "sensors").exists())

    def test_destination_symlink_is_rejected(self):
        self.state.mkdir()
        (self.state / "sensors").symlink_to(self.seed)
        self.assertNotEqual(self.run_helper().returncode, 0)
        self.assertEqual((self.seed / "registry/calibration.json").read_text(), "factory")

    def test_incomplete_existing_state_is_not_overwritten(self):
        (self.state / "sensors").mkdir(parents=True)
        marker = self.state / "sensors/keep"
        marker.write_text("important")
        self.assertNotEqual(self.run_helper().returncode, 0)
        self.assertEqual(marker.read_text(), "important")

    def test_concurrent_initializers(self):
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: self.run_helper(), range(2)))
        self.assertTrue(all(result.returncode == 0 for result in results))
        self.assertEqual((self.state / "sensors/registry/calibration.json").read_text(), "factory")
        self.assertEqual(list(self.state.glob(".seed-*")), [])

    def test_readonly_seed_produces_owner_writable_state(self):
        (self.seed / "registry/calibration.json").chmod(0o444)
        self.assertEqual(self.run_helper().returncode, 0)
        target = self.state / "sensors/registry/calibration.json"
        self.assertTrue(target.stat().st_mode & 0o200)
        self.assertEqual((self.seed / "registry/calibration.json").stat().st_mode & 0o222, 0)


if __name__ == "__main__":
    unittest.main()
