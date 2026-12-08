#!/usr/bin/env python3
"""Read-only checks for the permanent Duo 2 lid and resume packages."""
import json
from pathlib import Path
import subprocess


def output(*args):
    return subprocess.check_output(args, text=True).strip()


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def main():
    require(output('rpm', '-q', '--qf', '%{VERSION}-%{RELEASE}.%{ARCH}', 'glib2') ==
            '2.88.3-1.fc44.aarch64', 'baseline GLib version changed')
    # The pre-existing immutable image normalizes mtimes and regenerates the
    # ghost module cache. Still verify all real-file contents and permissions.
    subprocess.run(['rpm', '-V', '--nomtime', '--noghost', '--noconfig', 'glib2'], check=True)
    units = {}
    for unit in ('duo2-lid.service', 'ModemManager.service'):
        props = dict(line.split('=', 1) for line in output(
            'systemctl', 'show', unit, '-p', 'ActiveState', '-p', 'MainPID',
            '-p', 'NRestarts', '-p', 'FragmentPath', '-p', 'DropInPaths',
            '-p', 'ExecStart').splitlines())
        require(props['ActiveState'] == 'active', f'{unit} inactive')
        require(props['NRestarts'] == '0', f'{unit} restarted')
        require(props['FragmentPath'] == '/usr/lib/systemd/system/' + unit, 'local unit')
        require(all(p.startswith('/usr/lib/systemd/') for p in props['DropInPaths'].split()), 'local override')
        units[unit] = props
    require(output('systemctl', 'is-enabled', 'duo2-lid.service') == 'enabled', 'lid not enabled')
    require('/usr/libexec/duo2-lid --emit' in units['duo2-lid.service']['ExecStart'], 'wrong lid executable')
    require('/usr/bin/ModemManager --test-quick-suspend-resume' in units['ModemManager.service']['ExecStart'], 'quick resume missing')
    lid_nodes = [p.name for p in Path('/sys/class/input').glob('event*')
                 if (p / 'device/name').read_text().strip() == 'Surface Duo 2 Lid Switch']
    require(len(lid_nodes) == 1, 'lid input device missing or duplicated')
    shells = {}
    for pid in output('pgrep', '-x', 'gnome-shell').splitlines():
        env = (Path('/proc') / pid / 'environ').read_bytes().split(b'\0')
        overlay = [v.decode() for v in env if v.startswith(b'G_RESOURCE_OVERLAYS=')]
        require(overlay == ['G_RESOURCE_OVERLAYS=/org/gnome/shell/ui=/usr/share/surface-duo2/gnome-shell'], 'Shell has wrong overlay')
        shells[pid] = overlay
    require(not Path('/run/surface-duo2-input-sleep.json').exists(), 'input recovery still pending')
    print(json.dumps({'units': units, 'lid_nodes': lid_nodes, 'shell_overlays': shells,
                      'physical_lid_wake_check': 'pending'}, indent=2))


if __name__ == '__main__':
    main()
