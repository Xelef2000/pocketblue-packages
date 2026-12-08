#!/usr/bin/env python3
"""Read-only verification of a staged Phosh deployment; does not test Phosh."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    plan = json.loads(Path(sys.argv[1]).read_text())
    old, new = plan['old_digest'], plan['new_digest']
    base = Path(plan['base'])
    assert f'composefs={old}' in Path('/proc/cmdline').read_text().split(), 'running root changed'
    assert (base / 'stage-complete').read_text().strip() == new
    assert (base / 'etc-migrated').read_text().strip() == new
    uki = Path('/boot/EFI/Linux/bootc')
    assert sha(uki / f'bootc_composefs-{old}.efi') == plan['old_uki_sha256']
    assert sha(uki / f'bootc_composefs-{new}.efi') == plan['uki_sha256']
    for file, digest in plan['protected_boot_files'].items():
        assert sha(Path(file)) == digest, file
    entries = Path('/boot/loader/entries')
    for entry in entries.glob('*.conf'):
        for line in entry.read_text().splitlines():
            key, _, value = line.partition(' ')
            if key in ('uki', 'efi', 'linux', 'initrd', 'devicetree'):
                assert (Path('/boot') / value.lstrip('/')).is_file(), str(entry)
    defaults = [line.split()[1] for line in Path('/boot/loader/loader.conf').read_text().splitlines()
                if line.startswith('default ')]
    assert len(defaults) == 1 and new in (entries / defaults[0]).read_text()
    assert old in (entries / plan['old_default']).read_text()
    etc = Path('/sysroot/state/deploy') / new / 'etc'
    assert (etc / 'phosh/phoc.ini').is_file()
    assert (etc / 'systemd/system/display-manager.service').readlink() == Path('/usr/lib/systemd/system/gdm.service')
    for name in ('duo2-rust-input.target', 'surface-duo2-input.target', 'duo2-lid.service'):
        rel = Path('systemd/system/multi-user.target.wants') / name
        live, staged = Path('/etc') / rel, etc / rel
        assert live.is_symlink() == staged.is_symlink(), name
        if live.is_symlink():
            assert live.readlink() == staged.readlink(), name
    # Existing mapping must be preserved in the new /etc, including local overrides.
    live_rules = Path('/etc/udev/rules.d')
    if live_rules.is_dir():
        for src in live_rules.iterdir():
            dst = etc / 'udev/rules.d' / src.name
            if src.is_symlink():
                assert dst.is_symlink() and dst.readlink() == src.readlink(), str(src)
            elif src.is_file():
                assert sha(src) == sha(dst), str(src)
    assert subprocess.check_output(['systemctl', 'is-active', 'gdm'], text=True).strip() == 'active'
    print(json.dumps({'staged_root': new, 'running_root': old, 'default_entry': defaults[0],
                      'rollback_entry': plan['old_default'], 'gdm_pid': subprocess.check_output(
                          ['systemctl', 'show', 'gdm', '-p', 'MainPID', '--value'], text=True).strip(),
                      'boot_id': Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                      'phoc_config_sha256': sha(etc / 'phosh/phoc.ini'),
                      'rebooted': False, 'hardware_phosh_tested': False}, indent=2))


if __name__ == '__main__':
    main()
