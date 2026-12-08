import importlib.util
import binascii
import fcntl
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch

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
        before, snapshot = marker.read_gpt(self.disk, 4096, self.disk.stat().st_size, snapshot=True)
        self.assertEqual(marker.selected_slot(before, 1), 'a')
        subprocess.run(['sfdisk', '--sector-size', '4096', '--lock=yes', '--no-tell-kernel',
                        '--part-attrs', self.disk, '1', '48,49,50,52,53,54'],
                       check=True, stdout=subprocess.DEVNULL)
        expected = dict(before)
        expected['boot_a'] = (1, before['boot_a'][1] | marker.SUCCESS)
        self.assertEqual(self.read(), expected)
        _, after = marker.read_gpt(self.disk, 4096, self.disk.stat().st_size, snapshot=True)
        marker.verify_success_update(snapshot, after, 1, before['boot_a'][1])
        geometry, count, entry_size, raw = after
        changed = bytearray(raw)
        changed[16] ^= 1  # partition UUID changes without a name/attribute change
        with self.assertRaisesRegex(ValueError, 'readback differs'):
            marker.verify_success_update(snapshot, (geometry, count, entry_size, bytes(changed)),
                                         1, before['boot_a'][1])
        with self.assertRaisesRegex(ValueError, 'readback differs'):
            marker.verify_success_update(snapshot, (bytes(len(geometry)), count, entry_size, raw),
                                         1, before['boot_a'][1])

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

    def test_rejects_valid_but_different_backup_entries(self):
        sector = 4096
        with self.disk.open('r+b') as f:
            f.seek(-sector, 2)
            header = bytearray(f.read(sector))
            entry_lba, count, size, _ = struct.unpack_from('<QIII', header, 72)
            f.seek(entry_lba * sector)
            entries = bytearray(f.read(count * size))
            entries[48] ^= 1
            f.seek(entry_lba * sector)
            f.write(entries)
            struct.pack_into('<I', header, 88, binascii.crc32(entries))
            struct.pack_into('<I', header, 16, 0)
            struct.pack_into('<I', header, 16, binascii.crc32(header[:92]))
            f.seek(-sector, 2)
            f.write(header)
        with self.assertRaisesRegex(ValueError, 'copies disagree'):
            self.read()

    def test_missing_slot_and_no_active_priority_are_rejected(self):
        entries = self.read()
        del entries['boot_b']
        with self.assertRaisesRegex(ValueError, 'missing boot slot'):
            marker.selected_slot(entries, 1)
        entries = self.read()
        entries['boot_a'] = (1, entries['boot_a'][1] & ~marker.PRIORITY)
        with self.assertRaisesRegex(ValueError, 'do not agree'):
            marker.selected_slot(entries, 1)

    def test_rejects_invalid_disk_geometry(self):
        with self.assertRaisesRegex(ValueError, 'disk geometry'):
            marker.read_gpt(self.disk, 4096, self.disk.stat().st_size - 1)

    def test_corrupt_primary_entries_are_rejected(self):
        with self.disk.open('r+b') as f:
            f.seek(2 * 4096 + 48)
            value = f.read(1)
            f.seek(-1, 1)
            f.write(bytes([value[0] ^ 1]))
        with self.assertRaisesRegex(ValueError, 'entry checksum'):
            self.read()

    def test_interrupted_gpt_update_is_detected(self):
        # Model one GPT copy being updated before an interruption; neither
        # checksum-valid but inconsistent copies nor torn writes are trusted.
        with self.disk.open('r+b') as f:
            f.seek(-4096, 2)
            f.write(b'\0' * 4096)
        with self.assertRaises(ValueError):
            self.read()

    def test_unverified_slot_b_and_wrong_lun(self):
        entries = self.read()
        entries['boot_a'] = (1, entries['boot_a'][1] & ~marker.ACTIVE)
        entries['boot_b'] = (2, entries['boot_b'][1] | marker.ACTIVE)
        self.assertEqual(marker.selected_slot(entries, 2), 'b')
        with self.assertRaises(ValueError):
            marker.selected_slot(entries, 1)

    def test_main_refuses_slot_b_and_never_invokes_writer(self):
        entries, snapshot = marker.read_gpt(self.disk, 4096, self.disk.stat().st_size, snapshot=True)
        entries['boot_a'] = (1, entries['boot_a'][1] & ~marker.ACTIVE)
        entries['boot_b'] = (2, entries['boot_b'][1] | marker.ACTIVE)
        class FakePath:
            def __init__(self, value): self.value = value
            def resolve(self, strict=False): return self
            def __str__(self): return self.value
            def read_bytes(self): return b'microsoft,surface-duo2\0'
            def read_text(self): return '2'
            def exists(self): return False
        def command(*args):
            if args[0] == 'lsblk': return 'sde'
            if args[1] == '--getss': return '4096'
            if args[1] == '--getsize64': return str(self.disk.stat().st_size)
            raise AssertionError(args)
        with patch.object(marker, 'Path', FakePath), patch.object(marker.os, 'geteuid', return_value=0), \
             patch.object(marker, 'command', side_effect=command), \
             patch.object(marker, 'read_gpt', return_value=(entries, snapshot)), \
             patch.object(marker.sys, 'argv', ['duo2-boot-success']), \
             patch.object(marker.subprocess, 'run') as writer:
            with self.assertRaisesRegex(ValueError, 'only the verified slot A'):
                marker.main()
            writer.assert_not_called()

    def test_locked_update_and_busy_lock_refusal(self):
        entries, before = marker.read_gpt(self.disk, 4096, self.disk.stat().st_size, snapshot=True)
        number, attrs = entries['boot_a']
        with self.disk.open('rb') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with patch.object(marker.subprocess, 'run') as writer:
                with self.assertRaises(BlockingIOError):
                    marker.mark_success(self.disk, 4096, self.disk.stat().st_size,
                                        entries, before, number, attrs)
                writer.assert_not_called()
        real_run = subprocess.run
        def run_for_regular_file(args, **kwargs):
            self.assertIn('--lock=no', args)
            return real_run([args[0], '--sector-size', '4096', *args[1:]],
                            stdout=subprocess.DEVNULL, **kwargs)
        with patch.object(marker.subprocess, 'run', side_effect=run_for_regular_file), \
             patch.object(marker.os, 'sync'):
            marker.mark_success(self.disk, 4096, self.disk.stat().st_size,
                                entries, before, number, attrs)
        self.assertTrue(self.read()['boot_a'][1] & marker.SUCCESS)

    def test_rejects_change_between_preflight_and_lock(self):
        entries, before = marker.read_gpt(self.disk, 4096, self.disk.stat().st_size, snapshot=True)
        subprocess.run(['sfdisk', '--sector-size', '4096', '--lock=yes', '--no-tell-kernel',
                        '--part-attrs', self.disk, '1', '48,49,50,52,53,54'],
                       check=True, stdout=subprocess.DEVNULL)
        with patch.object(marker.subprocess, 'run') as writer:
            with self.assertRaisesRegex(ValueError, 'changed after preflight'):
                marker.mark_success(self.disk, 4096, self.disk.stat().st_size,
                                    entries, before, *entries['boot_a'])
            writer.assert_not_called()

if __name__ == '__main__':
    unittest.main()
