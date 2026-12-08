from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "surface-duo2/sensors"


class SensorIntegration(unittest.TestCase):
    def test_selinux_qrtr_policy_is_scoped(self):
        policy = (SOURCE / "surface-duo2-sensors.cil").read_text()
        self.assertIn("(allow iiosensorproxy_t self (qipcrtr_socket", policy)
        self.assertNotIn("permissive", policy)
        self.assertNotIn("unconfined", policy)
        spec = (SOURCE / "surface-duo2-sensors.spec").read_text()
        self.assertIn("%selinux_modules_install", spec)
        self.assertIn("%selinux_modules_uninstall surface-duo2-sensors", spec)

    def identify(self, data):
        with tempfile.TemporaryDirectory() as temporary:
            compatible = Path(temporary) / "compatible"
            if data is not None:
                compatible.write_bytes(data)
            return subprocess.run(
                [sys.executable, str(SOURCE / "surface-duo2-identify"),
                 "--compatible-file", str(compatible)], text=True, capture_output=True)

    def test_exact_compatible(self):
        result = self.identify(b"microsoft,surface-duo2\0qcom,sm8350\0")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "SURFACE_DUO2=1\n")

    def test_other_and_missing_platforms(self):
        for data in (None, b"", b"qcom,sm8350\0", b"microsoft,surface-duo2-other\0"):
            with self.subTest(data=data):
                result = self.identify(data)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")

    def test_all_entrypoints_fail_without_opt_in(self):
        for name in ("surface-duo2-slpi.service", "iio-sensor-proxy.conf", "ssc-hinge-iio.conf"):
            text = (SOURCE / name).read_text()
            self.assertIn("AssertPathExists=/etc/surface-duo2/enable-experimental-sensors", text)
            self.assertNotIn("ConditionPathExists=", text)

    def test_state_and_consumer_ordering(self):
        slpi = (SOURCE / "surface-duo2-slpi.service").read_text()
        self.assertIn("Requires=surface-duo2-sensor-state.service", slpi)
        self.assertIn("After=surface-duo2-sensor-state.service", slpi)
        self.assertIn("BindPaths=/var/lib/surface-duo2/sensors:", slpi)
        self.assertNotIn("[Install]", slpi)
        for name in ("iio-sensor-proxy.conf", "ssc-hinge-iio.conf"):
            text = (SOURCE / name).read_text()
            self.assertIn("Requires=surface-duo2-slpi.service", text)
            self.assertIn("After=surface-duo2-slpi.service", text)

    def test_cleanup_checks_platform_before_sysfs_access(self):
        text = (SOURCE / "surface-duo2-remoteproc-state").read_text()
        self.assertLess(text.index("/usr/libexec/surface-duo2-identify"),
                        text.index("/sys/class/remoteproc"))


if __name__ == "__main__":
    unittest.main()
