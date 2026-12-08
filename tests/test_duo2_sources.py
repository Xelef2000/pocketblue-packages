"""Offline provenance checks; never contacts or changes a device."""
import configparser
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "surface-duo2/reference/device-r55"


class DeviceSources(unittest.TestCase):
    def test_hexagonrpcd_source_manifest(self):
        source = ROOT / "surface-duo2/hexagonrpcd"
        manifest = json.loads((source / "sources.sha256.json").read_text())
        checked = 0
        for name, digest in manifest.items():
            if name.endswith(".tar.gz"):
                continue
            with self.subTest(name=name):
                self.assertEqual(hashlib.sha256((source / name).read_bytes()).hexdigest(), digest)
            checked += 1
        self.assertEqual(checked, 8)

    def test_sensor_candidate_source_manifests(self):
        for directory, count in (
            ("common/libssc", 5),
            ("surface-duo2/iio-sensor-proxy", 3),
            ("surface-duo2/ssc-hinge-iio", 2),
        ):
            source = ROOT / directory
            checked = 0
            for line in (source / "SHA512SUMS").read_text().splitlines():
                digest, name = line.split(maxsplit=1)
                if name.endswith(".tar.gz"):
                    continue
                with self.subTest(directory=directory, name=name):
                    self.assertEqual(hashlib.sha512((source / name).read_bytes()).hexdigest(), digest)
                checked += 1
            self.assertEqual(checked, count)

    def test_recovered_files_match_archive_manifest(self):
        manifest = json.loads((REFERENCE / "provenance.json").read_text())
        self.assertEqual(len(manifest["files"]), 37)
        for name, record in manifest["files"].items():
            with self.subTest(name=name):
                self.assertEqual(
                    hashlib.sha256((REFERENCE / name).read_bytes()).hexdigest(),
                    record["sha256"],
                )

    def test_hardware_config_matches_accepted_package(self):
        paths = (
            "usr/share/alsa/ucm2/Microsoft/SurfaceDuo2/SurfaceDuo2.conf",
            "usr/share/alsa/ucm2/Microsoft/SurfaceDuo2/HiFi.conf",
        )
        for name in paths:
            with self.subTest(name=name):
                self.assertEqual(
                    (REFERENCE / name).read_bytes(),
                    (ROOT / "surface-duo2/hardware-config" / Path(name).name).read_bytes(),
                )

    def test_tablet_profile_preserves_geometry_and_adds_system_integration(self):
        archived = configparser.ConfigParser()
        archived.read(REFERENCE / "usr/share/libwacom/surface-duo2.tablet")
        current = configparser.ConfigParser()
        current.read(ROOT / "surface-duo2/hardware-config/surface-duo2.tablet")
        self.assertEqual(current["Device"]["IntegratedIn"], "Display;System")
        self.assertEqual(archived["Device"]["IntegratedIn"], "Display")
        # Only integration changes: preserve device identity, geometry and features.
        current["Device"]["IntegratedIn"] = "Display"
        self.assertEqual(dict(current["Device"]), dict(archived["Device"]))
        self.assertEqual(dict(current["Features"]), dict(archived["Features"]))
        self.assertEqual(current.sections(), archived.sections())

    def test_local_input_sources_match_accepted_manifest(self):
        source = ROOT / "surface-duo2/iptsd"
        checked = 0
        for line in (source / "SHA512SUMS").read_text().splitlines():
            digest, name = line.split(maxsplit=1)
            if name.endswith(".tar.gz"):
                # The SRPM helper downloads and verifies these separately.
                continue
            with self.subTest(name=name):
                self.assertEqual(hashlib.sha512((source / name).read_bytes()).hexdigest(), digest)
            checked += 1
        self.assertEqual(checked, 33)


if __name__ == "__main__":
    unittest.main()
