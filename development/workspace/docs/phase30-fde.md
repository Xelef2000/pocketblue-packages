# Surface Duo 2 full-disk-encryption input

The Duo 2 controller exposes raw Microsoft D6 heat maps rather than ordinary
multitouch contacts. `unl0kr` therefore cannot use the physical HID device
directly. The same IPTSD pipelines used by the installed system must run in the
initramfs before `fde-unlock` starts the graphical unlocker.

## Packaging

`device-microsoft-surface-duo2` r49 provides an automatically installed
`device-microsoft-surface-duo2-fde` subpackage. Alpine installs it only when the
matching device package and `unl0kr` are both present, so an unencrypted image
does not carry IPTSD in its initramfs.

The subpackage contributes:

- an initramfs-extra file manifest containing IPTSD, the Duo 2 configuration,
  the two-panel libinput rule, and the display-topology query helper;
- a `hooks-extra` script, run after initramfs udev setup and before root unlock,
  which discovers the Microsoft D6 hidraw endpoint and starts left and right
  touch-only workers (r49 initially assumed `/dev/hidraw0`);
- a `hooks-cleanup` script which stops those workers before `switch_root`.

The hook is conditional on `unl0kr` being present and fails open if D6 does not
enumerate, preserving the USB-keyboard recovery path.

## Build-time validation

On 2026-09-01, a clean console rootfs generated with:

```sh
pmbootstrap -y install --fde --no-image --password pmos
```

automatically installed `unl0kr`, `iptsd`, and
`device-microsoft-surface-duo2-fde`. Inspection of `/boot/initramfs` confirmed
the unlocker, both runtime hooks, IPTSD configuration, udev mapping, topology
helper, and every direct IPTSD shared-library dependency. Repeating the build
without `--fde` omitted the FDE subpackage and produced zero early-touch
entries.

## Remaining device validation

Remaining encrypted-boot and reinstall validation moved to Phase 33 at the
user's request on September 11. Keep the development root unencrypted.
The successful standalone touch/keyboard checks remain Phase 30 results.

### September 11 preparation (not yet boot-validated)

Device r58 source hardens the hooks: discover the SPI Microsoft
`001C:0000045E:00000C1D` endpoint instead of assuming hidraw0, retain root-only
startup logs, avoid duplicate workers, wait boundedly for both input devices,
and retain the keyboard path on failure. PID records include process start
times; cleanup checks ownership and waits boundedly for shutdown. Logs remain
under `/run/surface-duo2-initramfs-touch` for diagnosis, not password capture.
The package revision and checksums are updated, but r58 is not built/installed.

`python3 scripts/test-duo2-initramfs-touch.py` passes five isolated tests:
missing unlocker, missing D6, D6 at hidraw7 plus idempotence/cleanup, invalid or
reused PIDs, and failed worker startup. These are shell-hook tests, not a claim
that initramfs unlock already works on hardware.

The running system has postmarketos-base-nofde; a simulated unl0kr install
correctly reports the provider conflict. Do not change that provider merely
for testing. A repository-fetched unl0kr 3.5.1 binary is extracted under
`/var/tmp/duo2-unl0kr.JpabjN`, resolves all shared libraries, and reports its
version successfully without package installation.

`artifacts/phase30-unl0kr-input-test.sh` is staged there. It
temporarily stops GDM and normal IPTSD workers, runs the real early-input
hooks and a 180-second framebuffer unlocker UI, then cleans up and restarts
the normal services. Entered text is discarded; no cryptsetup invocation or
partition write occurs. The combined fb0 is currently 2688x1892. This backend
choice matters: buffybox's DRM backend selects a connector directly, whereas
the framebuffer already spans both tiles. Test display/input before preparing
a separate recoverable boot entry. Warn the user to save work before stopping
GDM, and wait for explicit readiness before launching the interactive test.

First live UI attempt (September 11) started both early IPTSD workers and
unl0kr, but the user saw only the missing-default-config warnings, no UI.
It timed out and restored GDM and all three normal IPTSD workers. The source
treats missing default config files as nonfatal; the explicit override existed.
The retry enabled the already-supported `fbdev_force_refresh` quirk and
verbose diagnostics. The user confirmed the test worked. Logs show both D6
touchscreens were discovered; the test exited successfully after 26 seconds,
GDM and all three normal IPTSD services returned active, and D6 remained ready.
The initial retry preflight refused a leftover log directory; those logs were
archived before restarting. No cryptsetup or disk operation was performed.

Device r58 now includes an FDE-only `/etc/unl0kr.conf.d/50-surface-duo2.conf`
selecting fbdev and force-refresh. The standard unl0kr initramfs manifest
already includes this configuration directory. Do not copy test settings
such as unobscured text, verbose logging, or the three-minute timeout into
the production configuration. Package build and actual encrypted boot remain
pending; this successful live-system UI test alone does not complete FDE.

Build attempts on the idle tux server failed before compilation: refreshed
repository metadata cannot resolve the unchanged `pd-mapper` dependency.
pmbootstrap 3.9 also performs that dependency lookup with `--ignore-depends`.
No dependency was removed, no r58 APK was produced, and the running phone's
packages/boot files remain unchanged. The four changed package files were
copied only after confirming the server baseline matched. Five hook tests and
the live forced-refresh touch test pass independently of that build blocker.

### USB keyboard fallback: live-system UI passed

On September 11 the user connected a Microsoft Nano Transceiver v2.0 USB
keyboard and reported successful input/submission. The retry ran from
13:26:23 to 13:27:45 and exited successfully, before the 180-second timeout.
Normal GDM and all three IPTSD workers returned active and D6 was ready.
During the test IPTSD was stopped, and unl0kr explicitly disabled touchscreen
and pointer input. Its diagnostics recognized the USB keyboard and ignored
the raw D6 touch endpoints, so this was a keyboard-only fallback check.
Entered text was discarded; no encrypted volume was opened.

The initial preflight was too strict about udev's ID_BUS, which is incorrectly
`platform` for this receiver. The corrected test checks kernel BUS_USB=0003
plus ID_INPUT_KEYBOARD=1; the sysfs path confirms the xHCI USB receiver.
No production udev rule was changed. Test scripts are
`artifacts/phase30-unl0kr-keyboard-test.sh` and its matching `.conf`.

The current development root is unencrypted. Before declaring FDE functional,
flash a generated LUKS root together with its matching initramfs and verify:

1. left-panel touch enters the passphrase accurately;
2. right-panel touch enters the passphrase accurately;
3. a USB keyboard can unlock when D6/IPTSD is unavailable;
4. failed passphrases retry without accumulating duplicate IPTSD workers;
5. successful unlock stops the initramfs workers and the normal three systemd
   IPTSD instances start after `switch_root`.

Project Mu's on-screen keyboard cannot be reused here because UEFI boot
services have already ended.
