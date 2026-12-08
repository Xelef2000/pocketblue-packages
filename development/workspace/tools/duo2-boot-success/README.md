# Surface Duo 2 slot-A boot success

This directory retains the earlier helper that matches the live trial. The
separate packaged 0.1-5 candidate adds full GPT-header and entry-byte readback
checks; see `pocketblue-packages/surface-duo2/boot-success/README.md`. It has
not been installed on the Duo. Neither version has bootloader-level fastboot
confirmation, and both still use sfdisk, which can normalize the protective MBR.

This private device-specific service addresses the Qualcomm boot retry counter,
not systemd-boot's separate entry counting. After graphical.target and three
minutes from boot, it validates the Duo 2 compatible string, both GPT copies
and checksums, the unique active boot slot and matching UFS boot LUN, and the
other existing A/B partition pairs in the stock Duo 2 boot HAL's compiled list.
It currently permits only the confirmed Linux installation in slot A. If any
check fails, it logs the reason and retries after a minute. The marker requires
Python 3, util-linux `sfdisk`, `lsblk` and `blockdev`.

The booted slot is inferred from the active GPT attribute plus UFS boot LUN;
Linux does not receive an authoritative Android slot suffix. This guard is
specific to the current installation and does not validate slot B or arbitrary
boot arrangements. Do not deploy on another device without re-establishing its
boot flow. No success is marked while the other stock-HAL-listed partition
pairs lack their success bit. The code preserves their contents and flags.

On 2026-11-30, fastboot identified current slot A, then slot A booted Linux.
The one-shot service set the GPT boot_a success bit; both GPT copies passed
checksum and matching-entry verification, and a second run was idempotent. The
timer was enabled in mutable `/etc` and the helper installed under `/usr/local`.
The independently captured before/after GPT sectors are in the private
`artifacts/boot-success-20261130` directory. Util-linux `sfdisk` also normalized
the protective MBR's CHS/start geometry and protective length from 0xffffffff
to the actual disk length; GPT partition entries changed only for boot_a's
success bit. The original full sectors are backed up. No restoration was
attempted and no reboot was performed. A later fastboot read of
`slot-successful:a` and a normal reboot still need to verify bootloader behavior.

Tests: `python3 -m unittest discover -s tools/duo2-boot-success -p 'test*.py'`.
These test a disposable 4 KiB-sector GPT and refusal cases; they do not establish
firmware behavior after reboot. The service is also packaged under
`pocketblue-packages/surface-duo2/boot-success` and included in a private image
candidate. The package uses `/usr/libexec`; the running device still uses the
earlier `/usr/local` trial and local unit files. Do not install both unit sets
without deliberately migrating those overrides. Neither implementation has
been verified by a subsequent fastboot read or physical reboot.
