#!/usr/bin/env python3
"""Private, non-atomic read-only touch configuration snapshot for pinned Duo 2.

No ptrace, process suspension, input injection, or device-state writes.
Raw object bytes are evidence, not portable replay state or decoded fields.
"""
import argparse
import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess

LIBRARY = '/vendor/lib64/c1/libsurfacetouch_c1.so'
SHA256 = 'bd74deec006f9e20104585ebf5a44228c924593f38218c3e8718001ef4f3ad17'
SERVICE = 'vendor.surface.touchpen@1.3-service'
SERIAL = '0F01V80213900A'


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--serial', required=True, choices=[SERIAL])
    ap.add_argument('--transport', help='ADB transport selector, e.g. wireless host:port; hardware serial is still verified')
    ap.add_argument('--output', type=Path, required=True)
    args = ap.parse_args()
    if args.output.exists():
        ap.error('output exists')

    def remote(command):
        result = subprocess.run(['adb', '-s', args.transport or args.serial, 'exec-out', 'su', '-c', command],
                                capture_output=True, check=True, timeout=30)
        if result.stderr:
            raise RuntimeError(result.stderr.decode(errors='replace'))
        return result.stdout

    if remote('getprop ro.product.device').strip() != b'duo2':
        raise RuntimeError('Wrong device')
    if remote('getprop ro.serialno').decode().strip() != args.serial:
        raise RuntimeError('Hardware serial does not match requested Duo')
    if remote(f'sha256sum {LIBRARY}').decode().split()[0] != SHA256:
        raise RuntimeError('Unverified middleware')
    boot = remote('cat /proc/sys/kernel/random/boot_id').decode().strip()
    pid = remote(f'pidof {SERVICE}').decode().strip()
    if not pid.isdigit():
        raise RuntimeError('Expected one service process')
    maps = remote(f'cat /proc/{pid}/maps').decode().splitlines()
    mappings = [line.split() for line in maps]
    bases = [int(row[0].split('-')[0], 16) for row in mappings
             if row[-1] == LIBRARY and row[2] == '00000000']
    if len(bases) != 1:
        raise RuntimeError('Ambiguous library load base')
    base = bases[0]

    def read(address, size):
        if not 0 < size <= 41088 or not any(
                'r' in row[1] and int(row[0].split('-')[0], 16) <= address
                and address+size <= int(row[0].split('-')[1], 16) for row in mappings):
            raise RuntimeError('Read outside bounded readable mapping')
        data = remote(f'dd if=/proc/{pid}/mem bs=1 skip={address} count={size} status=none')
        if len(data) != size:
            raise RuntimeError('Short memory read')
        return data

    config_pointer = read(base+0xd1a200, 8)
    if struct.unpack('<Q', config_pointer)[0] != base+0xc59d94:
        raise RuntimeError('Unexpected selected configuration')
    config = read(base+0xc59d94, 41088)
    fields = {
        'posture_object': (0xd1a248, 96),
        'panel_alignment_object': (0xd28258, 184),
        'touch_instances_pointer': (0xd2e578, 8),
        'touch_instance_count': (0xd19889, 1),
        'project_instances_pointer': (0xd2e270, 8),
        'project_instance_count': (0xd2e268, 1),
    }
    first = {name: read(base+offset, size) for name, (offset, size) in fields.items()}
    second = {name: read(base+offset, size) for name, (offset, size) in fields.items()}
    if remote(f'pidof {SERVICE}').decode().strip() != pid or remote(
            'cat /proc/sys/kernel/random/boot_id').decode().strip() != boot:
        raise RuntimeError('Process or boot changed')
    if read(base+0xd1a200, 8) != config_pointer or read(base+0xc59d94, 41088) != config:
        raise RuntimeError('Configuration changed during snapshot')
    result = dict(scope='private non-atomic read-only state; not a portable fixture',
                  serial=args.serial, transport=args.transport or args.serial,
                  utc=datetime.now(timezone.utc).isoformat(), boot_id=boot,
                  pid=int(pid), load_base=base, library_sha256=SHA256,
                  config_sha256=hashlib.sha256(config).hexdigest(),
                  config_base64=base64.b64encode(config).decode(),
                  objects={name: dict(elf_address=fields[name][0], hex=data.hex(),
                                     second_hex=second[name].hex(), stable=data == second[name])
                           for name, data in first.items()})
    fd = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w') as stream:
        json.dump(result, stream, indent=2)
    print(json.dumps(dict(pid=int(pid), boot_id=boot, config_sha256=result['config_sha256'],
                          repeated_reads_stable={k: v == second[k] for k, v in first.items()})))


if __name__ == '__main__':
    main()
