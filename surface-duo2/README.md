# Surface Duo 2 package migration

Target: Fedora 44/aarch64, Pocketblue/bootc and the existing Project Mu firmware.
This is a work in progress, not a complete replacement for the working pmOS port.

## Baseline inventory

Read from the running phone on 2026-09-22:

| Component | Installed pmOS version | Fedora migration |
| --- | --- | --- |
| Kernel | linux-microsoft-surface-duo2 7.2_rc7-r69 | Reconstructed pb1 boots Fedora RAM diagnostic on hardware; binary RPM and bootc integration validation pending |
| Device integration | device-microsoft-surface-duo2 0.1-r55 | Text payload recovered in reference/device-r55; audio/pen descriptions packaged in hardware-config; pen-charging quick setting in pen-settings; service integration pending |
| Input | iptsd 3.1.0-r33 | Fedora RPM daemon delivers touch on both panels and pen events in pb1 RAM test; desktop mapping/precision/suspend pending |
| Sensor library | libssc 0.4.4-r60 | Five-patch candidate in common/libssc, COPR succeeded; r60 equivalence unverified |
| Sensor proxy | iio-sensor-proxy 3.9-r60 | Three-patch candidate COPR succeeded; r60 equivalence unverified |
| Hinge bridge | ssc-hinge-iio 0.1-r4 | Recovered r3 candidate COPR succeeded; r4 reconciliation pending |
| Compositor | mutter 999950.4-r8 | Audit custom output/input/brightness fixes against Fedora Mutter |
| Shell | gnome-shell 999950.4-r0 | Check Fedora compatibility with the compositor patch set |

The `*-systemd`, `*-udev` and schema APK subpackages can have different release
numbers. They should not be translated mechanically into RPM subpackages.

The local `pmaports-duo2-input-work` tree has the accepted input sources but stale
kernel/device APKBUILD source lists (r0/r10). The main pmaports worktree is on a
different branch and does not contain these device packages. Neither was edited.
Do not mistake old packaging files for the installed baseline. Local r69 kernel
and r55 device APK artifacts are available for reference, not binary repackaging.

## Build and deployment order

1. Validate the input RPM in COPR and recover the exact kernel/device source set.
2. Port libssc, sensor proxy and hinge packages; build shared dependencies first.
3. Package kernel modules, DTB and kernel under bootc's `/usr/lib/modules/$kver`
   layout. Add dracut support and verify Project Mu boot entry/DTB deployment.
4. Package audio UCM, input workers, display control, suspend/resume ordering,
   sensors, networking and pen charging. Audit service paths, Fedora package
   names, SELinux permissions and immutable-image filesystem constraints.
5. Audit compositor patches before deciding which Fedora desktop packages need
   rebuilding. Retain tiled displays and correct touch/pen mapping.
6. Integrate lawful firmware provisioning, build the image, inspect artifacts,
   and only then plan a reversible on-device test.

Known touch-edge precision and high suspended-drain issues remain unresolved;
changing distributions is not a fix for either issue.

No proprietary Android touch library or Microsoft firmware is included here.

## Current validation (2026-09-24)

The kernel candidate is now `7.2.0-rc7-duo2-pb3` (COPR build 11026248).
Its signed RPM passed a full bootc VM update/reboot with SELinux enforcing,
working SSH and firewalld's FedoraWorkstation rules, including inet FIB and
the NetBIOS connection-tracking helper. All 23 package regression tests pass.
The older inventory above describes the initial hardware baseline; pb3 has
not yet passed the full phone hardware regression suite. The kernel's hashed
source README retains its build-time validation status for reproducibility.

A private phone-specific image has also been assembled in the image fork.
Its firmware and authorized SSH key are external build inputs, not repository
contents. See that fork's `tests/README.duo2-phone-pb3.md` for deployment gates.

See [SENSORS.md](SENSORS.md) for candidate provenance, build order and the
service integration audit, including writable registry state on bootc.

See [kernel/README.md](kernel/README.md) for the user-authorized reconstruction
and its validation limits. Gated input and sensor integration RPMs also built
successfully; the Fedora aarch64 userspace smoke test passed. Subsequent native
pb1 tests also confirmed kernel boot, USB SSH and basic iptsd event delivery
before and after pen use, without mounting the installed pmOS partitions.
These narrow checks do not establish a usable Pocketblue desktop or complete
hardware support. Detailed evidence is in the parent workspace migration log.

## Plasma Mobile pen-charging quick setting

[pen-settings/](pen-settings/) packages a Plasma Mobile quick-settings card for
the wireless pen charger. It reads the regulator-output state through
`surface-duo2-pen-charger status` and toggles it through a sudoers rule limited
to that one helper. Build it with
`scripts/build-duo2-pen-settings-rpm`; install the resulting noarch RPM into
the Plasma Mobile image or transient `/usr` overlay.

## Plasma Mobile KWin fork

The Plasma Mobile trial still needs the kernel's standard `2x1` DRM tile group
presented as one logical monitor. Mutter already does that; KWin 6.8 does not.
[kwin/](kwin/) backports KDE KWin merge request `!1174` and adds rotation-aware
tile viewports, tiled touch mapping, tile configuration propagation and
non-primary tile hiding. The AArch64 RPM was built and hardware-tested in a
transient overlay on 2026-12-01; see `artifacts/duo2-kwin-tiled-20261201/`.

## Installation and development sources

See the [Pocketblue Duo 2 flashing guide](https://github.com/Xelef2000/pocketblue/blob/surface-duo2/devices/microsoft-surface-duo2/FLASHING.md)
for the fresh-device installation sequence and outstanding gates. Package
source publication does not publish a bootable system image.

The [development snapshot](../development/README.md) preserves the companion
workspace tools, Rust input sources, investigation notes and kernel/Project Mu
changes needed to continue the bring-up. Private images and firmware stay local.
