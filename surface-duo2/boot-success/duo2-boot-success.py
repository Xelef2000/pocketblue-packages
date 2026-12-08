#!/usr/bin/env python3
"""Safely mark the current Duo 2 Qualcomm boot slot successful."""
import binascii
import fcntl
import os
from pathlib import Path
import struct
import subprocess
import sys

SUCCESS = 1 << 54
ACTIVE = 1 << 50
UNBOOTABLE = 1 << 55
PRIORITY = 3 << 48


def command(*args):
    return subprocess.check_output(args, text=True).strip()


def read_gpt(path, sector_size, size, *, snapshot=False):
    """Validate both GPT headers and entry arrays before trusting attributes."""
    if sector_size < 512 or size % sector_size or size // sector_size < 6:
        raise ValueError('invalid GPT disk geometry')
    def read_at(f, offset, count):
        f.seek(offset)
        data = f.read(count)
        if len(data) != count:
            raise ValueError('short GPT read')
        return data

    with open(path, 'rb', buffering=0) as f:
        headers = []
        stable_headers = []
        for lba in (1, size // sector_size - 1):
            raw = read_at(f, lba * sector_size, sector_size)
            if raw[:8] != b'EFI PART':
                raise ValueError('missing GPT signature')
            length, checksum = struct.unpack_from('<II', raw, 12)
            if not 92 <= length <= sector_size:
                raise ValueError('invalid GPT header length')
            hdr = bytearray(raw[:length]); hdr[16:20] = b'\0' * 4
            if binascii.crc32(hdr) != checksum:
                raise ValueError('invalid GPT header checksum')
            current, alternate = struct.unpack_from('<QQ', raw, 24)
            entry_lba, count, entry_size, entry_crc = struct.unpack_from('<QIII', raw, 72)
            first, last = struct.unpack_from('<QQ', raw, 40)
            sectors = (count * entry_size + sector_size - 1) // sector_size
            if (current != lba or not 1 <= count <= 4096 or
                    not 128 <= entry_size <= 4096 or entry_size % 8 or
                    not 2 <= first <= last < size // sector_size - 1 or
                    (lba == 1 and not 2 <= entry_lba <= first - sectors) or
                    (lba != 1 and not last < entry_lba <= lba - sectors)):
                raise ValueError('invalid GPT geometry')
            entries = read_at(f, entry_lba * sector_size, count * entry_size)
            if binascii.crc32(entries) != entry_crc:
                raise ValueError('invalid GPT entry checksum')
            # Only these checksums should change when the attribute changes.
            # Keep the rest of each header, including its entry-array location.
            stable = bytearray(raw[:length])
            stable[16:20] = b'\0' * 4
            stable[88:92] = b'\0' * 4
            stable_headers.append(bytes(stable))
            headers.append((current, alternate, raw[40:72], count, entry_size, entries))
        a, b = headers
        if a[1] != b[0] or b[1] != a[0] or a[2:] != b[2:]:
            raise ValueError('GPT copies disagree')
        entries = {}
        for n in range(a[3]):
            item = a[5][n*a[4]:(n+1)*a[4]]
            if item[:16] == bytes(16):
                continue
            name = item[56:128].decode('utf-16le').split('\0', 1)[0]
            if name in entries:
                raise ValueError('duplicate GPT label')
            entries[name] = (n + 1, struct.unpack_from('<Q', item, 48)[0])
        if snapshot:
            return entries, ((a[2], *stable_headers), *a[3:])
        return entries


def verify_success_update(before, after, number, attrs):
    """Check disk identity, geometry and every entry byte after the write."""
    geometry, count, entry_size, entries = before
    if not 1 <= number <= count:
        raise ValueError('partition number outside GPT')
    expected = bytearray(entries)
    offset = (number - 1) * entry_size + 48
    if struct.unpack_from('<Q', expected, offset)[0] != attrs:
        raise ValueError('partition attributes changed before verification')
    struct.pack_into('<Q', expected, offset, attrs | SUCCESS)
    if after != (geometry, count, entry_size, bytes(expected)):
        raise ValueError('GPT readback differs from expected success-bit update')


def mark_success(disk, sector, size, entries, before, number, attrs):
    """Hold a cooperative disk lock across the final recheck and write."""
    with open(disk, 'rb', buffering=0) as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        locked_entries, locked = read_gpt(disk, sector, size, snapshot=True)
        if locked_entries != entries or locked != before:
            raise ValueError('GPT changed after preflight; refusing to write')
        bits = ','.join(str(bit) for bit in range(64) if (attrs | SUCCESS) & (1 << bit))
        # We already hold the same advisory lock. A second sfdisk lock on a
        # separately opened fd would deadlock; cooperating writers still block.
        subprocess.run(['sfdisk', '--lock=no', '--no-tell-kernel', '--part-attrs',
                        str(disk), str(number), bits], check=True)
        os.sync()
        _, after = read_gpt(disk, sector, size, snapshot=True)
        verify_success_update(before, after, number, attrs)


def selected_slot(entries, lun):
    slots = []
    for suffix in ('a', 'b'):
        if 'boot_' + suffix not in entries:
            raise ValueError('missing boot slot')
        _, attrs = entries['boot_' + suffix]
        if attrs & ACTIVE and attrs & PRIORITY:
            slots.append(suffix)
    if len(slots) != 1 or lun != {'a': 1, 'b': 2}[slots[0]]:
        raise ValueError('active GPT slot and UFS boot LUN do not agree')
    slot = slots[0]
    if entries['boot_' + slot][1] & UNBOOTABLE:
        raise ValueError('active slot is marked unbootable')
    return slot


def main():
    if sys.argv[1:] not in ([], ['--check']):
        raise ValueError('usage: duo2-boot-success [--check]')
    check_only = bool(sys.argv[1:])
    if os.geteuid() != 0:
        raise ValueError('must run as root')
    compat = Path('/sys/firmware/devicetree/base/compatible').read_bytes().split(b'\0')
    if b'microsoft,surface-duo2' not in compat:
        raise ValueError('not a Surface Duo 2')
    part_a = Path('/dev/disk/by-partlabel/boot_a').resolve(strict=True)
    part_b = Path('/dev/disk/by-partlabel/boot_b').resolve(strict=True)
    parent_a = command('lsblk', '-no', 'PKNAME', str(part_a))
    parent_b = command('lsblk', '-no', 'PKNAME', str(part_b))
    if not parent_a or parent_a != parent_b or '/' in parent_a:
        raise ValueError('boot partitions are not on the same disk')
    disk = '/dev/' + parent_a
    sector = int(command('blockdev', '--getss', disk))
    size = int(command('blockdev', '--getsize64', disk))
    if sector != 4096 or size % sector:
        raise ValueError('unexpected disk geometry')
    entries, before = read_gpt(disk, sector, size, snapshot=True)
    lun = int(Path('/sys/devices/platform/soc@0/1d84000.ufshc/attributes/boot_lun_enabled').read_text().strip(), 0)
    slot = selected_slot(entries, lun)
    if slot != 'a':
        raise ValueError('only the verified slot A installation is supported')
    number, attrs = entries['boot_' + slot]
    if int(command('lsblk', '-no', 'PARTN', str(part_a if slot == 'a' else part_b))) != number:
        raise ValueError('partition identity mismatch')
    # The stock HAL updates every present pair. Never silently omit another
    # listed partition whose success bit is clear: fail for manual review.
    table = ['xbl','xbl_config','sbl1','rpm','tz','aboot','abl','hyp','lksecapp','keymaster','cmnlib','cmnlib32','cmnlib64','pmic','apdp','devcfg','hosd','keystore','msadp','mdtp','mdtpsecapp','dsp','aop','qupfw','vbmeta','dtbo','imagefv','ImageFv','multiimgoem','multiimgqti','vm-bootsys','shrm','cpucp','system','vendor','odm','modem','bluetooth']
    for name in table:
        left = Path('/dev/disk/by-partlabel/' + name + '_a')
        right = Path('/dev/disk/by-partlabel/' + name + '_b')
        if left.exists() and right.exists():
            label = name + '_' + slot
            part = left.resolve() if slot == 'a' else right.resolve()
            disk_name = command('lsblk', '-no', 'PKNAME', str(part))
            device = '/dev/' + disk_name
            bs = int(command('blockdev', '--getss', device))
            length = int(command('blockdev', '--getsize64', device))
            other = read_gpt(device, bs, length)
            if label not in other or not (other[label][1] & SUCCESS):
                raise ValueError('another stock HAL partition requires review: ' + label)
    if attrs & SUCCESS:
        print('slot ' + slot + ' is already successful')
        return
    if check_only:
        print('would mark boot_' + slot + ' successful; no changes made')
        return
    # Write only after validating both copies, bootable slot and other HAL entries.
    mark_success(disk, sector, size, entries, before, number, attrs)
    print('marked boot_' + slot + ' successful; both GPT copies verified')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print('duo2-boot-success:', exc, file=sys.stderr)
        sys.exit(1)
