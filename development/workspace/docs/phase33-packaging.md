# Phase 33 — Standard package deployment

## Build host

The current high-capacity build host is `tux@192.168.1.250`.  It uses
pmbootstrap 3.11.1 from `~/pmbootstrap/pmbootstrap.py`, the synchronized dirty
porting worktree at `~/pmaports`, and an isolated work directory at
`~/.local/var/pmbootstrap-duo2`.  The initialized configuration selects the
Surface Duo 2 mainline kernel, GNOME/systemd, the no-FDE development provider,
16 parallel jobs, and `Europe/Zurich`.

The first cold r35 compile populated roughly 1 GiB of x86_64 ccache before the
redundant build was stopped; the byte-identical warm-cache build from the
older host had already been installed and validated.  Sync the active local
pmaports worktree before each remote build so uncommitted porting changes are
not lost or silently replaced by the branch tip.

The first real incremental build, kernel r36 with a qcom-battmgr source patch,
completed successfully in 9m37s.  This validates the host, synchronized
worktree, cross-native toolchain, persistent cache, and APK output path.
With the cache fully populated, the follow-up r37 kernel completed in 2m40s.

## Kernel package upgrade validation

The on-device `linux-microsoft-surface-duo2` upgrade from `7.2_rc7-r34` to
`7.2_rc7-r35` validated the existing postmarketOS kernel deployment hooks.
The ESP is mounted persistently at `/boot` from `/dev/sda8` (vfat), and the
kernel APK owns `boot/vmlinuz`, the board DTB, and the matching
`/usr/lib/modules/7.2.0-rc7` tree.

Installing the r35 APK with `apk add --allow-untrusted` performed an ordinary
package upgrade and automatically ran:

1. the kmod trigger;
2. `postmarketos-mkinitfs`, including the Duo 2 module and firmware manifests;
3. `boot-deploy`, which installed `/boot/initramfs`, the board DTB,
   `EFI/BOOT/BOOTAA64.EFI`, and `loader/entries/pmos.conf`.

The phone then rebooted through Project Mu into kernel build
`#36-microsoft-surface-duo2`.  The installed package reports r35, and its new
RFCOMM and BNEP modules autoloaded from the matching module tree.  This proves
that a packaged kernel revision can update the kernel, DTB, initramfs, boot
entry, EFI boot manager, and modules without manually copying individual boot
artifacts.

The subsequent r35 -> r36 upgrade repeated the same package-manager path and
booted `#37-microsoft-surface-duo2`; it also preserved a complete r35 kernel,
DTB, and initramfs tuple as explicit recovery files before deployment.
The r36 -> r37 upgrade then repeated successfully and booted
`#38-microsoft-surface-duo2`.

Validated deployed hashes:

- `vmlinuz`: `c6474bac7387b2f707e43d4fcf6da112cc5bbe90637101ffe45a8bb56eef15c4`
- `sm8350-microsoft-surface-duo2.dtb`: `f9722db9c5184a333d78fdf2d38224234bb50f888c4bb194463c05d61dffeff4`
- `initramfs`: `d6b294cf003e0401a6308d1696622c6855c86476b60271121e8b27b58d78a59c`

Before the test, r34's kernel and DTB were retained on the ESP as
`vmlinuz.pre-r35` and `sm8350-microsoft-surface-duo2.dtb.pre-r35`.  Those files
are recovery artifacts, not yet an automatically maintained rollback entry.

## Still required

- publish packages through a repository and validate an actual repository-led
  `apk upgrade`;
- atomically retain and select a complete previous kernel/DTB/initramfs tuple;
- test interrupted upgrades, downgrade, removal, and rollback;
- validate initramfs regeneration after device and firmware package upgrades;
- make initial rootfs/ESP provisioning work through the normal pmbootstrap
  flashing interface.
