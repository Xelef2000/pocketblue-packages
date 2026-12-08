#!/usr/bin/env python3
"""Exercise the actual hooks with isolated sysfs/dev/run fixtures, no hardware."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

PACKAGE = Path('/home/felix/.local/var/pmbootstrap/cache_git/pmaports/device/testing/device-microsoft-surface-duo2')


class Hooks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='duo2-initfs-test-')
        self.root = Path(self.tmp.name)
        self.bin = self.root / 'bin'
        self.bin.mkdir()
        self.env = dict(os.environ, PATH=f'{self.bin}:/usr/bin:/bin')
        for name, text in {
            'unl0kr': '#!/bin/sh\nexit 0\n',
            'udevadm': '#!/bin/sh\nexit 0\n',
            'sleep': '#!/bin/sh\nexec /bin/sleep 0.005\n',
            'iptsd': '#!/bin/sh\necho "$IPTSD_D6_PANEL $1"\nexec /bin/sleep 120\n',
        }.items():
            path = self.bin / name
            path.write_text(text)
            path.chmod(0o755)
        for name in ('touch', 'touch-cleanup'):
            source = (PACKAGE / f'surface-duo2-initramfs-{name}.sh').read_text()
            for prefix in ('/sys/', '/dev/', '/run/'):
                source = source.replace(prefix, str(self.root) + prefix)
            source = source.replace(str(self.root) + '/dev/null', '/dev/null')
            path = self.root / f'{name}.sh'
            path.write_text(source)
        self.state = self.root / 'run/surface-duo2-initramfs-touch'

    def run_hook(self, name='touch'):
        return subprocess.run(['sh', str(self.root / f'{name}.sh')], env=self.env,
                              capture_output=True, text=True, timeout=10)

    def fixture(self):
        # Unrelated hidraw0 must not be selected; D6 is deliberately hidraw7.
        for number, identity in [(0, '0003:00001234:00005678'), (7, '001C:0000045E:00000C1D')]:
            path = self.root / f'sys/class/hidraw/hidraw{number}/device/uevent'
            path.parent.mkdir(parents=True)
            path.write_text(f'HID_ID={identity}\n')
            device = self.root / f'dev/hidraw{number}'
            device.parent.mkdir(exist_ok=True)
            device.touch()
        for number, panel in enumerate(('left', 'right')):
            path = self.root / f'sys/class/input/event{number}/device/name'
            path.parent.mkdir(parents=True)
            path.write_text(f'IPTSD Virtual Microsoft D6 {panel} touchscreen 045E:0C1E\n')

    def tearDown(self):
        self.run_hook('touch-cleanup')
        self.tmp.cleanup()

    def test_missing_unlocker(self):
        (self.bin / 'unl0kr').unlink()
        self.assertEqual(self.run_hook().returncode, 0)
        self.assertFalse(self.state.exists())

    def test_missing_d6_fails_open(self):
        result = self.run_hook()
        self.assertEqual(result.returncode, 0)
        self.assertIn('controller unavailable', result.stderr)
        self.assertFalse(self.state.exists())

    def test_discovery_idempotence_and_cleanup(self):
        self.fixture()
        self.assertEqual(self.run_hook().returncode, 0)
        first = {p.name: p.read_text() for p in self.state.glob('*.pid')}
        self.assertEqual(len(first), 2)
        self.assertEqual(self.run_hook().returncode, 0)
        self.assertEqual(first, {p.name: p.read_text() for p in self.state.glob('*.pid')})
        for panel in ('left', 'right'):
            self.assertIn(f'{panel} {self.root}/dev/hidraw7', (self.state / f'{panel}.log').read_text())
        self.assertEqual(self.run_hook('touch-cleanup').returncode, 0)
        self.assertEqual(list(self.state.glob('*.pid')), [])

    def test_cleanup_ignores_reused_and_invalid_pids(self):
        self.state.mkdir(parents=True)
        (self.state / 'left.pid').write_text(f'{os.getpid()} 0\n')
        (self.state / 'right.pid').write_text('-1 0\n')
        self.assertEqual(self.run_hook('touch-cleanup').returncode, 0)
        self.assertFalse(self.state.exists())

    def test_worker_failure_preserves_keyboard_path(self):
        self.fixture()
        (self.bin / 'iptsd').write_text('#!/bin/sh\necho startup-failed >&2\nexit 1\n')
        # No virtual devices appeared from the failed processes.
        for path in (self.root / 'sys/class/input').glob('event*/device/name'):
            path.unlink()
        result = self.run_hook()
        self.assertEqual(result.returncode, 0)
        self.assertIn('use USB keyboard', result.stderr)
        self.assertIn('startup-failed', (self.state / 'left.log').read_text())


if __name__ == '__main__':
    unittest.main()
