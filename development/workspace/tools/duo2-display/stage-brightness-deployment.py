#!/usr/bin/env python3
"""Stage a pinned local OCI image and migrate only its new /etc. No reboot.
Run on the Duo as root, with an inspected JSON plan. Actions: stage, migrate,
select. The booted deployment and shared user overrides remain intact.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys


def require(ok, why):
    if not ok:
        raise RuntimeError(why)


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def run(*args):
    print('+', *map(str, args), flush=True)
    return subprocess.run(list(map(str, args)), check=True)


def backup(src, dst):
    require(not dst.exists(), f'backup already exists: {dst}')
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    require(sha(src) == sha(dst), f'backup mismatch: {src}')


def migrate_etc(etc, overrides, base):
    """Verify inherited policy and back up the new deployment; no activation."""
    require(etc.is_dir() and not etc.is_symlink(), 'new deployment etc missing')
    wants = etc / 'systemd/system/multi-user.target.wants'
    input_targets = ('duo2-rust-input.target', 'surface-duo2-input.target')
    require(sum((wants / name).is_symlink() for name in input_targets) == 1,
            'expected exactly one enabled input provider')
    require((wants / 'duo2-lid.service').is_symlink(), 'lid policy not inherited')
    for marker in ('enable-experimental-input', 'enable-experimental-resume'):
        require((etc / 'surface-duo2' / marker).is_file(), 'input opt-in missing')
    require((etc / 'xdg/kcminputrc').is_file(), 'KWin input defaults missing')
    require((etc / 'systemd/system/display-manager.service').is_symlink(), 'display manager missing')
    require(os.readlink(etc / 'systemd/system/display-manager.service').endswith('/gdm.service'),
            'GDM not preserved')
    require(not (base / 'staged-etc-before.tar').exists(), 'migration already attempted')
    allowed = 'systemd/system/duo2-rust-touch.service.d/90-phosh-health-fix.conf'
    require(set(overrides) <= {allowed}, 'unexpected override retirement')
    for rel, digest in overrides.items():
        path = etc / rel
        require(path.is_file() and not path.is_symlink() and sha(path) == digest,
                'input override changed: ' + rel)
    require('MapToWorkspace=true' in (etc / 'xdg/kcminputrc').read_text(),
            'combined pen defaults missing')
    run('tar', '-C', etc, '-cf', base / 'staged-etc-before.tar', '.')
    for rel in overrides:
        (etc / rel).unlink()
    # The new image packages the tested health fix; use its vendor launcher.
    original = wants / 'surface-duo2-input.target'
    if original.is_symlink():
        original.unlink()
    rust = wants / 'duo2-rust-input.target'
    if not rust.is_symlink():
        rust.symlink_to('/usr/lib/systemd/system/duo2-rust-input.target')
    # Only the new deployment ignores the shared user's trial library.
    # The current deployment and its running GNOME session remain untouched.
    vendor = etc / 'systemd/user/org.gnome.Shell@user.service.d/zzz-duo2-brightness-vendor.conf'
    require(not vendor.exists(), 'vendor selection override already exists')
    vendor.parent.mkdir(parents=True, exist_ok=True)
    vendor.write_text('[Service]\nUnsetEnvironment=LD_LIBRARY_PATH\n')
    os.sync()


def main():
    require(len(sys.argv) == 3, 'usage: stage-brightness-deployment.py PLAN {stage|migrate|select}')
    plan = json.loads(Path(sys.argv[1]).read_text())
    action = sys.argv[2]
    require(action in ('stage', 'migrate', 'select'), 'unknown action')
    require(os.geteuid() == 0, 'root required')
    require(os.uname().release == '7.2.0-rc7-duo2-pb3', 'unexpected kernel')
    require(b'microsoft,surface-duo2\0' in Path('/proc/device-tree/compatible').read_bytes(), 'not Duo 2')
    old, new, retired = (plan[k] for k in ('old_digest', 'new_digest', 'retire_digest'))
    require(all(re.fullmatch('[0-9a-f]{128}', d) for d in (old, new, retired)), 'invalid digest')
    require(len({old, new, retired}) == 3, 'digests must differ')
    require('composefs=' + old in Path('/proc/cmdline').read_text().split(), 'unexpected booted root')
    base = Path(plan['base'])
    require(base.is_absolute() and base.is_relative_to('/var/lib/surface-duo2'), 'invalid staging path')
    entries = Path('/boot/loader/entries')
    uki_dir = Path('/boot/EFI/Linux/bootc')
    old_uki = uki_dir / f'bootc_composefs-{old}.efi'
    new_uki = uki_dir / f'bootc_composefs-{new}.efi'
    require(sha(old_uki) == plan['old_uki_sha256'], 'booted UKI changed')

    if action == 'stage':
        require(not (base / 'loader-before.tar').exists(), 'staging already attempted; inspect before retry')
        oci = base / 'oci'
        index = json.loads((oci / 'index.json').read_text())
        require(len(index['manifests']) == 1, 'ambiguous OCI image')
        require(index['manifests'][0]['digest'] == 'sha256:' + plan['manifest'], 'wrong OCI manifest')
        for blob in (oci / 'blobs/sha256').iterdir():
            require(blob.is_file() and not blob.is_symlink() and sha(blob) == blob.name, 'corrupt OCI blob')
        require(shutil.disk_usage(base).free > 5_000_000_000, 'insufficient root space')
        for name, digest in plan['protected_boot_files'].items():
            path = Path(name)
            require(path.is_relative_to('/boot') and '..' not in path.parts, 'invalid protected boot path')
            require(sha(path) == digest, f'protected boot file changed: {path}')
            backup(path, base / 'protected' / path.relative_to('/boot'))
        run('tar', '-C', '/boot', '-cf', base / 'loader-before.tar', 'loader')
        # A stable named rollback entry survives bootc slot renumbering.
        rollback = entries / plan['old_default']
        require(rollback.name == 'duo2-pre-brightness-rollback.conf', 'unexpected rollback name')
        require(not rollback.exists(), 'rollback entry already exists; inspect')
        old_entries = [p for p in entries.glob('*.conf') if old in p.read_text()]
        require(len(old_entries) == 1, 'current root entry ambiguous')
        rollback.write_text('\n'.join('title Pocketblue before brightness fix (Nov 13)'
                            if line.startswith('title ') else line
                            for line in old_entries[0].read_text().splitlines()) + '\n')
        # Mu may lose EFI variables: preserve a safe on-disk default during staging.
        cfg = Path('/boot/loader/loader.conf')
        lines = [line for line in cfg.read_text().splitlines()
                 if not line.strip().startswith('default ')]
        cfg.write_text('default ' + rollback.name + '\n' + '\n'.join(lines) + '\n')
        os.sync()
        retire_uki = uki_dir / f'bootc_composefs-{retired}.efi'
        require(sha(retire_uki) == plan['retire_uki_sha256'], 'inactive UKI changed')
        retire_entries = [p for p in entries.glob('*.conf') if retired in p.read_text()]
        require({p.name for p in retire_entries} == set(plan['retire_entries']), 'inactive entries differ')
        backup(retire_uki, base / 'retired' / retire_uki.name)
        for entry in retire_entries:
            backup(entry, base / 'retired' / entry.name)
        os.sync()
        for entry in retire_entries:
            entry.unlink()
        retire_uki.unlink()
        require(shutil.disk_usage('/boot').free > plan['uki_bytes'] + 20_000_000, 'insufficient ESP space')
        # bootc 1.16 cannot parse the custom rescue entries. Park them only for
        # the transaction, then restore them even if staging fails.
        parked = []
        try:
            for entry in sorted(entries.glob('*.conf')):
                if entry.name.startswith('bootc_'):
                    continue
                saved = base / 'parked' / entry.name
                backup(entry, saved)
                parked.append((entry, saved))
                entry.unlink()
            os.sync()
            run('bootc', 'switch', '--retain', '--transport', 'oci', str(oci) + ':candidate')
            run('bootc', 'composefs-finalize-staged')
            require(sha(new_uki) == plan['uki_sha256'], 'staged UKI mismatch')
        finally:
            for entry, saved in parked:
                shutil.copy2(saved, entry)
                require(sha(entry) == sha(saved), 'custom entry restoration failed')
            run('bootctl', 'set-default', plan['old_default'])
            os.sync()
        require(sha(old_uki) == plan['old_uki_sha256'], 'rollback UKI changed')
        for name, digest in plan['protected_boot_files'].items():
            require(sha(Path(name)) == digest, f'protected boot file changed during staging: {name}')
        (base / 'stage-complete').write_text(new + '\n')

    elif action == 'migrate':
        require((base / 'stage-complete').read_text().strip() == new, 'stage incomplete')
        etc = Path('/sysroot/state/deploy') / new / 'etc'
        require(etc.is_dir() and not etc.is_symlink(), 'new deployment etc missing')
        require(not (base / 'etc-migrated').exists(), 'migration already completed')
        options = subprocess.check_output(['findmnt', '-n', '-o', 'OPTIONS', '/sysroot'], text=True).strip().split(',')
        was_read_only = 'ro' in options
        if was_read_only:
            run('mount', '-o', 'remount,bind,rw', '/sysroot')
        try:
            migrate_etc(etc, plan['retire_overrides'], base)
        finally:
            os.sync()
            if was_read_only:
                run('mount', '-o', 'remount,bind,ro', '/sysroot')
        (base / 'etc-migrated').write_text(new + '\n')

    else:
        require((base / 'etc-migrated').read_text().strip() == new, 'migration incomplete')
        require(sha(new_uki) == plan['uki_sha256'], 'staged UKI mismatch')
        matches = [p for p in entries.glob('bootc_*.conf') if new in p.read_text()]
        require(len(matches) == 1, 'new boot entry missing or ambiguous')
        entry = matches[0]
        text = entry.read_text()
        require(sum(line.startswith('title ') for line in text.splitlines()) == 1, 'invalid new entry title')
        backup(entry, base / 'candidate-entry-before-label.conf')
        entry.write_text('\n'.join('title Pocketblue flicker-free brightness (Nov 13)'
                                  if line.startswith('title ') else line
                                  for line in text.splitlines()) + '\n')
        run('bootctl', 'set-default', entry.name)
        # Also set the file fallback; preserve timeout and all other settings.
        cfg = Path('/boot/loader/loader.conf')
        lines = [line for line in cfg.read_text().splitlines() if not line.strip().startswith('default ')]
        tmp = cfg.with_name('loader.conf.brightness-tmp')
        require(not tmp.exists(), 'stale loader temporary file')
        tmp.write_text('default ' + matches[0].name + '\n' + '\n'.join(lines) + '\n')
        os.replace(tmp, cfg)
        os.sync()
        print('BRIGHTNESS_SELECTED_NO_REBOOT', matches[0].name, flush=True)


if __name__ == '__main__':
    def interrupted(signum, frame):
        raise RuntimeError(f'staging interrupted by signal {signum}')
    for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        signal.signal(sig, interrupted)
    main()
