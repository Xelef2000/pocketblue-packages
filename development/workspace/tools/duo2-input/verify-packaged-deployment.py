#!/usr/bin/env python3
"""Read-only checks after booting the pinned packaged input deployment."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def output(*args):
    return subprocess.check_output(args, text=True).strip()


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def main():
    plan = json.loads(Path(sys.argv[1]).read_text())
    require('composefs=' + plan['new_digest'] in Path('/proc/cmdline').read_text().split(), 'wrong booted root')
    require(output('getenforce') == 'Enforcing', 'SELinux not enforcing')
    versions = {}
    for name, expected in plan['packages'].items():
        actual = output('rpm', '-q', '--qf', '%{VERSION}-%{RELEASE}.%{ARCH}', name)
        require(actual == expected, f'wrong package {name}: {actual}')
        versions[name] = actual
        verify = subprocess.run(['rpm', '-V', '--noconfig', name], text=True, capture_output=True)
        require(verify.returncode == 0, f'package payload differs: {name}: {verify.stdout} {verify.stderr}')
    services = {}
    for role in ('pen', 'touch'):
        unit = f'duo2-rust-{role}.service'
        properties = dict(line.split('=', 1) for line in output(
            'systemctl', 'show', unit, '-p', 'MainPID', '-p', 'NRestarts',
            '-p', 'ActiveState', '-p', 'FragmentPath', '-p', 'DropInPaths').splitlines())
        require(properties['ActiveState'] == 'active', f'{unit} inactive')
        require(properties['NRestarts'] == '0', f'{unit} restarted')
        require(properties['FragmentPath'] == '/usr/lib/systemd/system/' + unit, f'{unit} uses a local unit')
        require(all(p.startswith('/usr/lib/systemd/') for p in properties['DropInPaths'].split()),
                f'{unit} has local overrides')
        executable = Path('/proc') / properties['MainPID'] / 'exe'
        require(str(executable.readlink()) == f'/usr/libexec/duo2-rust-input/{role}-daemon', f'{unit} uses local executable')
        with executable.open('rb') as f:
            require(hashlib.file_digest(f, 'sha256').hexdigest() == plan['binaries'][role], f'{unit} binary mismatch')
        services[role] = properties
    require(output('systemctl', 'is-active', 'duo2-rust-input.target') == 'active', 'Rust target inactive')
    require(output('systemctl', 'is-enabled', 'duo2-rust-input.target') == 'enabled', 'Rust target not enabled')
    for role in ('left', 'right', 'pen'):
        state = output('systemctl', 'show', f'iptsd-duo2@{role}.service', '-p', 'ActiveState', '--value')
        require(state in ('inactive', 'failed'), f'original {role} worker competes')
    require(not Path('/etc/libwacom/surface-duo2.tablet').exists(), 'local libwacom profile still shadows package')
    for unit, prop in (('systemd-suspend.service', 'ExecStartPre'),
                       ('surface-duo2-input-resume.service', 'ExecStart')):
        command = output('systemctl', 'show', unit, '-p', prop, '--value')
        require('/usr/libexec/surface-duo2-input-sleep' in command
                and '/usr/local/libexec/duo2-rust-input/input-sleep' not in command,
                f'{unit} does not use the packaged sleep helper')
    shells = {}
    for pid in output('pgrep', '-x', 'gnome-shell').splitlines():
        mappings = [line for line in (Path('/proc') / pid / 'maps').read_text().splitlines() if '/libmutter-18.so' in line]
        require(mappings and all('/usr/lib64/libmutter-18.so' in line for line in mappings), 'GNOME uses non-vendor Mutter')
        shells[pid] = sorted({line.split()[-1] for line in mappings})
    nodes = [p for p in Path('/sys/class/hidraw').glob('hidraw*')
             if 'HID_ID=001C:0000045E:00000C1D' in (p / 'device/uevent').read_text()]
    require(len(nodes) == 1, 'D6 device missing or ambiguous')
    touch_check = json.loads(output('/usr/libexec/duo2-rust-input/touch-daemon',
        '/dev/' + nodes[0].name, '/var/lib/duo2-rust-input/touch', '--check', '10'))
    require(touch_check == {'event': 'validated', 'emit': False, 'controller_writes': False}, 'touch preflight failed')
    print(json.dumps({'boot_id': Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
        'composefs': plan['new_digest'], 'packages': versions, 'services': services,
        'shell_mutter_mappings': shells, 'touch_check': touch_check,
        'failed_units': output('systemctl', '--failed', '--no-legend'),
        'physical_input_check': 'pending'}, indent=2))


if __name__ == '__main__':
    main()
