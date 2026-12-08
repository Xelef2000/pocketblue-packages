# Pocketblue migration

## Current Pocketblue validation TODOs (2026-09-26)

- [ ] Suspend/resume: recover D6 input, sensor subscriptions and modem discovery
  reliably; keep sleep blocked during development, release only for agreed tests.
- [ ] On-device pen charging: enabled sysfs state is insufficient; LED remained
  dark while external cradle charging restored pen input. Verify actual charging.
- [x] Bluetooth: Fairbuds XL pairing, AAC audio, reconnect and post-suspend
  playback verified November 12–13; marked complete at user request.
- [ ] Bluetooth boot integration: persist factory-address provisioning and verify
  controller startup after reboot (runtime provisioning is currently required).
- [x] GNOME low-brightness flicker: packaged hybrid dimming restored with a
  physical floor of 640 on both panels. Minimum brightness and slider transitions
  passed; both panels confirmed flicker-free after reboot on November 13.
  Plasma/KWin dimming and rotation/wake validation remain separate follow-ups.
- [ ] GNOME input/OSK regression: touch event delivery was intact during Shell
  keyboard errors; GDM restart restored normal touch. User now confirms keyboard
  behaves normally too. Underlying trigger/reliability remains unproven.

Build server unavailable as of Sept 26; use the local Sept 25 source snapshot.
Do not contact or schedule builds on it until availability is confirmed again.

## Repository setup (2026-09-22)

Touch edge-precision investigation is paused at the user's request. The existing
pmOS installation and the porting research remain unchanged.

Forks:

- Image: https://github.com/Xelef2000/pocketblue (`../pocketblue`, branch `main`)
- Packages: https://github.com/Xelef2000/pocketblue-packages
  (`../pocketblue-packages`, branch `main`)

New COPR projects, created and read back successfully:

| Project | Purpose | Build target |
| --- | --- | --- |
| [xelef2000/pocketblue-common](https://copr.fedorainfracloud.org/coprs/xelef2000/pocketblue-common/) | Shared fork packages | fedora-44-aarch64 |
| [xelef2000/pocketblue-surface-duo2](https://copr.fedorainfracloud.org/coprs/xelef2000/pocketblue-surface-duo2/) | Device-specific packages | fedora-44-aarch64 |

The device project has the common project's repository configured as a build
dependency. Fedora 44 matches the image fork's current default. Automatic Fedora
branching and build-time network access are disabled. Existing Azurefin projects
were not changed.

These projects are currently empty: no package definitions, builds, or automatic
GitHub build triggers were registered. The image fork still uses its original
repository configuration; it has not been redirected to empty repositories.
No credentials are stored in this document or either fork.

## Next steps

- Inventory the existing Duo 2 patches, services, and package dependencies;
  translate them into RPM packaging without losing the working pmOS baseline.
- Register reviewed package sources from the package fork and build shared
  dependencies before device packages.
- Check redistribution rights and COPR eligibility before including proprietary
  touch libraries or device firmware; repository creation does not authorize
  uploading those blobs.
- Add a Surface Duo 2 image target using Project Mu and the new repositories once
  packages are available. Do not repoint unrelated device targets.
- Validate the resulting image and retain a recovery path before flashing.

## First migration slice (2026-09-22)

Both forks now have local `surface-duo2` branches (changes not committed/pushed).
The running phone was inventoried read-only and remains on pmOS.

- `pocketblue-packages/surface-duo2/README.md` records the installed baseline and
  migration order, including stale local kernel/device source-list warnings.
- `surface-duo2/iptsd` contains the accepted iptsd r33 source set, Fedora spec and
  original SHA512 manifest. All 35 source checksums and RPM `%prep` pass locally.
- `scripts/build-duo2-iptsd-srpm` builds the source RPM without root or pmbootstrap.
- COPR build 11020013 submits the checksum-verified source RPM to the device
  project. Build 11020002 was canceled and superseded before compilation after
  restoring a trailing patch-context line and adding source checksum enforcement.
  No successful aarch64 compilation is claimed yet.
- `pocketblue/devices/microsoft-surface-duo2` is a guarded, local-only image
  scaffold. It checks prerequisite RPM availability, then refuses to build/export
  an image until kernel/firmware/Project Mu deployment is validated. Existing
  devices, release workflows and upstream shared-repository configuration are
  unchanged. There is no Duo 2 flash script.

The local build server at 192.168.1.250 was unreachable. No server job was started.

## Source recovery audit (2026-09-22)

The next pass checked both build servers (`tux@192.168.1.250` and
`felix@cool-pi`); both SSH connections timed out. No build was started.
The preserved native chroot contains a kernel r28 recipe, and the aarch64
buildroot contains a device r45 recipe. Neither is the installed r69/r55 source
baseline. The saved running-kernel config is dated August 19, so it must not be
assumed to represent r69 either.

A second, uncommitted migration exists at
`/home/felix/Documents/Projects/PocketBlue/blue-testing-packages`, with kernel,
device, input, sensor and desktop RPM recipes. It was inspected read-only and
left untouched. Its reference kernel/device recipes are r0/r10 from commit
`7d6268b176`, and its kernel spec enables only four patches. This is useful
packaging work, but not evidence of equivalence to the running r69 kernel.
Resolve which migration workspace is authoritative before maintaining two
separate sets of recipes.

The r69 APK remains available and its documented SHA256 is
`baacb158bb6f2698725498edd6bfd07eba2cfae729309ca43c4ff685ce6503b9`.
Its metadata says `commit = -dirty`; it cannot identify the full source state.
Several later patches are preserved locally, but appending every patch would
not prove the intended series or configuration. Do not publish an alleged r69
RPM until the matching source list/configuration has been recovered or a
reconstruction has been explicitly identified and tested as a new candidate.

COPR input build 11020013 was still `importing`, with its aarch64 job waiting,
at this audit. No successful compilation is claimed.

## Offline continuation (2026-09-22)

The user confirmed that the DUOLlinux forks are authoritative. The separate
PocketBlue workspace is read-only reference material. Home build servers are
unavailable while the user is away; do not keep polling them.

Recovered all 37 text payload files of the saved r55 device APK and recorded
their SHA256 hashes, original modes and six symlink targets under
`pocketblue-packages/surface-duo2/reference/device-r55`. Every recovered file
matches its archive hash. This recovers installed scripts/configuration, not
the packaging recipe or later runtime overrides.

`surface-duo2-hardware-config-0.1-55.fc44.noarch.rpm` builds locally and passes
its `%check` file/symlink tests. It contains the unmodified audio UCM and combined
pen description; it is not the complete support metapackage. Local output:
`/tmp/duo2-hardware-rpm.LSWmNS/RPMS/noarch/` (temporary build storage).
Its SRPM was submitted as COPR build 11020101. No phone changes were made.

Offline tests live at `pocketblue-packages/tests/test_duo2_sources.py`.
Kernel r69 source provenance remains unresolved; userspace packaging can proceed
independently. The image build/export guards remain in place.

## Sensor packaging (2026-09-22)

COPR builds 11020013 (iptsd) and 11020101 (hardware configuration) succeeded for
Fedora 44/aarch64. This verifies packaging/compilation, not phone functionality.

Prepared sensor migration candidates in the authoritative fork:

- `common/libssc`: upstream 0.4.4 plus five locally recovered patches, including
  the opt-in ambient_light_oc endpoint support. Fedora release 2. Submitted as
  COPR build 11020185 to pocketblue-common.
- `surface-duo2/iio-sensor-proxy`: a separate replacement RPM using upstream 3.9
  and three recovered discovery/resume patches. It does not change the fork's
  existing common proxy recipe.
- `surface-duo2/ssc-hinge-iio`: recovered r3 bridge C source and service. This
  does not claim to reproduce the installed r4 binary.

All three source RPMs were prepared locally. The reproducible helper
`scripts/build-duo2-sensor-srpm` was tested for all three, including fresh upstream
downloads and checksum validation. Four offline provenance tests pass. Proxy
and hinge binary builds must wait for the fork's libssc-devel 0.4.4-2 repository
publication. Prepared SRPMs are under `/tmp/duo2-sensor-rpm.Qvs22M/SRPMS/` (proxy)
and `/tmp/duo2-sensor-rpm.czy8zc/SRPMS/` (hinge), or regenerate with the helper.

The service audit is in `pocketblue-packages/surface-duo2/SENSORS.md`. Upstream
hexagonrpc 0.5.0 supports the required CLI flags, but custom registry/pre-arm
compatibility remains unverified. The recovered registry-write code expects
writable storage beneath the device directory: the pmOS `/usr/share/qcom/...`
layout must be adapted for bootc's read-only `/usr` before enabling sensors.
No services were enabled and no phone files were changed.

## Writable sensor registry (2026-09-22)

Library COPR build 11020185 succeeded. Submitted dependent device-project builds
11020464 (iio-sensor-proxy-surface-duo2) and 11020465 (ssc-hinge-iio).

Added `surface-duo2/sensor-state` in the package fork. It initializes a writable
copy of the provisioned sensors tree under `/var/lib/surface-duo2` on first use,
using a lock and same-filesystem staging/rename. Subsequent runs preserve valid
state. Missing seeds, symlinks, special files and incomplete state fail rather
than resetting calibration. Seed contents are not bundled.

Seven tests pass, also as the RPM's `%check`; local noarch binary and source
packages build under `/tmp/duo2-sensor-state-rpm.ONJdni/`. The preparation unit
is not enabled. The private bind-mount drop-in for the future SLPI daemon is
documentation only until daemon compatibility, SELinux, mounts and device
behavior are validated. Global `/usr` mounts and the phone were not modified.

## FastRPC and gated integration (2026-09-22)

COPR proxy 11020464, hinge 11020465 and sensor-state 11020473 succeeded.
Imported the compatible upstream-v0.4.0 + PR21 + five-patch FastRPC source set
from the reference workspace into `surface-duo2/hexagonrpcd`, changing package
names to `*-surface-duo2`. The SHA256-pinned download/helper and zero-fuzz RPM
patch preparation passed. Submitted daemon build 11020485.

Added `surface-duo2/sensors`: a locally built noarch RPM connecting the writable
registry, SLPI, proxy and hinge. All three sensor entry units assert an explicit
administrator-created test marker, which the package does not supply. Remoteproc
start/cleanup both verify the exact Device Tree compatible string. The udev
matrix is now platform-scoped and passes `udevadm verify`. The package is not
part of the guarded image target and no phone installation took place.

Local integration binary/SRPM outputs: `/tmp/duo2-sensors-rpm.qLoe00/`.
The integration candidate was submitted to COPR separately. Generic listener
preset policy, firmware provisioning, SELinux, hardware startup and suspend
remain validation requirements, not completed functionality.

## Userspace integration and kernel readiness audit (2026-09-22)

All eight preceding COPR builds succeeded, including FastRPC 11020485 and
sensor integration 11020491. A Fedora 44/aarch64 container installed the custom
input, hardware configuration and sensor stack together from the two fork COPRs.
The dynamic loader resolved iptsd, hexagonrpcd, ssc-hinge-iio and iio-sensor-proxy.
`systemd-analyze verify` passed for the four sensor units. Reproduction commands
are in `pocketblue/tests/README.duo2.md`. This is not a bootable phone image.

Added a separate gated input integration package: three D6 workers, exact
vendor/product discovery instead of hidraw numbering, and exclusion of the
generic D6 worker. It neither enables itself nor supplies desktop mappings or
suspend hooks. Local binary/SRPM build and all 14 repository tests passed.
Input integration COPR build 11020521 succeeded for Fedora 44/aarch64.
The local input RPM also installed successfully in the aarch64 Fedora container;
the target and all three worker units passed `systemd-analyze verify`, with the
opt-in marker absent.

Recovered the full configuration from the saved r69 kernel binary into
`pocketblue-packages/surface-duo2/reference/kernel-r69.config`; provenance and
findings are in `reference/KERNEL.md`. The kernel lacks SELinux support. The
local packaged source patches and dirty source tree contain different subsets
of the later fixes, so neither is a verified r69 rebuild baseline. A patch
application trial in a temporary directory stops at patch 0020's IPCC context.
Original kernel sources, the reference workspace, and the phone were untouched.

Phone testing is not ready: recover the authoritative kernel source/recipe
from the unavailable home builder, or deliberately reconstruct and validate a
new candidate. Firmware provisioning, Fedora runtime/SELinux integration,
compositor mapping, dracut and the safe Project Mu image layout still need
completion. No source publication, phone installation or flashing took place.

## Local kernel reconstruction, candidate pb1 (2026-09-22)

The user explicitly selected local reconstruction instead of waiting for the
home builder. Created `surface-duo2/kernel` in the authoritative package fork.
This is a new candidate, not a source-equivalence claim for r69.

- Upstream remains `2f1baf1fc8929e6c48370be543ad028ac7ad4131`.
- Captured the local hardware baseline without modifying its source tree or
  including its output directories. Reconciled later patches 0009, 0014–0024,
  0026 and 0027. Diagnostic 0025 (Wi-Fi disabled) is excluded.
- Recovered the missing 0006 pen-charger DT nodes and removed the extra D6
  wakeup-source flag. **Sorted decompiled candidate and saved r69 DTBs now
  match exactly.** This verifies device-tree contents, not driver equivalence.
- Consolidated source patch applies with zero fuzz. The first clean replay
  matched the reconstruction tree; final RPM preparation repeats that check
  after the DT corrections.
- Seed config is extracted r69 plus an explicit Fedora fragment: SELinux,
  audit/network prerequisites, LSM selection, OverlayFS/EROFS/verity. Distinct
  kernel release `7.2.0-rc7-duo2-pb1`; no changes to the phone.
- Added the source-built external hinge bridge, versioned-payload-only RPM
  recipe, checksum manifest, rootless SRPM helper and four regression tests.
  All 18 package-repository tests passed before the final DT adjustment.

Local build is under `artifacts/pocketblue-kernel-candidate/`, GCC 16 cross
compiler with six jobs. DTB, SELinux and the modified audio code have compiled;
the full Image/modules build is still running at this checkpoint. No package
or boot entry has been installed and no home build server was contacted.

Final SRPM is retained at
`artifacts/pocketblue-kernel-candidate/rpm/SRPMS/kernel-surface-duo2-7.2~rc7-1.fc44.src.rpm`
(moved from temporary storage after validation).
Its `%prep` passes with zero fuzz after the DT corrections. All 67 affected
source files match the local reconstruction byte-for-byte. All 18 repository
tests pass again. `kernel/local-gcc-config.diff.txt` records the effective config
delta: GCC rather than Clang removes kernel BTI/compat-vDSO options in this
toolchain; dm-verity resolves to a module because device-mapper is modular.
The explicit SELinux LSM selection and required filesystem support survive
`olddefconfig`. These are candidate differences, not r69 equivalence claims.

Added local helpers `scripts/check-duo2-kernel-build` and
`scripts/stage-duo2-kernel-build` in the package fork. The latter builds the
matching external hinge module, refuses to overwrite an existing destination,
installs versioned kernel/DTB/modules in a temporary local tree and checks
depmod diagnostics before finalizing it. It does not install a distro, create
an initramfs or change any bootloader configuration.

### pb1 local build result

The complete six-job GCC build finished successfully (Image, 1,533 in-tree
modules and board DTB). Rebuilt the corrected DTB through Kbuild; sorted
decompilation still matches r69 exactly. The config/artifact checker passed.
The external hinge module compiled and its vermagic matches
`7.2.0-rc7-duo2-pb1`. The staging helper completed successfully; depmod produced
no diagnostics. There are 1,534 modules in the final local payload.

Outputs:

- Versioned local payload: `artifacts/pocketblue-kernel-candidate/payload/`.
- Image/DTB/modules: `payload/usr/lib/modules/7.2.0-rc7-duo2-pb1/` beneath it.
- Source RPM: `artifacts/pocketblue-kernel-candidate/rpm/SRPMS/kernel-surface-duo2-7.2~rc7-1.fc44.src.rpm`.
- Matching external module build: `artifacts/pocketblue-kernel-candidate/.duo2-hinge.27KxHy/`.

Observed inherited nonfatal warnings: unused `dsi_error`, unused
`spi_hid_bus_input_report`, and unused SPI-HID `err0` label. No cleanup changes
were mixed into the reconstruction to silence them.

This closes local reconstruction/build validation, not hardware validation or
the whole Pocketblue migration. A binary RPM build in Fedora remains untested;
only source RPM preparation and the directly cross-built payload are validated.
Next: matching initramfs, firmware provisioning and a non-default Project Mu
test entry with the working pmOS entry retained. No phone changes, flashing,
COPR kernel submission or source push occurred in this reconstruction turn.

The staged payload is also archived as
`artifacts/pocketblue-kernel-candidate/duo2-pb1-kernel-payload.tar.zst` (42 MiB).
Zstd integrity, all 1,534 module vermagic strings, the final config/DTB check
and all 18 repository tests pass. Artifact hashes and validation limits are
recorded in `artifacts/pocketblue-kernel-candidate/VALIDATION.md`.

### pb1 Fedora RAM diagnostic prepared locally

Built `localhost/duo2-initramfs-builder:44` with Fedora/aarch64 dracut and
OpenSSH. Added the opt-in `91duo2-rescue` dracut module and a separate proposed
systemd-boot entry in the Pocketblue fork. This is a RAM-only diagnostic, not a
replacement rootfs: no root device, automatic disk mounting or switch-root.
Its default target is also the diagnostic target if command-line selection is
omitted. Duo-only ECM USB setup provides static 172.16.42.1 and public-key-only
root SSH with a separate host key. Local console is an unauthenticated shell.
No touch userspace, GNOME, Wi-Fi setup or production SELinux policy is included.

Copied only seven required display/ADSP firmware files from the running phone
into private local staging. The resulting image includes a private diagnostic
host key and firmware: **never publish it to Git/COPR**. Rootless image creation
needed DRACUT_NO_XATTR=1; the first build had copy failures despite dracut exiting
zero. The replacement image passes explicit byte comparisons of every staged
firmware file, keys/config, helper and units using `tests/check-duo2-rescue`.

Diskless QEMU validation passed: `7.2.0-rc7-duo2-pb1` boots, diagnostic target
active, no block filesystems mounted, and SSH accepts the user's key with strict
host-key checking over a test-only virtio NIC. The sole failed service was the
Duo USB helper, expected because its DT board guard rejects QEMU. QEMU was shut
down afterward. This is not validation of actual Duo USB/display/resume behavior.

Local ready-to-stage layout and instructions:
`artifacts/pocketblue-kernel-candidate/rescue/esp/` and sibling `README.md`.
Initramfs SHA256: `a664989702f07cb1738db346e9a20b77864ac2fdbc9e39d7870d7f99c55255b3`.
The working phone was inspected read-only: /boot is /dev/sda8, root /dev/sda9,
pmos.conf and historical entries exist, but loader/loader.conf is absent.
**Before installing an entry, inspect bootctl status/list and establish that
the working pmOS default remains selected; implicit entry ordering is unsafe.**
Next is a supervised one-time hardware diagnostic boot, preserving all pmOS
files. No ESP/rootfs writes, flashing, reboot, remote build-server access,
source push or COPR submission occurred during preparation.

### pb1 first hardware boot attempt

With the user present, staged the diagnostic payload in /boot/duo2-pb1-rescue
and its separate loader entry. ESP had 154.9 MiB free before the ~80 MiB copy.
All four staged file checksums passed; comparisons confirmed the installed
copies. Original pmOS kernel/initramfs/DTB/entry checksums remained unchanged.
Explicitly set persistent LoaderEntryDefault to pmos.conf and LoaderEntryOneShot
to duo2-pb1-rescue.conf; read back both EFI variables before issuing reboot.
No Android boot partition or working rootfs image was replaced. Device staging
is /tmp/duo2-pb1-test.XXeBIMpg (includes pre-install pmOS checksums).
First reboot returned straight to pmOS (also confirmed visually by the user).
No pstore crash records were present. Both LoaderEntryDefault and
LoaderEntryOneShot disappeared after reboot; only LoaderEntrySelected remained.
Therefore the one-shot attempt did not establish candidate kernel failure:
EFI selection state apparently did not survive the reboot.
Added previously absent /boot/loader/loader.conf containing `default pmos.conf`
and `timeout 15`, for an on-disk fallback and supervised manual test selection.
Diagnostic hardware boot is still pending. No existing loader.conf was replaced.

### pb1 manual hardware boot succeeds

After adding the on-disk menu and rebooting for manual selection, the phone
booted `7.2.0-rc7-duo2-pb1` with the Fedora RAM diagnostic command line. ECM USB
enumerated with the expected diagnostic serial/MAC. Created a memory-only host
NetworkManager profile `duo2-pb1-rescue-temporary`, bound to MAC
02:00:00:00:42:02, with static 172.16.42.2/24 and no default route (no DHCP
server in the diagnostic image). pmOS's existing host profile is unchanged.
SSH public-key authentication and strict pinned diagnostic host-key validation
succeeded. Diagnostic target, USB setup and sshd are active; zero failed units.
Mount inspection confirms only RAM/pseudo filesystems, no internal partitions.
Both DSI connectors report connected/enabled at 1344x1892; both backlights
report brightness 589. Visual appearance still needs user confirmation.

Logs saved locally as `rescue/hardware-boot-kernel.log` and
`rescue/hardware-boot-status.txt` under the candidate artifacts directory.
This validates basic native kernel/Fedora-initramfs/USB bring-up, not a full
Pocketblue desktop, input stack, suspend or charging reliability. The phone
remains in the RAM diagnostic for observation; the on-disk default is pmOS.

### Native Fedora iptsd startup in RAM

User confirmed a console ending at Started sshd.service. Exported the existing
Fedora/aarch64 userspace smoke image's iptsd RPM binary, libraries and default
configuration into `artifacts/pocketblue-input-smoke/input-smoke`, then copied
it to /run/input-smoke on the phone. No package was installed into pmOS.
The diagnostic has neither sha256sum nor tar; native loader/help succeeded,
but on-device manifest verification was not performed. Configuration is only
in RAM; a bind-mounted RAM copy of /usr/share avoids changing read-only /usr.

Three transient five-minute units (`duo2-smoke-{left,right,pen}`) connected to
D6 045e:0c1d. Observed virtual input identities 045e:0c1e (left), 045e:0c1f
(right), and 045e:0c20 (pen). All workers remained active during startup checks.
The per-role disabled-stylus/disabled-touch warnings are expected separation,
not failures. No userspace input capture or accuracy test has happened yet.
Saved startup logs to `artifacts/pocketblue-input-smoke/startup.log`; stopped
workers to wait for user readiness. Restart the transient units before a
supervised passive event capture, resolving event nodes again rather than
assuming their numbers survive restart. Phone remains in RAM diagnostic.

### First native input capture

Passive capture saved under `artifacts/pocketblue-input-smoke/capture-01/`.
Pen stream: 465 events, 126 SYN_REPORT frames, two BTN_TOUCH press transitions,
pressure 0–2708, no SYN_DROPPED. Both touch streams contained zero events.
All workers were active with no startup errors; this proves pen event delivery,
not pen accuracy or functional touch. Capture started after recreating units,
so repeat a touch-only test with explicit timing and the pen away before
attributing the empty streams to a driver defect or palm rejection.
Workers stopped after the user said done. The earlier restart instruction is
insufficient: stopped transient units are garbage-collected; recreate them with
systemd-run using the staged loader/libraries and role environment when needed.

Touch-only repeat (`capture-02`, pen kept away and pen worker not started)
succeeded on both panels: left 1,603 events / 308 SYN_REPORT frames, right
1,243 events / 242 SYN_REPORT frames, with position changes and balanced
BTN_TOUCH press/release transitions. Neither stream reported SYN_DROPPED.
This establishes native Fedora iptsd touch event delivery on pb1, not accuracy,
desktop mapping or combined pen/touch palm-rejection correctness. The earlier
empty touch capture remains unexplained: proximity suppression, worker
interaction and initial capture timing have not been distinguished. Both touch
workers were stopped after the repeat. All changes remain in diagnostic RAM.

Combined repeat (`capture-03`) also delivered touch before and after pen use:
left 3,684 events / 575 frames (15 BTN_TOUCH presses before the pen event span,
11 after), right 2,119 events / 344 frames (7 before, 7 after). Pen delivered
1,481 events / 259 frames, four balanced presses/releases and pressure 0–3095.
No stream reported SYN_DROPPED. Touch recovered without restarting workers.
Two right-touch presses occurred within the overall 4.442-second pen event
span; this span includes gaps, so it neither proves nor disproves correct
hover-time palm rejection. Basic combined event delivery passes this smoke
test; precision, compositor mapping and detailed palm rejection remain separate.
Workers stopped after capture; phone still runs the RAM diagnostic, pmOS intact.

### Return path and kernel RPM build submission

Rebooted from the RAM diagnostic without selecting another entry. The phone
returned automatically to pmOS `7.2.0-rc7`, original command line, with USB SSH
available. This validates the on-disk `default pmos.conf` return path. Removed
only the temporary host NetworkManager profile UUID
6df953f9-1282-45ab-8f89-b85523023fa2; the existing pmOS USB profile remains.
RAM-only input configuration and services disappear with reboot.

All 18 package-source tests pass. Started uploading the reviewed 248 MiB kernel
SRPM to xelef2000/pocketblue-surface-duo2 for fedora-44-aarch64, build networking
disabled. Source RPM listing contains only the kernel source archive, patch,
configs, hinge source, checksum manifest, README and spec: no firmware or keys.
Submission was still uploading at this checkpoint (no build ID yet). Do not
resubmit blindly; check the running CLI and project build list first.
The kernel spec remains versioned-payload-only, without automatic boot changes.

### Pocketblue USB controller selection

While the kernel SRPM upload continues, added optional `USB_NETWORK_UDC`
selection to the fork's common usb-network package (2-2). The shared helper
waits at most 60 seconds, rejects invalid controller names, and never falls
back from an explicitly requested missing controller. With no override, it
retains first-controller selection for other devices. A staged Duo image
drop-in selects a600000.usb, leaving NCM, serial and DHCP behavior unchanged.
It has not been copied onto the running phone; full-service hardware testing
is separate from the successful custom ECM RAM diagnostic.

Three new offline test cases pass, bringing the package test suite to 21.
Local noarch RPM/SRPM builds succeeded; outputs retained under
`artifacts/pocketblue-usb-network/`. Submitted source RPM to the fork common
COPR as build **11021117** (Fedora 44/aarch64, build network disabled).
Device image build/export guards remain unchanged. Before enabling this
drop-in in an image, require the fork's usb-network >= 2-2.

### COPR kernel RPM verified

Kernel build **11021132** succeeded for Fedora 44/aarch64; USB build **11021117**
also succeeded. Downloaded the kernel binary RPM to
`artifacts/pocketblue-kernel-copr/fedora-44-aarch64/`. Verified its digests and
signature using the project public key in an isolated local RPM database
(host trust database unchanged). RPM SHA256:
`42f973bd29a8c65941f9130e7e22019ac9377c49eb879cb236c49c146bbf709a`.

Extracted payload has 1,534 modules, all with vermagic
`7.2.0-rc7-duo2-pb1 SMP preempt mod_unload aarch64`. Symbol/dependency validation
with depmod produced no diagnostics. The DTB exactly matches the locally tested
pb1 DTB (SHA256 4854a789c9afb1d47ae2f010fa54b6f82bf864fb3916972545bb30af6aca9fc4).
RPM has no install scripts and requires only kmod plus RPM format capabilities.
SELinux, OverlayFS/EROFS, SPI-HID and the display driver remain enabled.

COPR kernel SHA256 is
`e62da26f162b905b1c8ef852f10cc00900762b39262cc88a5f84717dd6768349`.
It is not the locally tested kernel binary. Saved the config difference to
`artifacts/pocketblue-kernel-copr/config-delta.txt`: native vs cross GCC build
identification, Rust/tool capability detection, GCC plugin availability and
OpenSSL capability differences. No enabled Rust or GCC-plugin feature was
being relied on in the local candidate. Do not mix the old RAM initramfs/modules
with the COPR kernel merely because their release/vermagic strings match.
Next test must rebuild a matching diagnostic initramfs from this RPM payload.
No phone packages or boot files were changed during this verification.

### COPR-matched RAM image staged for manual boot

Built a fresh diagnostic initramfs using only the extracted COPR RPM modules.
All 479 included modules match the RPM byte-for-byte; diagnostic unit/config,
SSH and seven-firmware-file checks pass. Initramfs SHA256:
`7962d4f72a63f43aeacd883c840b401a7d5b4bb2ed028b0c1f2ae8d1305b27d0`.
Private artifact: `artifacts/pocketblue-kernel-copr/rescue/` (contains host key
and firmware; do not publish). Reuses the pinned diagnostic SSH host key.

ESP had only 75.4 MiB available, so replaced only the existing diagnostic
kernel/initramfs under /boot/duo2-pb1-rescue. The old files matched local backups
before modification and were additionally copied to
/tmp/duo2-copr-test.XXGefAMe/previous on the phone (temporary until reboot).
Old entry retained as duo2-pb1-rescue.conf.disabled, not selectable; new title
is **Pocketblue COPR pb1 RAM diagnostic**. The DTB is unchanged and identical.
The test entry was hidden during replacement and restored only after payload
comparison and sync. All pmOS payload/entry and loader.conf checksums remain
unchanged. pmOS remains the persistent on-disk default; no reboot issued yet.
Next: user readiness, manual menu selection, then USB SSH with the diagnostic
host-key alias. A static host address is needed again; previous temporary NM
profile was removed after the last test.

### COPR kernel hardware boot passed

User selected the COPR diagnostic entry and confirmed the console reached
Started sshd.service. USB ECM appeared; strict pinned-key SSH succeeded after
creating memory-only host profile duo2-pb1-rescue-temporary, UUID
77c8ff3d-e8b4-48e5-806f-c98037a73eb1 (172.16.42.2/24, no default route).
/proc/version confirms pocketblue@builder, native Fedora GCC 16.2.1-2 and build
time Tue Sep 22 14:56:37 UTC 2026, distinguishing it from the earlier cross build.
Both DSI connectors report connected/enabled. Zero failed systemd services;
only RAM and pseudo filesystems mounted. Saved hardware boot kernel/status logs
under artifacts/pocketblue-kernel-copr/rescue/. This passes basic COPR kernel
boot/display-console/USB SSH validation, not full desktop or suspend testing.
Phone remains in the COPR RAM diagnostic. pmOS remains the default boot entry.

### Rootfs/bootc integration probe

Built local aarch64 `localhost/duo2-bootc-check:44` from Fedora 44 with the COPR
kernel, bootc 1.16.10, OSTree 2026.4, dracut 108 and systemd-boot 259.9. No
privileged mounts or installation command was used. Inspection output is
`artifacts/pocketblue-bootc-probe/inspection.txt`. Installed bootc exposes
`--bootloader systemd` and `--composefs-backend`; its 51bootc dracut module
installs the Composefs root-setup binary/service. Weak dependencies also install
bootupd, so future deployment must select its bootloader explicitly.

Current bootc documentation restricts native systemd-boot integration to the
Composefs backend (https://bootc.dev/bootc/bootloaders.html). This is a candidate
direction, not a completed backend migration. Pocketblue's GNOME target defaults
to a Silverblue base. Detailed validation gates are in the device's
BOOT-INTEGRATION.md. Bare probe image lint correctly remains incomplete: missing
/sysroot and warnings for mutable content/root configuration; it is not a
releasable Pocketblue image.

Generated a separate root-setup initramfs with `--add bootc`, no host-only
configuration and the COPR kernel modules. Verified bootc initramfs-setup binary,
bootc-root-setup.service and its initrd-root-fs dependency, storage/rootfs dracut
modules, and default.target -> initrd.target (not the RAM rescue target).
Artifact: artifacts/pocketblue-bootc-probe/initramfs-bootc-probe.img, SHA256
7827436d2001d8994f16cecd06be90844339e7324a31425040d761f7ee41812a.
Rootless creation disables xattr preservation; production SELinux labeling is
not validated. This image has no provisioned Duo firmware or diagnostic SSH
setup, no installed Composefs root, and must not replace the working rescue.

Read-only disk inventory reports sda8 partition size 2 GiB although its FAT
filesystem previously reported ~511 MiB. No resize attempted. No unused Linux
root partition has been identified; choosing a test destination remains a gate
before on-device installation. Corrected Duo-only fork repo priority 80 -> 10
so it wins over upstream common priority 50; other device configs unchanged.
Three new image-scaffold tests pass, including repo priorities and retained
build/export guards. Phone remains in COPR RAM diagnostic, pmOS untouched.

## Disposable bootc deployment test (2026-09-22)

Created an isolated aarch64 QEMU/TCG harness under `pocketblue/tests`, with
bootstrap, deployment and read-only OCI source image files under
`artifacts/pocketblue-bootc-vm`. No physical storage, USB passthrough, networking
or host directory sharing. Its serial root shell is unauthenticated and the
image MUST remain a private VM-only artifact, never a phone image.

The COPR pb1 kernel booted the bootstrap system. Bootc 1.16.10 initially refused
installation because this bare Fedora image lacked `ostree/prepare-root.conf`;
added the upstream-style `[composefs] enabled = true` configuration to the VM
recipe. Installation with Composefs/systemd-boot then succeeded. Booting via
the installed VM ESP (no QEMU-supplied kernel/initrd) reached multi-user and
the serial shell with a Composefs root. Root digest:
`738546e6557727ebdde558dbc99343b415fe82a5e090cb808ecbca4f1d0a4447835783baca077b6468be6c3eb0910a9842c2992330c1fe44b5bda669afcf3cc0`.

Important findings, not production fixes:

- Bootc's normal BLS generation copies only kernel/initramfs and does not
  propagate the Duo's separate DTB. Verified in source tag v1.16.10 at
  `3e76c16556c55e6d15d31bd47602b231e2131cb2` and in the generated entry.
  QEMU boot used firmware ACPI, so it cannot validate Duo DTB handoff.
- `--disable-selinux` did not put `selinux=0` into the Composefs boot entry.
  The bare image has no SELinux policy and `bootc status` failed until we
  explicitly added the kernel argument in this VM only. Original and modified
  entries are retained as `initial-entry.conf` and `test-entry.conf`.
- Read-only `/boot` prevented random-seed updates; FAT permissions also need
  tightening. This remains open, alongside proper production SELinux support.
- The probe's `/srv` is immutable. For offline updates, temporarily bind-mounted
  the bootstrap disk's `/srv` over it, then the OCI data disk at `/srv/source`.
  Production should use the correct mutable layout and registry reference.

An image with a single added marker was successfully staged using `bootc
upgrade`; explicit `bootc composefs-finalize-staged` produced a second BLS
entry and retained the original. Kernel/initramfs were correctly deduplicated.
This does not test kernel replacement, automatic shutdown finalization, Duo
firmware/desktop integration, or SELinux. See `pocketblue/tests/README.duo2.md`
and the device's `BOOT-INTEGRATION.md` for reproduction and remaining gates.

Update and rollback boot verification completed: the updated deployment
`816829bf849f595fba812a78b87db74fefcc0efa279280ea8cab5883e5f0d83daec7f278366bec1c2e649929473304678e84f9d4b4d0e37b1bb1c167b62e3ce9`
booted and exposed `/usr/lib/duo2-vm-update-marker`. After `bootc rollback`
and another reboot, the original digest was booted and the marker was absent.
Status JSON at installed/staged/updated/rolled-back points and install/update/
rollback logs are saved in `artifacts/pocketblue-bootc-vm`. VM powered off.
Four image-scaffold tests pass. No phone partitions, ESP files or boot defaults
were modified during these VM tests. Next gate is versioned DTB/UKI deployment,
followed by testing a changed kernel/initramfs and the full image prerequisites.

## UKI/DTB proof of concept and rollback (2026-09-22)

Added private build/verification/VM helpers and `tests/README.duo2-uki.md` in
the Pocketblue fork. Systemd-ukify 259.9 plus bootc 1.16.10 built unsigned UKIs
with `.linux`, `.initrd`, and `.dtb`. The Duo bundling-only artifact's payloads
match the COPR kernel, root-setup initramfs, and Duo DTB byte-for-byte. It is
NOT phone-ready: it inherits VM serial-shell userspace and VM arguments, lacks
device firmware provisioning, and is ~81 MiB (more than the last ~75 MiB free
on the phone ESP). Never deploy or publish these VM test images.

A virtual DTB variant was deployed to a clean disposable VM disk using bootc
and systemd-boot. ACPI was disabled; the live `/proc/device-tree` marker proved
the UKI embedded DTB was selected. No host/phone disks or USB passthrough were
attached. Root discovery used the arm64 DPS GPT type on the VM disk only.

Results:

- Initial UKI boot: DTB marker `embedded-dtb-v1`, matching Composefs root.
- Missing `rw` left `/var` read-only; corrected the build-time kernel arguments.
- UKI update: DTB marker `embedded-dtb-v2`, updated root marker present,
  writable `/var`, and zero failed systemd units.
- Rollback reboot: v1 DTB and original root digest restored; update marker
  absent. This also restores v1's known missing-`rw` defect, as expected.
- Exact kernel/initramfs replacement was not tested; these remained unchanged
  while DTB, rootfs contents and embedded arguments changed.

Bootc issues discovered (not patched):

1. A mixed BLS/split-kernel -> UKI upgrade fails with `Conflicting boot types`
   during status/garbage collection. Preserved its disposable disk as
   `artifacts/pocketblue-uki-probe/blocked-mixed-deployment.img` and tested clean
   installation instead. Do not attempt that transition on the phone.
2. `bootc_composefs/status.rs` in v1.16.10 has an inverted UKI rollback check:
   `path.contains(booted_digest)` should be negated when determining whether
   the first entry differs from the running deployment. Status therefore
   reports `rollbackQueued` incorrectly and the command's message is misleading.
   Actual entry reordering and rollback boot worked, verified by live markers
   and digest, not by this flag. Fix before automated rollback handling.

Logs and status snapshots are in `artifacts/pocketblue-uki-probe`; detailed
reproduction notes are in `pocketblue/tests/README.duo2-uki.md`. Ten offline
tests pass. VM powered off. No phone files, partitions, Project Mu, boot defaults,
or pmOS installation were changed. Next: prepare a hardware-safe UKI diagnostic
with the existing rescue payload and establish ESP space before proposing a
phone test; full Pocketblue rootfs/firmware/SELinux integration remains gated.

## Private hardware RAM UKI prepared (2026-09-22)

Built `artifacts/pocketblue-rescue-uki/duo2-pb1-rescue-uki.efi` from the exact
hardware-tested COPR pb1 kernel, private RAM rescue initramfs and Duo DTB.
All embedded payloads verified byte-for-byte; command line is the working
rescue command line plus `duo2.uki_diag=1`, with GPT/fstab auto-discovery off
and no disk-root/Composefs argument. This is distinct from the VM UKI images.

Size 83,476,992 bytes (~79.6 MiB), mode 0600, unsigned; SHA256
`e7c5dddb5159db365cd628fc27190ec6ba8f84192984f60125b9608cca76a3a5`.
Contains private SSH host key and firmware: do not publish or commit artifact.
Helpers and gates documented in `pocketblue/tests/README.duo2-rescue-uki.md`.
Twelve offline tests pass. Candidate manual entry is local only.

Blocked on connection for read-only ESP inspection: phone absent from USB,
SSH 172.16.42.1 timed out. Candidate exceeds last recorded ~75 MiB free space;
no cleanup/resize/staging attempted. No phone state changed. Reconnect and
identify pmOS versus RAM diagnostic before continuing. UKI firmware handoff
on the Duo remains untested; existing split-kernel diagnostic and pmOS default
must be retained.

## ESP reconnected and backed up (2026-09-22)

Confirmed phone in COPR pb1 RAM diagnostic. Existing temporary host USB profile
reactivated; SSH restored. Mounted `/dev/sda8` read-only, inventoried entries,
then unmounted; no phone writes or reboot. pmOS default and all fallback entries
intact. Full 2 GiB ESP partition snapshot saved privately at
`artifacts/pocketblue-rescue-uki/esp-audit/esp-before-uki.img`, SHA256
`afc1a7eff84045199aba2356ab3267852a8314b99f8f736d42d32571e489674c`.

Confirmed FAT filesystem is 512 MiB inside 2 GiB partition. Free 79,052,800
bytes; UKI 83,476,992 bytes. Local read-only fsck reports dirty bit/backup boot
sector byte 65 mismatch, with no other allocation errors reported; no repair.
Proposed archiving only r8 kernel+DTB+entry (not its shared `/initramfs`) to free
~46.9 MiB, retaining current pmOS, r53/r62/r65 and COPR RAM diagnostic. Awaiting
user approval before removing recovery files or staging the UKI. Detailed
exact targets and backup are in `tests/README.duo2-rescue-uki.md` in the fork.

## RAM diagnostic UKI staged (2026-09-22)

With user approval, archived and removed only r8 kernel, DTB and boot entry.
Extracted copies in private `artifacts/pocketblue-rescue-uki/esp-audit/r8-archive/`
were compared byte-for-byte to live ESP files first; full snapshot also retained.
Shared initramfs and all newer recovery entries preserved.

Hardware candidate UKI is now at `/duo2-pb1-rescue-uki/duo2-pb1-rescue-uki.efi`,
with manual entry `duo2-pb1-rescue-uki.conf`. UKI readback after unmount/remount
matched the local candidate exactly. pmOS default unchanged; ESP unmounted.
No resize or reboot. Awaiting manual selection of **Pocketblue COPR pb1 RAM
diagnostic (UKI test)**; hardware UKI handoff is not yet validated.

## Hardware UKI handoff verified (2026-09-22)

After user boot, USB SSH confirmed the UKI-only `duo2.uki_diag=1` marker,
COPR kernel `7.2.0-rc7-duo2-pb1`, live Duo 2 DT, active rescue target/sshd,
zero failed services and RAM root with no phone partitions mounted. Both
DSI connectors report connected/enabled (visual confirmation pending).
Existing temporary host USB profile needed reactivation after reboot.

Project Mu can boot this diagnostic UKI. This does not validate full Pocketblue,
bootc deployment, Secure Boot, or all peripherals: diagnostic kernel logs show
missing radio firmware/ath11k failure and PMIC/SoundWire errors. pmOS default
and retained fallbacks remain unchanged.

## Full-system integration preflight (2026-09-22)

User confirmed both displays on the hardware diagnostic UKI. Read-only phone
inventory reconfirmed no established spare Linux root partition: sda9 is the
working 100.4 GiB pmOS root; sdg1 is the 14 GiB Android super partition.
ESP has only approximately 43 MiB remaining after staging the diagnostic.
No phone writes during this preflight.

Full-system deployment needs an explicit storage choice before root arguments
and installation can be finalized. A file-backed test preserves the partition
layout but requires new VM-validated loop-root support; a dedicated partition
matches the tested bootc path but requires an approved destructive storage plan.
Detailed gates are in the device's `BOOT-INTEGRATION.md`.

Also identified build ordering requirement: Pocketblue `common/cleanup` deletes
boot artifacts after each build stage, so final UKI assembly must follow the
last cleanup. Cached Silverblue 44 base is arm64. Normal image/export guards
remain intact; no full-system candidate or installer has been declared ready.

## pmOS replacement authorized after candidate preparation (2026-09-22)

User explicitly permits wiping pmOS once we can generate a candidate Pocketblue
image; pmOS fallback is no longer required. Plan to reuse only the existing
`/dev/sda9` root partition, checking its UUID before any destructive operation.
No loop-root work or root partition shrink is required. Preserve Project Mu,
Qualcomm bootloader/calibration partitions and the tested RAM diagnostic.
No phone writes or formatting performed at this stage.

Added `tests/Containerfile.duo2-desktop` and its README: local arm64 Silverblue
GNOME/Pocketblue root stage, replacing the generic Fedora kernel with COPR pb1
and adding the migrated Duo userspace RPMs. Explicitly disables the inherited
bootc image label. The normal build/export guards remain intact. Full-system
initramfs, private firmware provisioning, access credentials, UKI assembly,
SELinux validation and a partition-scoped installation remain required.

First desktop build stopped at COPR metadata fetching: both fork repository
storage redirects return HTTP 403, also reproduced by host requests with cache
busting. No completed image and no phone modifications. Thirteen offline
scaffold/UKI tests pass. Resume by resolving repository access, not by disabling
signature checks or skipping the fork repositories.

Offline-cache audit found only the original signed kernel binary RPM and a
USB-network binary with digest checks only; the nine input/sensor/configuration
RPMs needed by the desktop are absent. The userspace probe has installed
packages but no cached RPMs. Local repository fallback is therefore incomplete
and was not enabled. Both remote metadata URLs still fail; inspected S3 error
explicitly says the Pulp-cached signed redirect expired, not an Anubis challenge.
See `tests/README.duo2-desktop.md` for the missing package list. Phone unchanged.

## Desktop root build succeeded (2026-09-23)

COPR metadata/package access recovered. Local arm64 Pocketblue GNOME root image
`localhost/duo2-desktop-root:44` built successfully, ID
`0ea65aac03b2647fbb7d7122f7efeeadd22545bb04364367e2475b8cd415baa8`.
Fixed the stock sensor-proxy conflict using explicit dnf swap. Signatures stayed
enabled. GNOME/GDM/Mutter/network/SSH and Duo packages verified; iptsd/sensor
loader checks pass. Kernel/DTB hashes match the hardware-tested diagnostic.

Bootc lint: 10 passed, 1 skipped, 3 runtime/log/cache warnings requiring final
cleanup. Thirteen offline tests pass. This is a desktop root stage only, with
bootc image label disabled: full-system initramfs/UKI, private firmware/access,
SELinux and disposable deployment validation are still pending. No phone writes
or pmOS wipe. Detailed checks and next gates in `tests/README.duo2-desktop.md`.

## Full-system boot payload assembled locally (2026-09-23)

Built private full-system initramfs from the desktop root with diagnostic GPU/
ADSP firmware, bootc and SELinux modules. Unpack audit confirms initrd.target,
bootc-root-setup.service, no RAM rescue target or copied diagnostic host key.
Cleaned runtime/log/cache leftovers: bootc lint 13 passed, 1 skipped, no warnings.

Built private UKI image `localhost/duo2-system-uki:44`; extracted 102,700,544-byte
UKI at `artifacts/pocketblue-system-uki/duo2-system.efi`. Embedded kernel/initrd/
DTB verified byte-for-byte. Explicit root label `pocketblue_root` and computed
Composefs digest, no automatic GPT root selection. Fifteen offline tests pass.
Detailed hashes and reproduction recipes are in `tests/README.duo2-desktop.md`.

Not install-ready: credentials and full-system recovery access still need
provisioning, then regenerate UKI/root digest and test disposable deployment/
SELinux before phone writes. Candidate contains private firmware and must not
be published. No phone writes, relabeling, formatting or reboot this turn.

## Full-system recovery access tested locally (2026-09-23)

Added public-key-only root SSH provisioning via tmpfiles; no shared private host
keys or login password embedded. Actual login against a disposable container on
127.0.0.1:22022 succeeded with the existing key; verified UID 0. Container/listener
removed afterward. This does not validate SELinux-enforcing installed access.

Access-enabled phone UKI rebuilt and embedded payloads verified; artifact is
`artifacts/pocketblue-system-uki/duo2-system-access.efi`. Separate VM-only desktop
variant also built with QEMU DTB and serial console, SELinux not disabled. It is
not phone-safe. Seventeen offline tests pass. Next is fresh disposable VM
deployment/boot testing; no phone changes or pmOS wipe. Full hashes and caveats
recorded in `tests/README.duo2-desktop.md`.

## Full desktop VM exposed Composefs metadata mismatch (2026-09-23)

Fresh isolated 20 GiB VM disk prepared; imported the full desktop image with
SELinux enabled in the target arguments. Installation rejected the UKI at boot
setup because embedded root digest differs from reconstructed OCI root digest.
No installed-system boot/SSH/SELinux validation yet. VM powered off, partial
deployment and logs preserved under `artifacts/pocketblue-desktop-vm`.

Build-side digest recomputation reproduces the UKI digest. Comparison of
105,629-entry build/installer dumps finds identical paths/content/xattrs but
451 mode differences, one gid difference and 7,744 timestamp differences.
Normal podman runtime also shows the build-side metadata, so investigate local
materialization/OCI metadata fidelity. Do not bypass integrity checks or assume
SELinux is responsible. See `tests/README.duo2-desktop-vm.md` for hashes/examples.
Eighteen offline tests pass; no phone writes or pmOS wipe.

## OCI-derived UKI digest verified; deployment retry pending (2026-09-23)

Imported the desktop OCI export into a separate local Composefs calculation
repository. Its bootable digest and complete filesystem dump match the VM
installer exactly. Rebuilt a VM-only UKI with that authoritative digest instead
of computing it from Podman's differently materialized filesystem metadata.
Re-exported the final image and independently verified its digest/dump remain
identical; also checked the embedded UKI cmdline and QEMU DTB. No target integrity
or SELinux bypass was added. Candidate is `localhost/duo2-desktop-vm:oci-uki`.

Retried on separate copied VM disks. Alongside cleanup first failed from a
recursive ESP mount when /boot was the ESP; corrected it to /boot/efi. The next
attempt remained silent at installation-start and the console became
unresponsive. Attempting Ctrl-C terminated QEMU instead of only the guest
command; copied filesystems were not shut down cleanly and may need replay.
Original failed-test disks remain preserved. No successful full desktop install
or boot yet, no running VM, and no phone changes. Nineteen offline tests pass.
Detailed artifacts and next validation steps: `pocketblue/tests/README.duo2-desktop-vm.md`.

## Full-root clean install and enforcing boot validated (2026-09-23)

Fresh VM target installation now completes successfully with the OCI-derived
UKI digest. Added independent local QMP management, persistent serial logging,
signal-safe serial input and 8 GiB installer memory. The installer runs in its
own service so diagnostics remain accessible. Original disks/phone untouched.

Installed boot exposed a separate SELinux ordering bug: the explicitly added
dracut selinux hook loads policy before switch-root and blocks remaining
unlabeled initrd executables. A diagnostic UKI omitting this early hook boots
successfully; real-root systemd loads policy and transitions to init_t.
Confirmed Enforcing, key-only root SSH, writable /etc and /var, verified
Composefs root, and no SELinux kernel denials on that boot. Backported initramfs
recipe change; full phone candidate still needs a rebuild/new root digest.

The diagnostic replaced only the VM ESP UKI, not the deployed OCI manifest;
whole-image update validation is still pending. Headless VM does not validate
GNOME or Duo hardware. Also found incompatible inherited GRUB bootloader-update
service (masked in build recipe, not yet rebuilt) and a nonfunctional firewall:
CONFIG_NFT_FIB_INET missing, confirmed via an nftables dry-run FIB expression.
Kernel rebuild/firewall validation is the next concrete integration step.
Twenty-one offline tests pass. Detailed artifacts, hashes and caveats are in
`pocketblue/tests/README.duo2-desktop-vm.md`.

## Firewall kernel revision pb2 prepared (2026-09-23)

Enabled `CONFIG_NFT_FIB_INET=m` in the Fedora configuration fragment, preserving
the recovered baseline. Bumped kernel localversion to `-duo2-pb2` and RPM release
to 2 so new modules cannot be confused with pb1. RPM checks now require the
resolved option and `net/netfilter/nft_fib_inet.ko`. Updated source hashes and
added a regression test; all 22 package-source tests pass.

Ran merge_config plus olddefconfig in isolated
`artifacts/pocketblue-kernel-pb2-config`; inet FIB stays modular and its IPv4/IPv6
dependencies remain enabled. Other differences against the previous local
config are compiler/tool feature detection. Source RPM built and contents
audited: source, patch, config and build inputs only, no firmware or keys.
SRPM: `/tmp/duo2-kernel-rpm.MCDLDm/SRPMS/kernel-surface-duo2-7.2~rc7-2.fc44.src.rpm`.

Added `pocketblue/tests/check-duo2-firewall`, a guest-side check requiring
SELinux Enforcing, running firewalld, an installed firewalld input chain, and
an nft dry-run containing the previously failing inet FIB expression. It does
not modify the live ruleset or disable enforcement. Shell syntax checked;
runtime test awaits the new kernel. Existing image recipes still reference pb1;
update them only when the new package is built and verified. No phone changes
and no shared home build servers used.

COPR accepted the audited source RPM as build **11025876** in
`xelef2000/pocketblue-surface-duo2`, `fedora-44-aarch64`, build networking off:
https://copr.fedorainfracloud.org/coprs/build/11025876 . Do not resubmit it.
Build/package verification and VM firewall validation remain outstanding.

## pb2 built; complete image update validation in progress (2026-09-23)

COPR build 11025876 succeeded. Downloaded the aarch64 RPM and verified its
signature using the existing trusted COPR RPM key database. Binary RPM SHA256:
`e18d25a991415621704d3c91815f525831c9be0ad6ac0e50076b0dcd0b3ee857`.
Confirmed the pb2 module tree contains `net/netfilter/nft_fib_inet.ko`.

Built private VM candidate `localhost/duo2-desktop-vm:pb2` by upgrading the
kernel through a signature-checked offline RPM transaction, rebuilding the
initramfs without the premature SELinux hook, and masking the incompatible
GRUB bootloader-update service. Image ID:
`10c323cb3a8b51526bfbb89bbc671bf1fe3300f810347d450634570f635107cc`.
Root and final OCI exports independently yield the same bootable Composefs
digest embedded in its UKI:
`382f82644bd6a28a5024c8fe77f8fea9a280f4478e32bd08d2843ffd2daa0c174aaf989f07b9265393c710bd2bb3c2aeb1c6185333a813eb612699c8ea750ee4`.
Twenty-two Pocketblue offline tests pass.

The pb2 VM artifact set uses copies of the cleanly shut down pb1 installation;
the original remains preserved. Next: stage the complete OCI image with bootc,
reboot, then validate the kernel, enforcing policy and actual firewalld rules.
This private diagnostic image includes a VM-only serial shell and must never
be published or installed on the phone. Phone unchanged.

## pb2 update boots; next firewall dependency isolated (2026-09-23)

The complete `bootc switch --transport oci /srv/source:candidate` transaction
finished successfully in the copied VM. Reboot selected pb2 and the expected
Composefs digest without manual ESP edits. Booted manifest:
`sha256:52af458fde09da96e9bfda091f3de9e21a896f3ddf22fdbd7e2be155ede6606f`.
Confirmed SSH, SELinux Enforcing, no kernel AVC denials, previous deployment
retained for rollback, and incompatible bootloader-update service masked.

The firewall is **not yet passing**. `firewalld.service` is active and fallback
rules exist, but `firewall-cmd --state` reports failed. The original inet FIB
dry-run now passes and nft_fib_inet is loaded. The failed FedoraWorkstation
transaction creates `helper-netbios-ns-udp` for samba-client, while
CONFIG_NF_CONNTRACK_NETBIOS_NS is disabled. Replayed the exact transaction
under a separate table name with `nft --check --json`: two ENOENT errors.
Omitting only the helper definition and its referencing rule makes the entire
transaction pass. These were dry-runs; no policy workaround was applied.

Prepared kernel revision pb3 (RPM release 3) enabling the helper as a module,
with build checks for its resolved config and .ko. Isolated olddefconfig retains
both it and its selected NF_CONNTRACK_BROADCAST dependency as modules.
All 23 package tests and 22 image tests pass; runtime smoke check now also
requires the NetBIOS helper. Source hashes updated and source-only SRPM audited:
`/tmp/duo2-kernel-rpm.yvj4uy/SRPMS/kernel-surface-duo2-7.2~rc7-3.fc44.src.rpm`.
Private VM evidence: `artifacts/pocketblue-desktop-vm-pb2`, including
`update-staged.log`, `runtime-check.log`, `firewalld-journal.jsonl`, serial log
and updated deployment disk. Phone and shared home build servers untouched.

The pb2 VM was powered off cleanly after evidence collection (all filesystems
detached; QEMU exit 0). No VM remains running.

pb3 COPR submission is **still uploading, not yet confirmed queued**:
`copr-cli build --nowait -r fedora-44-aarch64 --enable-net off
xelef2000/pocketblue-surface-duo2
/tmp/duo2-kernel-rpm.yvj4uy/SRPMS/kernel-surface-duo2-7.2~rc7-3.fc44.src.rpm`.
The 248 MiB upload has poor network throughput/retransmissions. At the last
check, about 34 MiB had been acknowledged; the API list still showed pb2 as
the latest build. Local tool session 90948 / CLI PID 716462 remains active.
Check that process/session and COPR before any retry; do not submit a duplicate.

## pb3 submission recovered; image recipes prepared (2026-09-23)

On continuation, the old uploader was gone and COPR still had no pb3 build.
Retried once in a detached session with persistent logging. Upload completed;
COPR accepted **11026248** in `xelef2000/pocketblue-surface-duo2`,
`fedora-44-aarch64`, build networking disabled:
https://copr.fedorainfracloud.org/coprs/build/11026248 . **Do not resubmit.**
Submission evidence: `artifacts/pocketblue-kernel-pb3-copr/submission.log`.
The old pending-upload/PID note above is superseded.

Parameterized the pb2-named private VM root/UKI recipes with explicit RPM,
kernel version, root image and optional required NetBIOS-helper check. Defaults
preserve pb2; documented pb3 arguments in the VM README. Added a separate pb3
launcher artifact selector. Both recipe stages built successfully with the
already verified pb2 inputs; this validates the parameterization, not pb3.
Build logs are `recipe-probe.log` and `uki-probe.log` in the same artifact dir.
All 23 package-source and 23 image tests pass.

Next: verify/download completed COPR 11026248, build pb3 with CHECK_NETBIOS=1,
derive its new OCI bootable digest, verify final UKI/image consistency, then
exercise a complete bootc update on a copy of the powered-off pb2 VM. Require
the full firewall smoke check to pass; no policy bypass. No phone changes,
no running VM, and no shared home build server used this turn.

## pb3 signed RPM verified (2026-09-23)

COPR 11026248 succeeded. Downloaded its binary/source RPMs and verified the
binary signature using the trusted COPR RPM key database. Binary SHA256:
`9812131dec2bc7231bea376ea830352b0291620a7359b67d4b5c6e8244a2fcbb`.
The `7.2.0-rc7-duo2-pb3` module tree includes nft_fib_inet,
nf_conntrack_netbios_ns and nf_conntrack_broadcast. No new kernel submission.
Building the private VM root with CHECK_NETBIOS=1; a new pb3 disk set copies
the cleanly powered-off pb2 installation. Runtime validation remains pending.
All 46 offline tests pass. Phone untouched.

## pb3 update and firewall validated (2026-09-24)

Built the private pb3 VM image, derived its bootable digest from the OCI
export, and independently verified the final image has the same root digest.
Image ID: `0b78d2ffd00ae66aa9ce63fd300030f3154503f6c15fcf8a43cab138ec11ec42`.
Manifest: `sha256:d261e7385aa80a538261fe4a4808ddbea899ab19772a31544282c72284e4b864`.
Bootable digest:
`132530b6db8abcf7a801a322f48c44310fb1346eb0855112c667a53eda2caf6030264b899a83f539f0296035a20f43aca7e490c53258f0876faa017f6d11a1d9`.

On the copied pb2 VM, switching to the same OCI reference was correctly a
no-op. `bootc upgrade` imported the new manifest, staged successfully, and
normal reboot selected `7.2.0-rc7-duo2-pb3`. Verified the booted manifest and
digest, missingVerityAllowed=false, no staged deployment remaining, and pb2
retained as rollback. No manual ESP replacement or integrity bypass.

The full firewall gate now **passes**, both after boot and after an explicit
firewall reload. SELinux stays Enforcing, SSH works, firewalld reports running,
the intended FedoraWorkstation zone is active, and both inet FIB and explicit
NetBIOS-helper dry-runs pass. The required modules are loaded and the live
input chain exists. No firewall startup errors or kernel AVC denials; no failed
systemd units at inspection. bootloader-update.service remains masked.

Evidence in `artifacts/pocketblue-desktop-vm-pb3`: `upgrade.log`,
`staged-status.json`, `booted-status.json`, `runtime-check.log`,
`firewall-reload-check.log`, `serial.log`, and the updated disk set.
All 46 offline tests pass. Phone unchanged; shared build servers unused.

Next: carry pb3 and the OCI-derived UKI digest procedure into a **phone-specific**
image, remove VM-only console/DTB/boot arguments, provision the desktop account,
and validate the remaining device integration before flashing. The private VM
image is not a phone candidate and must not be published. Hardware/graphical
validation is still outstanding; the firewall and whole-image update blockers
are resolved in this VM test.

VM subsequently powered off cleanly: filesystems detached and QEMU exit 0.
The pb3 deployment disk is safe to copy for subsequent tests; no VM remains
running. Both offline suites re-run successfully (23 tests each).

## Phone-specific pb3 candidate assembled (2026-09-24)

Upgraded the preserved non-VM desktop base using the signed pb3 RPM, rebuilt
the private full-system initramfs with the validated SELinux policy handoff,
retained key-only root SSH, and prepared a locked felix desktop account
(UID 1000, wheel). No preset password or passwordless sudo. The account has
sysusers and tmpfiles definitions; common's unprovisioned generic user home
rule is replaced. A different username was offered as an optional choice;
felix is the working default. Password setup awaits an installed system.

Replaced the old phone UKI mounted-root hash calculation with an explicitly
supplied, independently verified OCI bootable digest. The phone root retains
graphical.target and its real Duo DTB, not the VM shell or QEMU boot arguments.
All normal device build/export guards remain enabled; final containers.bootc=0.

Built image `localhost/duo2-phone-candidate:pb3`:
`46d632d578924385e74b9f4f8b4c9297871cd3553057596af5d26fb5e149480a`.
Final OCI manifest:
`sha256:9f6b9ea2748b5c95bf7a85d9dc09c6c23e40764feb9737162979c33a8565f99d`.
Split root and final image digest agree with the UKI:
`79fe771f644f5585438400a0b172a471f7fe097060573f81a749066dd348881d66ed78a1df46d08a71eeb250ca44bd179716ec85fc79a63e5664c6a4ef48e54e`.
Private UKI `artifacts/pocketblue-phone-pb3/duo2-phone-pb3.efi` is 102,694,400
bytes; SHA256 `8ecbfd42b89e6152991eb2f2a6f759641b56bb4147195ccbcb6a2d8f779fed64`.
Its kernel/initramfs/DTB payloads and complete command line are verified.

Root audit and lint pass (13 checks, 1 skipped, no warnings). Unpacked initramfs
has normal bootc root setup and no rescue/VM shell/shared host key. Actual root
and felix SSH-key logins succeeded in a disposable loopback-only container;
home/key ownership and 0700/0600 permissions, locked account and disabled SSH
password authentication checked. The container was removed. This is not yet
an enforcing installed-system or physical-device test of this exact root.

All 49 offline tests pass. No phone writes, partition changes, shared build
server use, or publication. Next: test this exact root's deployment using a
VM-specific UKI without changing its userspace, resolve ESP capacity (the
~98 MiB UKI exceeds last-known ~43 MiB free), and then plan partition-scoped
installation. Private firmware coverage and hardware functionality remain
unproven beyond the earlier diagnostic. Full instructions/evidence:
`pocketblue/tests/README.duo2-phone-pb3.md`.

### Exact phone-root VM validation and GitHub publication (2026-09-24)

Validated the exact phone userspace root in a separate copied VM disk set at
`artifacts/pocketblue-phone-pb3-vm`. Only the UKI hardware/console settings
changed for QEMU, with multi-user.target selected by cmdline. Independent OCI
import matched the phone root digest `79fe771f...f48e54e`. `bootc upgrade`
completed and normal reboot selected manifest
`sha256:efe6aa180d4a7fc1b7d1d51c60e65141d9d0e9578d0db4f46d64f11f70bc99c6`,
with the expected full digest and missingVerityAllowed=false.

Root and felix public-key SSH, UID/group/home/key permissions, locked password,
SELinux Enforcing and firewalld FedoraWorkstation passed, including firewall
reload and inet FIB/NetBIOS helper checks. No failed services or kernel AVC
denials. Early initramfs group-resolution, policy-version and BPF LSM warnings
remain documented in the image README; this is not warning-free hardware or
graphical-session validation. The VM shut down cleanly (QEMU exit 0, all
filesystems detached). No phone connected or modified; no shared server used.

All 49 offline tests pass. Source-only commits pushed to each GitHub fork's
`surface-duo2` branch:

- pocketblue: `ca7bda4` — Add Duo 2 image validation
- pocketblue-packages: `5831c65` — Add Duo 2 packages

Both worktrees are clean. No private images, firmware binaries, credentials
or SSH keys were included. No pull request or release was created. Remaining
phone-install gates: ESP capacity, firmware coverage, live partition identity
and partition-scoped installation; GNOME and hardware tests follow deployment.

### Phone firmware preflight and partition image export (2026-09-24)

Phone reconnected in pmOS at 172.16.42.1; host key matches saved 192.168.1.146
identity. ESP/root UUIDs unchanged. Battery charged from 10% to at least 57%;
no reboot, partition writes or ESP cleanup on the phone. Live ESP free 42.6 MiB.
Fresh full private ESP backup and extracted r53/r62/r65 backups are under
`artifacts/pocketblue-phone-preflight`; checksums in the image README.

Recovered missing working WCN6855 hw1.1, modem, SLPI/CDSP, IPA and Bluetooth
firmware privately; supplied required uncompressed files because pb3 has no
compressed-firmware support. Built `pb3-fw1` root/UKI with a new independently
OCI-verified digest, then completed clean bootc installation into a fresh local
builder disk. Exported root-only raw and Android sparse images plus separate
EFI files at `artifacts/pocketblue-phone-flash-fw1`. Sparse round-trip equals
raw byte-for-byte. No GPT or whole ESP in the export. All 56 offline tests pass.

Separate VM clone boots the fw1 root; root/felix SSH, firmware baseline,
SELinux enforcing, firewalld and no failed units verified. The user interruption
stopped only this test clone uncleanly; restart recovered it. Pristine export
source was already shut down. Final check exposes a blocker: ESP is not mounted
automatically and bootctl cannot find it. Add explicit, identity-bound mount
provisioning (GPT auto discovery stays disabled), retest and regenerate artifacts
before phone flashing. Details: `pocketblue/tests/README.duo2-partition-image.md`.

New source changes remain local/uncommitted. No firmware artifacts published.
Next user decision is removal of backed-up r53/r62/r65 recovery payloads (~232
MiB), preserving current pmOS, Project Mu, Qualcomm partitions and RAM recovery.

### Explicit ESP mount resolved locally (2026-09-24)

Phone disconnected; all work remained local. Added the idempotent
`tests/provision-duo2-esp` helper, refusing unknown existing fstab content and
symlinks. It provisions the verified ESP UUID at `/boot`, using restrictive
vfat options, without changing the composefs root or UKI. Export verification
now requires that mount configuration. All 59 offline tests pass.

The fw1 VM mounted the ESP successfully, then rebooted with the mount present:
`bootctl --print-esp-path` returns `/boot`, SELinux stays enforcing, no units
failed, and bootc reports the expected verity-enforced root. VM powered off
cleanly. Evidence: `artifacts/pocketblue-phone-fw1-vm/esp-reboot-check.log`.
Bootc itself supports private ESP mounts; the original missing system mount
was not proof of broken bootc upgrades. We now have predictable normal system
access as well; a future hardware update cycle still needs validation.

Applied the same metadata to a copy of the pristine builder via libguestfs,
including root ownership and `system_u:object_r:etc_t:s0`, keeping original
artifacts intact. New export directory:
`artifacts/pocketblue-phone-flash-fw1-espfix`. Its root has an empty machine-id
and no generated SSH host keys. The original fw1 export is superseded.
See the partition-image README and artifact checksums for verification results.
No phone writes, ESP cleanup, commits or pushes in this step.

### Phone ESP prepared for espfix installation (2026-09-24)

User approved continuation at 35% battery; live check reported 36%, charging.
Reconfirmed ESP/root UUIDs and PARTUUIDs. All 12 r53/r62/r65 recovery payloads
and entries matched independently checked host backups. Removed exactly those
obsolete files, then copied the verified fw1 phone UKI and installer boot entry
to the existing ESP. On-device SHA256 checks passed. Remaining ESP free space:
124,116 KiB (about 121 MiB). Files removed are recoverable from
`artifacts/pocketblue-phone-preflight/esp-archive` and the full ESP backup.

Current pmOS boot files and root, both RAM diagnostics, EFI bootloader,
Project Mu, GPT and Qualcomm partitions remain unchanged. `loader.conf` still
defaults to `pmos.conf`, timeout 15. New entry `bootc_fedora-44-1.conf` must not
be selected yet: the Pocketblue root has not been written. Next, manually boot
`Pocketblue COPR pb1 RAM diagnostic (UKI test)`, verify RAM root and that sda9
is unmounted, and reconfirm exact partition identity before replacing pmOS root.
EFI one-shot selection is unreliable on this firmware; use the visible menu.

### Pocketblue root written and verified (2026-09-24)

User booted the UKI RAM diagnostic; verified pb1 marker, pinned diagnostic SSH
key, RAM root, no mounted internal partitions or swap, exact sda9 PARTUUID and
210,636,408-sector size. Battery 63%, charging. Activated the existing host
diagnostic USB profile. Transferred existing Fedora aarch64 dd/sha256sum/zstd
to RAM only and verified their hashes (recovery does not include those tools).

Streamed the espfix raw image through zstd/SSH to **sda9 only**, fsynced, then
read all 19,325,255,680 bytes back using direct I/O. SHA256 matched
`c9329bf788ba98e73e0cfc78edd2a18e2644154c68e9d43bfb57bc385df9fc48`.
Log: `artifacts/pocketblue-phone-preflight/root-write.log` ends with
`POCKETBLUE_ROOT_WRITE_AND_READBACK_OK`. pmOS root is now replaced, not a
working fallback. New root UUID is `0a779a18-7375-4429-9699-4047461af10e`,
label `pocketblue_root`; physical partition identities unchanged.

Mounted ESP, verified phone UKI/entry hashes again, set default to
`bootc_fedora-44-1.conf` with timeout 15, and unmounted it. Both RAM diagnostic
entries remain. Reboot requested; USB disappeared. First installed hardware
boot and access still pending. Qualcomm/Project Mu/GPT untouched. Filesystem
growth to fill the 100.4 GiB partition has not been performed.

### First installed hardware boot reached GDM (2026-09-24)

USB returned after first-boot delay; root key-only SSH works with the freshly
generated host key pinned in `artifacts/pocketblue-phone-installed/known_hosts`.
Kernel pb3, expected composefs command line and `verity=require` root confirmed.
SELinux Enforcing; `/boot` mounted automatically and bootctl finds it. GDM,
sshd and firewalld are active; a GDM greeter session exists. Visual confirmation
and first desktop login still needed; felix password intentionally remains locked.

Two integration issues surfaced, not fixed yet:

- `surface-duo2-sensor-state` fails because the private sensor registry seed at
  `/usr/share/qcom/sm8350/Microsoft/surface-duo2/sensors` is absent. The fw1
  firmware payload did not supply this separate userspace data.
- `bootc status` fails parsing legacy ESP entries with `Missing 'version'
  value`. VM ESP had no pmOS/RAM rescue entries and did not expose this case.
  Preserve RAM recovery while resolving bootc's handling of mixed entries;
  do not claim hardware upgrades work yet.

Saved first boot status/errors under `artifacts/pocketblue-phone-installed`.
Also observed Bluetooth firmware timeout and audio routing error; hardware
functionality remains to be validated. No SELinux or firewall disabling.

### USB DHCP and initial touch recovery (2026-09-25)

Phone USB NCM enumerated, but host DHCP could not obtain an address. After
temporarily assigning 172.16.42.2 and waking the phone, SSH worked with the
existing installed-system key. FedoraWorkstation default zone omitted the
DHCP server service. Added a dedicated `duo2-usb` zone bound only to `usb0`,
allowing DHCP and SSH. Retested with ordinary host DHCP: OFFER/ACK observed,
172.16.42.2 assigned and SSH works. Firewall and SELinux remain enabled.
Backported the zone into both desktop/system-access build recipes and added
a scope regression test. These source changes are not yet rebuilt into an image.

No touch workers were running: the staged input package requires explicit
opt-in and deliberately suppresses generic D6 handling. Additionally, the
controller vanished after suspend at uptime 32:25 (zero SPI header, recovery
aborted). Rebinding only `spi0.0` to `spi_hid` recreated hidraw0. Added the
experimental input marker, started all three workers, and added the input target
to multi-user.target. Left/right touch and pen uinput devices now exist; workers
remain active. User validation of actual touch/mapping is pending.

Temporary 15-minute sleep inhibitor `duo2-input-test-awake.service` protects this
test window; it expires automatically. Suspend recovery is **not fixed** by this
manual rebind. No automatic hardware reset hook or permanent sleep disable was
added. Runtime evidence: `artifacts/pocketblue-phone-installed/input-usb-recovery.log`.

Touch mapping follow-up: user reports touches far left. GDM Mutter reports one
2688x1892 tiled monitor, DSI-1, scale 2, transform 0; each D6 touchscreen has
84x120 mm physical dimensions and no output/calibration properties. Installed
`pocketblue/tests/duo2-tiled-touch.rules` as a controlled dual-panel-only test:
both map to DSI-1, left X uses scale 0.5, right X uses scale 0.5 plus offset 0.5.
Recreated only the two touch workers so libinput rereads properties. This is
not yet a topology-switching integration; user verification is pending.

User confirms right touch mapping works, left has no response. A prompted
60-second read-only capture found 879 raw right heatmaps (0x0a), 30 right
contact starts/ends, but no left heatmaps (0x3c) or left virtual events.
This failure is upstream of compositor mapping. Both workers remained running
without restarts. Restarted only the left worker to re-arm its panel mode;
user test pending. Concurrent feature-report initialization is a hypothesis,
not yet established. Log: `touch-counts-left-right.log` in installed artifacts.

Left-only worker restart did not restore touch according to the user. Feature
GET showed both 0x05/0x41 in mode 1. Used existing `d6-hidraw-feature.py` to
issue left-only 0x41 mode 2 (2 bytes), wait 3 seconds, then mode 1 (186 bytes),
matching the earlier proven attach sequence. SET lengths were accepted; immediate
GETs reflected preceding modes, so they must not be treated as synchronous
completion confirmation. Right-panel mode/mapping unchanged; physical retest
pending. No new persistent initialization workaround applied yet.

Direct left-only mode sequence also failed according to the user. Next test
stopped all three workers, unbound/rebound only spi0.0, waited for HID readiness,
then started left, waited four seconds, right, waited four seconds, then pen.
All workers active and both feature modes read 1 afterward. Mappings unchanged.
Physical validation pending; do not claim initialization ordering as the cause
without a successful test. Temporary ten-minute sleep inhibitor used for this
test (`duo2-touch-reset-awake.service`). Sysfs ready contains the word `ready`,
not numeric 1; the test's bounded wait therefore ran to its 30-second limit.

Fresh prompted kernel/userspace capture after the missed run now shows both
streams: left 0x3c = 2,181 reports with 102 virtual contact starts/ends and
1,189 frames; right 0x0a = 1,401 reports with 46 contact starts/ends and
914 frames. Kernel and hidraw counts agree exactly. Left streaming therefore
recovered by this test, despite the earlier visual report of no response;
do not conclude which reset/timing change caused recovery. Debug logging was
disabled again. File: `touch-kernel-left-right-retry.log`. User confirmation of
left-panel UI response still needed before calling touch fixed.

User confirms **both panels were unresponsive in the UI during that capture**.
Raw reports and virtual contacts therefore do not establish end-to-end touch
success. Next inspect compositor input delivery, mapping and session/display
state before further controller resets. At the follow-up check the USB gadget
was absent from host enumeration and SSH timed out, so live diagnosis requires
the phone to be reconnected/awake. No additional mapping changes made.

Phone returned after waking. HID disappeared again and iptsd workers were
retrying with zero D6 devices. GDM was also logging repeated offscreen texture
allocation failures (starting at uptime 1:23:37); GPU GMU bandwidth-vote timeouts
occurred later at 1:30 and 1:59. These logs do not establish a single shared
cause. Saved full GNOME and filtered kernel logs under installed artifacts.
With no logged-in desktop session, recovered SPI-HID, started workers
sequentially and restarted GDM. New greeter PID 9084, all input workers active,
both DRM outputs enabled; no texture-allocation failure in the new startup log.
A 15-minute sleep inhibitor `duo2-compositor-test-awake` covers the test window.
User verification of visible response remains necessary; no permanent suspend
fix or mapping adjustment made in this step.

## Installed pen charging, modem and sensor recovery (2026-09-25)

User confirmed touch works on both panels after the preceding recovery. Touch
mapping and workers were not changed during these checks.

- Pen charging was disabled. Wrote `enabled` to
  `/sys/devices/platform/pen-charger/state` and verified readback. This is a
  runtime setting, not yet a boot default; charging LED and pen battery recovery
  still need user confirmation.
- Firmware/modem QRTR services were present, but ModemManager had missed the
  modem. Restarting ModemManager discovered `qrtr0` with `rmnet_ipa0`; modem 0
  now reports `locked`, unlock required `sim-pin`. No PIN was guessed or sent,
  no APN was changed and no data connection was attempted. Startup discovery
  reliability remains unresolved; a service restart is only a recovery.
- Sensor startup lacked both the private firmware root and registry seed.
  Copied the locally backed-up SDSP payload into
  `/var/lib/surface-duo2/firmware-test/sdsp`, with private sensor data alongside.
  `/etc` drop-ins redirect the seed and daemon root there while preserving the
  writable registry at `/var/lib/surface-duo2/sensors`. These are live diagnostic
  provisioning changes, not yet included in a rebuilt image. No blobs committed.
- The first copied registry layout was too deeply nested and lacked
  `sensors/sns_reg.conf` and `sensors/sns_reg_version`. Two SLPI sensor-PD crashes
  occurred; stopped the services before correcting the layout. Registry records
  now reside directly in `sensors/registry`, backed-up version at
  `sensors/sns_reg_version`, Android sensor config at `sensors/sns_reg.conf`.
  The original nested copy was retained. SLPI subsequently stayed running and
  published SSC service 400 at QRTR node 9. `/dev/fastrpc-sdsp` appeared on start.
- SELinux audit identified `iiosensorproxy_t` denied `qipcrtr_socket create`.
  A narrow self-socket CIL policy fixed access without disabling enforcing.
  Live module installed at default local priority; package source now includes
  install/uninstall integration at RPM policy priority. Six integration tests
  and spec expansion pass; updated RPM/image not built or published yet.
- `HasAccelerometer=true`; diagnostic `monitor-sensor` reported `face-up` with
  orientation undefined while flat, and sample logs showed acceleration near
  (0, 0, 9). Physical GNOME rotation/direction still needs verification.
  Added the explicit experimental-sensors marker and multi-user service want.
  Temporary debug drop-in moved out of the unit directory; normal logging
  restored. Suspend/resume behavior is not yet validated.
- Additional audit denials for passwd read and DAC capability checks were
  observed; no extra permissions granted because sample delivery worked.

Local diagnostic drop-in copies and marker are retained under
`artifacts/pocketblue-phone-installed/`. The read-only `/usr`, boot image,
partition layout and working input configuration were not changed.

### Modem disappears after sleep (2026-09-25 follow-up)

User confirmed autorotation and pen input (after charging in the external
cradle). On-device pen charging remains unverified: no charging LED despite
the enabled sysfs state. Mobile network appeared in Settings, then vanished
after sleep.

At inspection the phone had rebooted (boot ID
`6900a5214f814942a2a0cfeafd5ab1fe`); ModemManager was active with no modem,
while modem remoteproc and its QRTR services were present. Previous boot logs
show resume at 08:57:30 followed by `qcom-soc: not supported by any plugin` at
08:57:34. Thus startup and resume both exhibit discovery failure. No modem
firmware crash was identified in these checks.

Restarted ModemManager only. It rediscovered QRTR, created the qcom-soc modem,
and reached the SIM-locked state. No SIM credentials, APN, touch configuration,
or firmware were changed. This remains recovery, not a durable suspend fix.
Also corrected the earlier limited crash count interpretation: the full prior
boot journal contains additional SLPI retry crashes during the incomplete
sensor-registry test, not just the two initially observed.

### Unlocked SIM cannot enable radio; rotation stalls (2026-09-25)

PIN1 unlock succeeded, but MM enable failed with QMI `DeviceNotReady` (52),
modem offline, no registration. PIN2 was reported but modem was `disabled`,
not SIM-locked; no PIN2 attempts made. Wi-Fi had been disabled for the test.
The existing `Default` GSM profile has autoconnect off; APN unchanged.

Found `modem_pr` present but no tqftpserv binary/unit/package. Downloaded
Fedora 44 aarch64 tqftpserv 1.2-1 and verified its RPM signature. Temporarily
extracted its binary to `/run/duo2-tqftpserv` and started
`duo2-tqftp-test.service` with StateDirectory=tqftpserv. The initial var_run_t
label kept it in init_t and blocked QRTR; labelled this temporary binary bin_t
to match the distro's intended `/usr/bin/tqftpserv` label, then service started.
SELinux remains enforcing. Added package and service enablement to the desktop
image recipe; 37 image tests pass. Live daemon is temporary until reboot.

Starting TFTP alone did not clear DeviceNotReady. Restarted only the verified
modem remoteproc with ModemManager stopped, then restarted ModemManager after
eight seconds. TFTP received requests; only optional ota_firewall/ruleset
missing-file messages seen initially. Connectivity not yet proven.

For rotation, SLPI and proxy remained active, HasAccelerometer true, orientation
normal, and user orientation-lock false. Sent the supported SIGUSR1 to rearm
claimed SSC subscriptions without replacing the D-Bus owner or desktop.
Service stayed active; physical rotation response still needs confirmation.

The modem-only restart then failed: repeated MPSS crashes with
`ipa_hwp_init.c:420 ... didnt rx any ind frm HWP` and QMI endpoint hangups.
Stopped ModemManager and disabled automatic recovery for the modem remoteproc
for this boot, then requested stop to end the crash loop. A cold-start test
with TFTP provisioned at startup is required; do not repeat modem-only resets.
The runtime `/run` TFTP binary/unit will not survive reboot, so provision it
persistently or deploy the corrected image before that test. No reboot yet.

Rotation follow-up: user reported SIGUSR1 did not restore visible rotation.
However a read-only monitor subsequently saw `normal -> right-up` and tilt
`face-up -> vertical` before restarting the proxy. Thus a dead SSC stream is
not established. Restarted only iio-sensor-proxy with brief debug logging;
fresh samples near (-9, 0, 0), two ClaimAccelerometer calls and an emitted
right-up event were observed. Mutter PanelOrientationManaged=true and user
orientation-lock=false. Restored normal logging via removal of the temporary
drop-in from the unit directory and proxy restart. No GNOME restart or input
mapping change. Physical desktop rotation response still needs verification.

User then confirmed autorotation works again. Proxy restart recovered this
instance; root cause and repeatable suspend/resume reliability remain open.

### Persistent TFTP preparation and reboot (2026-09-25)

With user approval installed the verified Fedora tqftpserv binary to the
writable `/usr/local/bin` (resolves under `/var/usrlocal`), restored its expected
bin_t label, and enabled `/etc/systemd/system/tqftpserv.service`. Local unit
copy: `artifacts/pocketblue-phone-installed/tqftpserv-local.service`; runs before
ModemManager, uses StateDirectory=tqftpserv, conflicts with the old transient
test unit. Stopped the transient unit and verified the persistent unit active
and enabled, and binary SHA256
`817d3b3b85b4c072c551dac4c6c9e427339be2f48e41a04f7b40f071000f4808`.
Unit verification passed, SELinux enforcing unchanged. This local override
must be retired when the rebuilt image supplies the distro binary/unit.

Added a regression check for image package inclusion and service enablement;
38 image tests pass. Requested `systemctl reboot` from boot
`6900a521-4f81-4942-a2a0-cfeafd5ab1fe`, battery 89%. SSH disconnected; subsequent
USB SSH checks timed out and the phone was absent from USB enumeration.
Post-reboot modem/GUI state is unverified; awaiting the user's screen check.
No bootloader, partitions or read-only system files changed.

User confirmed the phone returned after a longer boot. Boot ID
`0a900306-c74f-43d1-96cf-c04bfcca4fee`: persistent TFTP, ModemManager and sensor
proxy active; modem remoteproc running without observed IPA restart crashes.
After the user unlocked PIN1, modem successfully entered online, registered
home and attached packet service. DeviceNotReady is cleared on this boot.
TFTP created writable `mcfg.tmp`. Activated the existing `Default` profile
without altering its APN or autoconnect setting (still off). IPv4 bearer on
qmapmux0.0 connected; IPv6 attempt failed with ip-version-mismatch. HTTPS to
example.com explicitly bound to qmapmux0.0 returned HTTP 200, with Wi-Fi and
USB left connected. SELinux remains enforcing. Thus actual mobile IPv4 data
is verified, not just modem visibility. Suspend/resume remains untested with
this corrected startup and persistent TFTP service.

### Controlled suspend failure (2026-09-25)

Baseline cellular-bound HTTPS returned 200, modem connected, SSC active.
After the user-approved suspend test, user reported touch and rotation absent.
Logs show deep suspend/resume at 16:42:31/38, then two additional short cycles
at 16:44:06/10 and 16:44:44/48. SPI-HID returned zero headers, aborted as
unresponsive and removed hidraw; all input workers were retrying with no D6.
ModemManager also had no modem. Sensor proxy remained active but reported its
old orientation. Logs preserved in installed artifacts as
`suspend-modem-sensors-failure.log`, baseline in the matching baseline log.

Recovered without desktop or modem-hardware reset: 15-minute sleep inhibitor
`duo2-recovery-awake`, stopped input target/workers, verified spi_hid binding,
unbound/rebound spi0.0, waited for ready, started left/right four seconds apart
then pen/target. Restarted proxy and ModemManager. hidraw0 returned and all
input workers active, HasAccelerometer true. Physical recovery awaits user.

Reference device-r55 contains ordered input/sensor sleep hooks, but the migrated
input package explicitly omits suspend integration. Port the relevant lifecycle
with Fedora/SELinux validation; do not blindly copy the legacy helper's GPU,
Bluetooth, runtime masks or forced termination behavior. Manual recovery and
the temporary inhibitor are not a completed suspend fix.

Follow-up at uptime 1h32: user reported another automatic sleep and repeat
input/rotation failure. The 15-minute inhibitor had expired (inactive).
Repeated the bounded SPI rebind/sequential worker recovery and restarted only
proxy and ModemManager. Input ready and three workers/proxy active again.
Created transient `duo2-porting-stay-awake.service`, holding a block-mode sleep
inhibitor with `sleep infinity`. No automatic timeout; release with
`systemctl stop duo2-porting-stay-awake` before a deliberate sleep test.
It also disappears on reboot; it does not disable GNOME blanking/locking.
No new sleep test or desktop restart performed.

Adaptation boundary for next change: preserve which experimental workers and
services were active; stop input before kernel suspend; rebind only verified
Duo 2 SPI-HID on resume and restart workers in order; restart the proxy for the
currently observed stale claims, and recover MM discovery without resetting
MPSS hardware. Keep hook opt-in and preserve rollback. Do not import the old
helper's GPU, Bluetooth or forced-kill logic without separate evidence.

At 17:59 user reported initially unreliable recovered touch then no response.
Unlike the earlier resume failure, sleep inhibitor remains active, SPI ready,
hidraw0 present, all three iptsd workers active/waiting in hidraw_read, and no
new SPI abort after the 17:56 rebind. GNOME repeatedly logs `Argument descendant
may not be null` in keyboard.js maybeHandleEvent called by unlockDialog's
captured-event handler. This suggests a compositor/lock-screen input issue but
does not prove touch delivery. Saved logs to touch-stall-gnome-lockscreen.log.
Staged the read-only touch counter in /run; awaiting explicit user readiness
before comparing raw and virtual touch events. No controller or desktop reset
performed for this new failure.

User-approved 60-second read-only capture completed: left raw 935, virtual
contact starts/ends 47/47 with 445 frames; right raw 862, contacts 51/51 with
419 frames. Saved touch-stall-counts.log. Thus both raw and virtual paths
delivered contacts during the reported nonresponsive UI, without rebind.
GNOME subsequently logged disposed Keyboard object accesses, invalid infinite
translation-y and closure refcount assertions. User Wayland session is active
and unlocked. These strongly implicate Shell input/OSK handling, though the
underlying trigger is not yet isolated. Sleep inhibitor remains active.
Do not restart GDM/terminate the logged-in session without the user saving work
and approving it; no desktop restart performed during this capture.

### Build server source recovery (2026-09-25)

User reported build server available. Read-only checks found
`tux@192.168.1.250` reachable (work-vm), low load and no detected build or Codex
process. `felix@cool-pi` timed out. No remote builds or checkout writes.
`/home/tux/pmaports` HEAD b3469c8461 has extensive local changes; copied its
working tree into `artifacts/pocketblue-server-snapshot-20260925`, not just HEAD.
Snapshot covers device/kernel, iptsd, libssc, iio-sensor-proxy, hexagonrpcd,
ssc-hinge-iio, Mutter and gnome-settings-daemon. Excludes .stage/src/pkg,
archives/APKs and proprietary firmware packages.

Versions: device r58, kernel 7.2_rc7-r69, iptsd 3.1.0-r33, libssc 0.4.4-r60,
proxy 3.9-r60, hexagonrpcd 0.4.0-r104, hinge 0.1-r4, Mutter 50.4-r8.
Active iptsd and proxy patches match migrated sources. Extra iptsd patches
0005/0006 are NOT in the server APKBUILD source list; do not activate blindly.
Libssc adds optional LIBSSC_SUID_INDEX selection; hinge adds uinput support.
The newer sleep helper preserves activating/reloading sensor service intent
across sleep, unlike local r55 reference. Hexagon custom patches match.
Full kernel/desktop/integration comparison pending; snapshot not deployed.

User explicitly approved restarting GDM. Saved the old Shell log to
`gnome-before-approved-gdm-restart.log`, then restarted GDM at 19:41.
New greeter Shell PID 9844 initialized the GBM renderer and Wayland display;
GDM, three iptsd workers and the non-expiring sleep inhibitor all active.
No keyboard-disposal error in the inspected new startup log. Existing libwacom
Width/Height unit warnings remain. Awaiting user login/touch verification;
no claim yet that the underlying Shell issue is fixed.

## September 27–28: hook tests and boot-time D6 recovery

Prepared opt-in input/proxy suspend hook locally, not deployed. Eight mocked
tests cover no-op without opt-in, retry intent, saved-reader restoration,
stale recovery state, wrong driver, readiness timeout, rollback and invalid
unit lists. Tightened recovery to stop readers before transport rebind and
retain failed recovery state. RPM spec expansion and diff checks pass.
Hardware/SELinux validation is pending; no suspend requested.

On Sept 27 and again Sept 28, fresh boots had no hidraw device and iptsd workers
retrying. Sept 28 boot ea6957fb-c1e6-4c9a-80c3-b085d95c4ccb logs show firmware
reset/report-descriptor timeout around monotonic 29s, abort by 31s, before
iptsd first starts at 43s. This particular failure predates the daemon.
Saved input-coldboot-failure-20260928.log. Recreated indefinite temporary sleep
inhibitor, stopped target/workers, verified driver, unbound SPI, waited one
second, rebound, waited for ready and started workers sequentially. hidraw0
returned, ready and all three workers active. No GDM restart or server access.
Visible touch recovery needs user confirmation; boot-time root cause remains
open. Candidate sleep hook cannot explain the failure: it is local-only.

User confirmed Sept 28 recovery restored touch. Build server availability was
reconfirmed: work-vm at tux@192.168.1.250 reachable, low load, no detected build
or Codex process. No job started and no shared checkout modified. Server HEAD
and all three SPI-HID patch hashes (0003/0005/0008) match the Sept 25 local
snapshot, so there is no newer server-side SPI-HID fix to pull automatically.
Initial code inspection identifies reset/descriptor work and synchronous
request handling as investigation points, not a proven root cause.

Prepared isolated kernel candidate `0028-spi-hid-defer-probe-irq.patch`:
probe registers IRQ before VDD/reset and previously enabled it immediately;
the candidate uses IRQF_NO_AUTOEN then enables after reset release/settle,
matching the existing recovery path's intended ordering. This is a plausible
race fix, not confirmed root cause. Board IRQ is EDGE_FALLING, so initial
reset-response delivery while masked needs hardware validation.
Zero-fuzz dry-run succeeded; local isolated driver module compile/link passed
against prepared arm64 build (two existing unused-code warnings). Scratch
`/tmp/duo2-spi-probe.IGXvcp`. Patch remains separate from current RPM and kernel
baseline; no phone writes, module loading, reboot or remote build performed.

### pb4 build started (2026-09-28)

Integrated probe-IRQ candidate as Source8 after the consolidated baseline,
bumped kernel release/config to 7.2.0-rc7-duo2-pb4 / RPM release 4, updated SRPM
helper, checksums and tests. Six kernel packaging tests, spec expansion and
input checksum verification pass. SRPM generated at
`/tmp/duo2-kernel-rpm.JCVjYp/SRPMS/kernel-surface-duo2-7.2~rc7-4.fc44.src.rpm`.
Existing image recipes remain pb3; no deployment or boot-default changes.

Rechecked server: idle, but only ~15 GiB free and no standalone cross-compiler
or container command found. Left it untouched. Started local eight-job build
in a separate source/output tree at `artifacts/pocketblue-kernel-pb4` using the
existing cross compiler, config merge and matching hinge module. Script
`build-local.sh`, log `build.log`; terminal marker PB4_LOCAL_BUILD_COMPLETE
indicates success. Exec session 54987. Build in progress at handoff, not yet
validated or installed. Do not run a second build in that output directory.

Continuation preflight: USB SSH is reachable on pb3, SPI-HID reports `ready`,
and all three iptsd workers plus the stay-awake inhibitor are active. Read-only
ESP inventory confirms 122 MiB free, with the current 160,393,216-byte UKI,
both RAM rescue forms and legacy pmOS files still present. No files removed;
do not overwrite the working UKI or assume space for a second full UKI.
The root backing filesystem has 79 GiB free. Preserved local pb3-fw1 image
stages are available for a future matched root/kernel/initramfs rebuild.

All 32 package tests pass. Added a private, read-only post-build verifier at
`artifacts/pocketblue-kernel-pb4/verify-local.sh`; syntax checked, artifact
checks await build completion. It requires the completion marker and checks
release, required config, ARM64 ELF, Duo DTB and matching hinge/firewall module
vermagic. Full build continues without reported compile errors. No deployment,
reboot, GDM restart or input recovery was performed during this continuation.

### pb4 payload and private root assembled (2026-09-28)

Full local build finished; `verify-local.sh` passes. Kernel SHA256
`4c7cbfbc96c34f0a0e7002b35c4013089cce4d8584c5e32145f1a8fb651af4af`.
DTB matches the saved working phone DTB. Updated the build checker and staging
helper to accept an explicit expected release (legacy pb1 default retained).
Staged stripped modules, hinge module, kernel and DTB under
`artifacts/pocketblue-kernel-pb4/payload`; depmod produced no diagnostics.
All 32 package tests still pass.

Built `localhost/duo2-local-kernel:pb4` from preserved desktop-account:pb3-fw1.
This is a PRIVATE diagnostic root with an unowned local kernel payload, not a
signed RPM release. Recipe `artifacts/pocketblue-kernel-pb4/Containerfile.local-kernel`
removes the old RPM and its separately generated initramfs inside the disposable
image only, then installs the matched pb4 tree. Original pb3 images unchanged.
New initramfs build is running in exec session 40640; log
`artifacts/pocketblue-kernel-pb4/initramfs-build.log`, output tag
`localhost/duo2-system-initramfs:pb4-local`. Firmware preflight passes; dracut
printed a missing syslog logger diagnostic and remained active. Do not treat
this as a completed bootable image: split-root OCI digest, UKI assembly,
independent digest/payload verification and deployment remain pending.

Phone remains on pb3, battery 100%. ESP has 127,094,784 bytes free. Backed up
legacy `/boot/vmlinuz`, `/boot/initramfs`, `/boot/sm8350-microsoft-surface-duo2.dtb`
and `/boot/loader/entries/pmos.conf` into
`artifacts/pocketblue-kernel-pb4/legacy-pmos-esp.tar` (successful tar/list check),
SHA256 `df0eef5cbb8cd15d10d160992599f7a3de2d0dbad0530e7fa01e6d506437c7fc`.
These legacy files occupy ~77 MiB; removing them could permit a second full UKI
without removing current pb3 or either Pocketblue RAM rescue. No phone files
removed yet; request agreement before cleanup, check archive member hashes
against the live files, and recheck final UKI size before any deployment.

### Legacy ESP cleanup authorized; pb4 assembly (2026-09-28)

User approved removing those four legacy pmOS files. Matched each archive
member's SHA256 against its live source, verified pb3 was running and rescue
payloads existed, then removed exactly `/boot/vmlinuz`, `/boot/initramfs`,
`/boot/sm8350-microsoft-surface-duo2.dtb` and `/boot/loader/entries/pmos.conf`.
They are recoverable from `legacy-pmos-esp.tar` above. No other files removed.
After sync, ESP free space is 208,023,552 bytes; default remains
`bootc_fedora-44-1.conf`, timeout 15. Both rescue forms and Project Mu intact.

Initramfs build completed; bootc lint 13 passed, 1 skipped. Split root tag
`localhost/duo2-phone-root:pb4-local`, exported to
`artifacts/pocketblue-kernel-pb4/root-oci`. Imported using
`bootc internals cfs -- --repo /repo oci pull oci:/source phone-pb4-local-root`
in the tools container, with the existing calculation repository mounted.
Then `oci compute-id --bootable phone-pb4-local-root` yielded
`c7421e88f042b0f1a3469277c69456ece5ceae34d21db39900389648fb0f2a3795f90163b0c063caf2ac719e961922de2f405f40326106517cf2206395b863b8`.
Using this explicit digest and kernel version to build the system UKI recipe,
tag `localhost/duo2-phone-candidate:pb4-local`; exec session 99473,
log `artifacts/pocketblue-kernel-pb4/uki-build.log`.
No candidate deployed, boot default change or reboot yet. Final independent
export/digest and embedded payload verification still required.

UKI assembly subsequently finished: `localhost/duo2-phone-candidate:pb4-local`
image ID `eed7c1b3228a82aef7f01561fbbdb5a83d40942a65632c82aa55f87b751c92e1`.
Exported `artifacts/pocketblue-kernel-pb4/pocketblue-pb4.efi`, 160,382,976 bytes,
SHA256 `26ca544d85b47e69442f7b989c6a17e8f180b28a9318d85de1ee2bbccfb93bba`.
Embedded payload verification passed (see `uki-audit.json`); version pb4 and
phone command line embed the split-root digest above. All 38 image tests pass.
Final OCI export started in session 93742 to `final-oci`; verify its bootable
digest independently before deployment. This UKI fits the now-free ESP with
47,640,576 bytes nominal headroom before FAT allocation overhead. Still no
candidate copied to phone or boot entry changes.

Final OCI export/import completed; independently recomputed bootable digest
matches `root-digest.txt` byte-for-byte (`final-digest.txt`, cmp exit 0).
Manifest `sha256:5a261ae54fe97beae732678da7f268c74806c87870ded007f8a8fdbf18e2779c`.
Read-only container smoke checks passed: graphical target, enabled SSH and USB
network services, enforcing SELinux configuration, matching pb4 payloads, no
pb3 module tree and no VM console unit. Removed only the two temporary local
export containers; images and all artifacts retained. Candidate ready for
deployment-path validation; no pb4 hardware result is claimed. Private raw
kernel payload remains unowned by RPM (diagnostic-only caveat above).

### pb4 update-path VM test started (2026-09-28)

Phone still on pb3; `bootc status` still fails parsing rescue `.conf` entries
with `Missing 'version' value`. Source review shows every `.conf` is parsed,
then migration logic assumes it describes a managed deployment; simply adding
version lines is not a demonstrated safe fix. No phone boot entries changed.

Copied the stopped fw1 VM disks (reflink/sparse copy, not hardlinks) into
`artifacts/pocketblue-phone-pb4-vm`. Added `phone-pb4` launcher case; original
VM disks untouched. Built `localhost/duo2-phone-vm:pb4-local` with QEMU-only
wrapper, exported `source-oci:candidate`, and made a separate 8 GiB read-only
source disk. Independent OCI import confirms its bootable userspace digest is
identical to the phone pb4 candidate. All 38 image tests still pass.

VM is running in exec session 43646 with loopback-only SSH port 22023 and no
phone/host-disk passthrough; trusted key file is the source fw1 VM known_hosts.
Initial copied system booted pb3 with enforcing configuration and valid bootc
status. Copied the phone's two rescue *entry texts only* into the VM: reproduces
the missing-version failure. Private bind mount of a managed-only loader view
(`status-managed.sh`) did NOT solve it; bootc still sees underlying ESP entries.
Do not deploy that diagnostic wrapper as a workaround.

Moved those test entry files into `/var/tmp/pb4-rescue-entries` in VM only,
mounted `/dev/vdc` read-only at `/srv/source`, started `bootc upgrade` (session
94675, log `upgrade.log`). At this point it printed unsupported-local-OCI
transport messages while still running; outcome not yet established. Finish
upgrade/finalization, restore the two entry texts, test the VM boot and retain
evidence before proposing any equivalent rescue-entry handling on the phone.
Real phone rescue options are still present and available throughout.

At the latest check (~6 minutes into the VM upgrade), process 1450 remains
active. Read I/O increased from ~4.3 to ~6.4 GB, so this is not evidence of a
stalled command. It has imported the expected pb4 composefs image, but has not
yet created the new `/sysroot/state/deploy` directory. Only the two local-OCI
lookup warnings are logged so far. Exec session 94675 remains the authoritative
upgrade completion check. Do not launch a second upgrade or reboot yet.
Prepared read-only post-boot verifier `check-boot.sh` in the VM artifact folder;
it has NOT run. Recovery-entry restoration and pb4 boot validation remain
pending. Any temporary hiding of the actual phone's recovery menu entries
requires user agreement; nothing of that kind has been done on the phone.

### pb4 VM upgrade and boot passed (2026-09-28)

Upgrade session 94675 exited 0 despite the earlier local-OCI lookup warnings.
`bootc status` showed the expected pb4 root staged; manual
`bootc composefs-finalize-staged` succeeded. Final entries retain pb3 at
`bootc_fedora-44-0.conf` and select pb4 at `bootc_fedora-44-1.conf` (see
`artifacts/pocketblue-phone-pb4-vm/finalize.log`). Restored both test rescue
entries BEFORE reboot; their hashes still match the phone copies. Set the VM
default explicitly to entry 1 and rebooted normally through its EFI bootloader.

VM boot verification passed: pb4 kernel, exact expected composefs digest,
matching modules, enforcing SELinux, active SSH and firewalld, firewall state
running, mounted ESP, unchanged rescue-entry hashes and zero failed units.
Evidence `boot-check.log`, with independent final check saved to
`verified-shutdown.log` before requesting a clean VM poweroff. Phone not changed.

This validates the updated root/kernel and VM deployment, not SPI-HID or phone
hardware. `bootc status` with the restored rescue entries remains a separate
known incompatibility, not fixed by pb4. For a phone update, obtain agreement
to TEMPORARILY move only the two rescue menu `.conf` files out of the scanned
entries directory during upgrade/finalization, retain recovery payloads, then
restore entries and verify hashes before any reboot. pb3 must remain available;
select the old entry by its UKI digest, not an assumed numeric suffix. Keep the
phone on pb3 until the user is ready for an observed hardware boot.

### Authorized phone staging started (2026-09-29)

User approved staging with temporary rescue-menu hiding and explicitly no
reboot. Preflight: phone on pb3/expected root, battery 89%, 208,023,552 bytes
ESP free, ~84 GB free on backing root. Transferred exact private final OCI to
`/var/lib/surface-duo2/pb4-update-20260929/oci` by rsync. Staging script hashes
all blobs and pins the manifest before retagging its local index as `candidate`.

Script: `artifacts/pocketblue-kernel-pb4/stage-phone.py`, SHA256
`d3c49ae85786905377446f54958f5fede8642bc31675c310fea1fcb192e88279`.
Copied to that phone staging directory; do not edit/restart it while running.
Runs as `duo2-pb4-stage.service` with sleep/shutdown inhibition and durable log
`/var/lib/surface-duo2/pb4-update-20260929/stage.log` (not tied to SSH).
Separate two-hour sleep inhibitor `duo2-pb4-update-awake` covers transfer.

All OCI blob checks passed. Backed up `/boot/loader` as `loader-before.tar`,
saved both verified rescue entries under `rescue-entries`, temporarily removed
only those two `.conf` files, then started `bootc switch --retain --transport
oci /var/lib/surface-duo2/pb4-update-20260929/oci:candidate`. Same local-OCI lookup
warnings as successful VM; command still active at this checkpoint, reading
data (~5.3 GB disk I/O). No new EFI file yet. Do not issue another update/reboot.

Script finalizes the deployment, checks the exact new UKI and retained pb3,
restores recovery entries in a `finally` block, identifies pb3 by root digest,
sets both loader.conf and bootctl default to pb3, checks recovery/EFI hashes,
then emits `PB4_STAGED_PB3_DEFAULT_NO_REBOOT`. Completion and restore are NOT
yet established here: check unit status and sentinel before any next action.
Backups and source OCI are deliberately retained for recovery and auditing.

### pb4 staged on phone; reboot deliberately paused (2026-09-29)

`duo2-pb4-stage.service` completed successfully (Result=success, exit 0), ending
with `PB4_STAGED_PB3_DEFAULT_NO_REBOOT`. New installed UKI exactly matches the
verified local SHA256. pb3 UKI, RAM rescue binaries and EFI fallback loader
hashes are unchanged. Both rescue menu entries restored with original hashes.
Independent `bootctl list` confirms both rescue options and both OS entries:

- `bootc_fedora-44-0.conf`: pb3/root e6ddb623..., DEFAULT in loader.conf and EFI.
- `bootc_fedora-44-1.conf`: pb4/root c7421e88..., candidate, NOT default.

`selected` beside entry 1 in bootctl is the last boot's entry ID (which bootc
subsequently reused); it is not proof pb4 is running. `uname -r` independently
confirms the phone remains on pb3, SELinux Enforcing. No reboot was requested.
ESP has ~46 MiB free. Released only our temporary two-hour transfer sleep
inhibitor; normal user power policy restored. Stage service's inhibitor exited
with the completed script.

Evidence saved locally: `artifacts/pocketblue-kernel-pb4/phone-stage.log` and
`phone-staged-check.log`. Backups and private source OCI remain under the phone's
`/var/lib/surface-duo2/pb4-update-20260929`. Bootc's new source reference is that
directory's `oci:candidate`; do not remove it during testing. Mixed rescue-entry
`bootc status` incompatibility remains after restoration, as expected.

Next: wait for user readiness, select pb4 for an observed phone boot, verify
new kernel/root and SPI-HID readiness before asking for physical touch input.
Do not repeat the staging script: it intentionally refuses a second attempt.

### First pb4 phone boot: automatic D6 startup passed (2026-09-29)

User reported touch failed again after sleep on pb3 and was ready for the boot
test. Pre-reboot capture `pre-test-sleep-failure.log` confirms SPI-HID `not ready`,
no hidraw node, all three input workers restarting with "Expected exactly one
D6 device, found 0". Extra filtered journal capture was interrupted by reboot;
do not claim it is a complete pre-suspend kernel history.

Ran guarded `boot-phone-pb4.py` after verifying candidate UKI hash and retained
pb3/rescue entries. Selected `bootc_fedora-44-1.conf` in both loader.conf and EFI,
then requested the user-authorized reboot. USB SSH returned with original host
key. `phone-first-boot.log` confirms pb4 kernel, exact c7421e88... root digest,
SELinux Enforcing, SPI-HID `ready`, `/dev/hidraw0`, and active left/right/pen
workers. NO manual D6 rebind or worker restart used on this boot.

Physical touch confirmation still pending. One successful boot is not proof
of reliable cold boot and does not fix/validate the separate resume failure.
Started a bounded 15-minute `duo2-pb4-touch-test-awake` inhibitor to isolate the
observed startup test; release it before any agreed suspend test. Phone now
defaults to pb4; pb3 remains entry 0 and both rescues remain available.

### pb4 deep-resume test failed (2026-09-29)

User confirmed normal touch after the first pb4 boot. After the agreed deep
suspend test, touch did not return. USB SSH remained available; SPI-HID reported
`not ready`, no hidraw device, and repeated all-zero SPI headers followed by
`unresponsive device, aborting`. This is a controller/driver failure below
GNOME and IPTSD, not proof of a compositor mapping problem. pb4's probe IRQ
change does not fix resume.

Stopped input workers and tried SPI-HID unbind/bind with a one-second interval;
readiness did not recover. A second attempt with a five-second unbound interval
also remained `not ready`. These intervals are not proof that the shared power
rail physically switched off. Workers were left stopped after failed readiness
checks, not restarted against a missing device. No persistent service enablement
was changed. A temporary 30-minute sleep inhibitor protects the recovery session.

Evidence: `artifacts/pocketblue-kernel-pb4/resume-test-{before,request,failure}.log`,
`resume-recovery.log`, `resume-recovery-failure.log`, and
`resume-recovery-long-off.log`. The prepared input sleep helper still passes its
eight mock tests but remains **undeployed**: successful hardware recovery has not
been demonstrated. Next restore via an agreed reboot, then investigate preventing
the failed controller state before suspend rather than assuming post-resume
rebind is sufficient. No additional suspend or reboot performed in this recovery.

### pb4 also failed on the next hard reboot (2026-09-30)

After USB returned, the phone was still on the previous boot. The authorized
`systemctl reboot` exited successfully, but the user observed a black screen
with the responsive Microsoft UEFI OSK button; Linux did not return over USB.
User hard-rebooted. SSH returned on pb4 with new boot ID
`462d774d-aa90-4ec2-aa47-eec2dd732c6a`, but SPI-HID was already `not ready`,
without hidraw, with all-zero headers and exhausted error recovery before any
suspend. Thus the one successful pb4 startup is not a reliable startup fix.

One five-second unbind/bind attempt on this fresh boot also failed readiness.
Input workers remain stopped for this session to avoid retry churn; persistent
enablement unchanged. Temporary `duo2-input-recovery-awake` inhibitor lasts
30 minutes. No GDM restart, further reboot, or suspend performed. Evidence in
`artifacts/pocketblue-kernel-pb4/hard-reboot-input-failure.log`,
`hard-reboot-input-recovery.log`, and `hard-reboot-recovery-evidence.log`.
Next proposed comparison is the retained pb3 boot, not another blind rebind;
pb3 has known resume problems too, so rollback is a diagnostic/recovery attempt,
not a claim of a complete fix.

### pb3 comparison: startup failed, manual rebind recovered (2026-09-30)

With user approval, `boot-phone-pb3.py` verified the retained pb3/pb4/rescue
entries, backed up loader.conf as `loader.conf.before-pb3-comparison`, selected
pb3 in loader.conf and EFI, and requested reboot. SSH returned after roughly
two minutes on `7.2.0-rc7-duo2-pb3`, boot ID
`24f06299-a89d-4bff-8dfb-ce51e34ce681`. Startup again showed all-zero SPI headers,
`not ready`, no hidraw, and input workers retrying. This startup failure is not
unique to pb4.

However, stopping workers, unbinding SPI-HID for five seconds, rebinding, then
starting left/right/pen sequentially **succeeded on pb3**: controller `ready`
and all three workers active. Physical touch confirmation pending. This single
comparison suggests a recovery-path difference worth investigating, not proof
of deterministic pb3 recovery or the cause of pb4's failure. No suspend tested.
pb3 remains default; pb4 and both rescue entries remain intact. A 30-minute
`duo2-pb3-check-awake` inhibitor temporarily prevents automatic sleep.
Evidence: `artifacts/pocketblue-kernel-pb4/pb3-comparison-boot-retry.log` and
`pb3-comparison-rebind.log`.

### Next guarded input lifecycle test prepared (2026-09-30)

User confirmed touch works again on pb3. Comparing the reconstructed pb3 RPM
source with pb4 shows only patch 0028 in spi-hid-core.c: delayed IRQ enable at
probe. Both retain the same recovery routine. Its comment incorrectly assumes
a level-signalled reset response; board GPIO84 uses falling-edge IRQs. Also,
the recovery routine ignores the return from `irq_set_irqchip_state(PENDING)`.
The local msmgpio irqchip has no get/set irqchip-state callbacks; generic IRQ
code may walk to a parent or return an error. Therefore clearing the actual
GPIO84 latch is unverified, not established by the current code. These are
investigation leads, not a demonstrated root cause.

Updated the still-undeployed opt-in input sleep helper: reject pre-suspend when
active input's D6 readiness is already false, and wait five seconds before
rebinding on restore (including rollback). This matches the successful manual
pb3 interval; it does not establish physical rail power-off. Added tests for
the guard and delayed bind, including an already-unbound restore: 11 unit tests
pass, repository diff whitespace check passes. No kernel change, live hook,
reboot, or suspend performed during this preparation. Next ask user readiness
for a temporary pre/post roundtrip WITHOUT suspend, then verify physical touch
before attempting actual sleep. Keep pb3 default and pb4/rescue entries intact.

### No-suspend input lifecycle roundtrip passed (2026-09-30)

After user readiness, ran `test-input-roundtrip.py` on pb3 in a transient
`duo2-input-roundtrip.service` with a sleep inhibitor. Helper and harness were
copied only to `/run/duo2-input-roundtrip`; the harness overrides the opt-in
marker to that runtime directory and removes it on exit. No suspend drop-in or
persistent marker installed, no reboot/GDM restart/suspend requested.

Pre saved the target, all three workers and iio-sensor-proxy, then stopped
readers and unbound D6. Post waited five seconds, rebound D6, restored workers
sequentially and restarted the proxy. Unit exited 0 in 15.606 seconds with
`ROUNDTRIP COMPLETE: ready`. Evidence:
`artifacts/pocketblue-kernel-pb4/input-roundtrip-test.log`.
Physical input confirmation remains pending. This validates the helper's
no-suspend roundtrip only, not recovery across deep sleep.

### First guarded deep-suspend trial passed on pb3 (2026-09-30)

User confirmed touch on both panels after the no-suspend roundtrip, then agreed
to one observed suspend. Staged `input-sleep-trial.py` and a runtime-only
`systemd-suspend.service` drop-in under `/run`; no persistent opt-in marker.
Pre unbound D6 at 10:16:23 UTC before `PM: suspend entry (deep)`. Kernel resumed
at 10:17:41; post ran 10:17:42–10:17:56. Rebind initially produced one all-zero
header and internal error-handler retry, then successfully enumerated D6 at
10:17:48. All three workers and iio-sensor-proxy returned active, controller
ready, SELinux Enforcing, saved recovery state and runtime marker cleared.
User confirmed touch returned after a few seconds. This is one successful
workaround trial, not proof of reliability or a root-cause kernel fix.

The observation inhibitor launched inside ExecStopPost failed because logind
still considered suspend in progress. It did not invalidate input recovery.
Removed the trial drop-in from the unit search path (retained as
`/run/duo2-input-roundtrip/duo2-input-trial.conf.disabled`) and reloaded systemd;
no pre/post hook remains active. Started a separate 30-minute
`duo2-post-trial-awake` inhibitor after completion. Local trial harness now
queues its observation unit non-blocking, ordered after systemd-suspend.service;
that harness adjustment has not been exercised on the phone yet.

Evidence: `artifacts/pocketblue-kernel-pb4/input-suspend-trial-request.log` and
`input-suspend-trial-result.log`. Next: repeat observed trials before considering
persistent deployment; investigate startup separately and retain pb3 default.

### Second guarded trial: asymmetric user-visible recovery (2026-09-30)

Repeated with user readiness. Deep sleep entered 10:24:37 UTC and exited
10:26:24. Helper post completed successfully at 10:26:38, with one initial
zero-header/error-handler retry followed by D6 enumeration. Controller ready,
all input workers and proxy active, saved state cleared. The corrected deferred
observation inhibitor is active this time. However user reports right display
returned but left did not: do not mark this trial as fully passed. Clarify
whether left image is black or left touch is missing before changing topology.
Kernel logs claim both panels restored brightness 1037, TE activity on both,
and later power status 0x9c; those readings do not prove visible scanout.

Removed the runtime trial drop-in and reloaded systemd, retaining its copy as
`/run/duo2-input-roundtrip/duo2-input-trial-2.conf.disabled`. No extra suspend,
reboot, GDM restart or display-mode change requested. Evidence:
`artifacts/pocketblue-kernel-pb4/input-suspend-trial-2-result.log` and
`input-suspend-trial-2-drm-state.log`.

User clarified both displays show an image: only LEFT TOUCH failed after the
second trial. This is not a reported panel wake failure. Read-only follow-up
finds D6 ready, both IPTSD touch workers continuously active since recovery,
both virtual touchscreen event devices present, and no new worker errors.
Thus service activity alone is insufficient to validate recovery. No worker
restart performed yet, to preserve the failing state. A passive raw-report
versus virtual-event capture is staged and awaits explicit user readiness.
Evidence: `artifacts/pocketblue-kernel-pb4/left-touch-after-resume.log`.

After explicit readiness, passive 60-second capture completed without reset,
worker restart, or feature writes. Results: left 3 contact starts/3 ends/83
frames; right 6 starts/6 ends/71 frames; raw left 0x3c 169 reports, right 0x0a
166 reports, heartbeat 0xfe 60. Thus both raw streams and both virtual touch
devices produced events during this window. Counts do not establish that every
attempted touch registered or that GNOME acted on them. Ask whether left-panel
UI actions worked during capture before attributing the remaining issue to
GNOME or declaring spontaneous recovery. Capture saved as
`artifacts/pocketblue-kernel-pb4/left-touch-resume-capture.log`.

User confirms left touches still ignored despite captured virtual events.
Follow-up `left-touch-gnome-diagnostics.log` shows repeated GNOME Shell
`Argument descendant may not be null` at keyboard.js:1159, reached from
unlockDialog.js:698 during capture. Both udev mappings still target DSI-1 with
the expected left/right half calibration matrices. Mutter reports a single
2688x1892 tiled monitor at scale 2, normal transform. Session 6 is active but
`LockedHint=yes`: first distinguish lock-screen handling from unlocked desktop.

Inspected the installed gnome-shell-50.5-1.fc44 resource copied to
`artifacts/pocketblue-kernel-pb4/libshell-18.so` using `/usr/bin/gresource`.
`maybeHandleEvent()` passes `global.stage.get_event_actor(event)` straight to
`keyboardBox.contains(actor)` and reads actor properties without a null guard.
The exception establishes a missing null guard; why event actor is null and
whether this fully explains left-only failure remain unproven. No live Shell
patch, GDM restart, input restart or mapping change made. Next ask user to
unlock using the working right panel and retest left in the desktop.

Left input also failed after unlocking (`LockedHint=no`). Shell then logged
accesses to already-disposed Keyboard objects and infinite translation-y,
matching the previously observed Shell/OSK failure pattern. Saved as
`artifacts/pocketblue-kernel-pb4/left-touch-unlocked.log`. At 10:47:33 UTC restarted
ONLY `iptsd-duo2@left` to distinguish worker/stream and input-device hotplug
recovery from restarting Shell. Worker reconnected successfully, D6 stayed
ready and right/pen remained active. No GDM restart or controller reset.
Await physical confirmation; evidence `left-worker-restart.log`.

User confirmed left touch returned after that one-worker restart. Follow-up
timeline (`resume-input-display-order.log`) reveals the left virtual device
was recreated at 10:26:30 with a Shell disposed MetaInputDeviceNative warning;
right was created 10:26:34. The synchronous post helper held suspend.service
open until 10:26:39, when logind finally reported resume finished and the display
drivers resumed scanout. Therefore worker hotplug happened while the desktop
still considered sleep in progress. This ordering is a concrete difference
from the later successful standalone restart, not proof of the sole cause.

Prepared deferred restore in the package: ExecStopPost calls `queue-post`, which
starts `surface-duo2-input-resume.service` non-blocking. That oneshot is ordered
after systemd-suspend.service and suspend.target; only then does it rebind and
restart saved workers/proxy. Saved state still blocks another pre until restore
succeeds. No unconditional second worker restart added. Updated runtime trial
harness to mirror the same ordering with a transient recovery unit. Changes
remain LOCAL, not enabled on phone. All 18 input discovery/lifecycle tests pass;
trial harness compiles and diff whitespace validation passes. Host systemd unit
verification reports the expected absent `/usr/libexec/surface-duo2-input-sleep`
(package not installed on host); do not claim full installed-unit validation.
Next: explicit readiness for a third controlled suspend with deferred recovery,
checking timestamps, actual touches on both panels, and Shell errors.

### First deferred-recovery trial passed physically (2026-09-30)

Third observed suspend used the revised runtime harness. Deep sleep entered
10:53:37 UTC, exited 10:54:51. Post queued recovery and returned immediately;
logind completed resume and displays restored brightness at 10:54:51–52.
Only then were virtual input devices recreated: left 10:54:58, right 10:55:01,
pen 10:55:06. Deferred recovery completed successfully, D6 ready, all workers
and proxy active, saved state and test marker cleared, SELinux Enforcing.
User confirmed both panels returned fine. No extra worker restart required.

Do not claim Shell errors are fixed: this trial still logged disposed input/
Keyboard objects and a null-descendant exception during hotplug, and D6 needed
an initial header-error retry. One successful deferred test validates ordering
and observed function, not long-term reliability or a kernel/root-cause fix.
Removed runtime trial drop-in (retained as `duo2-input-trial-3.conf.disabled`)
and reloaded systemd. Observation sleep inhibitor remains active for 30 minutes.
Package changes remain local/uninstalled. Evidence:
`artifacts/pocketblue-kernel-pb4/input-suspend-trial-3-result.log`.

### Second consecutive deferred-recovery pass (2026-09-30)

Fourth observed trial used identical helper/harness hashes. Deep sleep entered
10:57:08 UTC, resumed 10:58:27. logind completed resume before virtual input
hotplug: left 10:58:34, right 10:58:38, pen 10:58:42. Recovery finished in
approximately 15 seconds; user confirmed touch recovered fine. D6 ready, all
workers/proxy active, state/marker cleared, SELinux Enforcing. This makes two
consecutive physically confirmed passes for deferred recovery on pb3.

Initial SPI header-error retry and Shell disposed-input/null-descendant warnings
still occur. Not a validated kernel fix, not long-duration/repeated unattended
qualification, and pb4 remains unvalidated for this workaround. Removed trial
drop-in again (copy `duo2-input-trial-4.conf.disabled`) and reloaded systemd;
30-minute observation inhibitor remains. Package source changes are prepared
but not persistently installed/enabled. Next useful step is package/unit
integration validation rather than indefinitely repeating this same short test.
Evidence: `artifacts/pocketblue-kernel-pb4/input-suspend-trial-4-result.log`.

### Input recovery RPM built and offline integration validated (2026-09-30)

Prepared `surface-duo2-input-0.1-3.fc44.noarch.rpm` and matching SRPM locally,
without using a shared build server. New reproducible entry point:
`bash pocketblue-packages/scripts/build-duo2-input-rpm`. Added failure-path
coverage for retrying failed recovery, worker-start failure, failed rollback,
inactive-reader preservation and ordered worker startup. 23 input tests and
all 43 package-repository tests pass; diff whitespace checks pass.

Installed the RPM normally (no --nodeps) in a disposable, network-disabled
container based on `localhost/duo2-desktop-account:pb3-fw1`. Upgrade from r1
succeeded, `rpm -V surface-duo2-input` was clean, and `systemd-analyze verify`
accepted both the new resume unit and systemd-suspend.service with its installed
drop-in. With no opt-in marker, pre/queue-post/post were all no-ops and created
no saved state. This verifies installed paths/dependencies and static ordering,
not real systemd job execution across suspend in the container.

Artifacts retained in `artifacts/pocketblue-input-r3/`:

- Binary RPM SHA256: cbb0f3d48fbf1b8ad34b472164810233d48c3d6713771f7202acd646864a3bba
- Source RPM SHA256: efa1f91fa40a1f49330eb955ba23438233a801b3d4beb42d678f4d598da3aa00

Build/validation logs: `artifacts/pocketblue-kernel-pb4/input-rpm-build.log` and
`input-rpm-validation.log`. No phone changes, persistent opt-in, commits or
publishing during packaging. Next test the exact packaged service layout on
phone via reversible runtime staging, with explicit readiness for suspend;
then integrate into a persistent image update. Existing pb3 default retained.

### Packaged recovery runtime trial: eventual recovery with intermittent input (2026-09-30)

Extracted the r3 binary RPM and staged its unmodified helper and service files
under `/run/duo2-input-rpm-trial`. Runtime units redirected only helper paths
to `/usr/bin/python3 /run/...`; extra trial-only commands removed the temporary
opt-in after the attempt and started a bounded observation inhibitor. This
tested the static packaged queue-post/recovery-service path, not RPM installation
into the phone image. Target systemd unit verification passed before suspend.

Deep suspend 11:07:07–11:08:05 UTC; logind finished at 11:08:06, deferred static
recovery completed successfully 11:08:21. D6 ready, all workers/proxy active,
saved state and temporary opt-in removed, SELinux Enforcing. User reports touch
returned, with intermittent failures that subsequently went away. Do NOT count
this as an unqualified clean UX pass. Shell disposed Keyboard and null-event
exceptions continued until at least 11:09:16, after recovery service completion;
the failures cannot simply be dismissed as the 15-second startup interval.
Correlation does not yet prove those exceptions caused every missed touch.

Removed runtime suspend drop-in and runtime recovery unit from systemd's unit
paths (retained `.disabled` copies in the staging directory), then reloaded.
The separate 30-minute observation inhibitor remains; installed phone image
and pb3 default unchanged. Evidence: `artifacts/pocketblue-input-r3/phone-trial-`
`{request,result,cleanup}.log`. Next investigate Shell hotplug/keyboard lifecycle
before calling the workaround fully reliable; persistent opt-in is still absent.

### Shell keyboard lifecycle candidate prepared (2026-09-30)

Inspected installed Fedora Shell 50.5 keyboard.js and prepared
`pocketblue-packages/surface-duo2/gnome-shell/0001-keyboard-hotplug-lifecycle.patch`.
Changes cache last device type rather than retaining a removable GObject, guard
null event actors, disconnect height callbacks on keyboard destruction/repeated
show completion, and cancel the resting timer on destruction. These directly
address observed exception paths, not a claim all missed touch events are fixed.

Original resource and candidate in `artifacts/pocketblue-shell-input/`.
Candidate SHA256 d6b15f8da56b62b586b0919680dcb1aef8418e29cc032656628f381d4628faa4.
Focused Node mock tests pass on candidate; original fails the null-actor case.
JS syntax check and patch dry-run against extracted original pass. Test script
`pocketblue-packages/tests/test_shell_keyboard_lifecycle.mjs` exercises actual
extracted methods/callback, but not Mutter/GObject integration. Also inspected
GNOME's public main-branch keyboard.js as a reference; the candidate is based on
the actual installed 50.5 source, not a blind replacement with another version.

Phone untouched during this analysis; no live overlay, library replacement or
GDM restart. Next obtain approval for a fresh graphical session to test a
reversible resource overlay, preserving a straightforward rollback.

### Keyboard overlay staged and GDM restarted with approval (2026-09-30)

User approved continuing after explicit warning that graphical restart closes
apps. Found active Shell unit is `org.gnome.Shell@user.service`, not @wayland.
Staged tested candidate at `/run/duo2-shell-keyboard-trial/keyboard.js`, hash
d6b15f8da56b62b586b0919680dcb1aef8418e29cc032656628f381d4628faa4. Gio resource
lookup as felix returned that exact hash with G_RESOURCE_OVERLAYS enabled.
Installed runtime-only `/run/systemd/user/org.gnome.Shell@.service.d/`
`90-duo2-keyboard-trial.conf`, mapping `/org/gnome/shell/ui` to that directory,
and reloaded felix's user manager. Saved old Shell log, then restarted GDM.

GDM returned active; new greeter Shell PID 12764 logged opening the candidate
keyboard.js as a resource overlay. D6 remains ready and both workers active.
No syntax/AVC error shown in the short post-start capture. User-session login
and physical input/OSK/suspend validation still pending. System library and
installed image unchanged. Override applies to newly started greeter/user Shell
instances and disappears on reboot. To roll back without reboot: remove/move
only this runtime drop-in, reload the relevant user managers, then restart the
graphical session with approval; keep the candidate available until then.
Evidence: `artifacts/pocketblue-shell-input/{shell-before-override,restart-request}.log`.

User reports touch behaves fine after login. At 11:20:16 UTC, user Shell PID
14326 is active and its journal explicitly confirms the candidate keyboard.js
was opened through the overlay at 11:19:44. No matching JS errors, disposed
object warnings, null-descendant or translation-y errors in the captured new
greeter/user-session window. D6 ready and all input workers active. This is a
clean startup check, not proof that the patch fixes resume; a fresh session
alone also resets stale objects. OSK open/close was not explicitly confirmed
by the user's touch-only report. Evidence `artifacts/pocketblue-shell-input/`
`logged-in-check.log`. Next observed suspend/recovery needed to exercise
hotplug under the patched session; persistent suspend opt-in remains absent.

### First patched-Shell suspend recovered touch without prior exception pattern (2026-09-30)

User-approved suspend with the RPM-derived deferred helper and patched Shell
PID 14326 entered deep sleep 11:36:36 UTC, resumed 11:52:05 (~15.5 minutes).
Recovery completed 11:52:20: D6 probe 11:52:11, left virtual device 11:52:12,
right 11:52:16, pen 11:52:20. User reports touch recovered fine, but slowly,
noting slowness also existed under pmOS. Transport ready and all workers/proxy
active; no saved recovery state or opt-in marker remains.

Captured post-resume Shell log no longer contains the previously repeated
disposed input/Keyboard, null-descendant or translation-y failures. Do not claim
all Shell errors are fixed: an IBus engine/completion request timed out at
11:52:20, and pre-existing tablet dimensions warnings remain. OSK functionality
was not explicitly confirmed by the user's touch report. Evidence:
`artifacts/pocketblue-shell-input/suspend-1-result.log`.

Full input recovery is ~15 seconds; the workaround intentionally waits five
seconds before rebind and four seconds between worker starts, plus controller
enumeration. This explains much of current latency, not necessarily historical
pmOS latency. Keep timing unchanged until reliability is established; then
replace conservative fixed waits with verified readiness where possible.
Removed runtime suspend/recovery units (kept uniquely named disabled copies),
leaving the temporary Shell override and observation inhibitor intact. No
persistent image update, new suspend, or desktop restart performed.

User explicitly confirmed OSK performed normally in that patched-Shell resume.
Prepared a LOCAL timing candidate in `artifacts/pocketblue-input-delay-2s/`:
the only helper delta is REBIND_DELAY 5 -> 2 seconds. Worker spacing remains
four seconds; deferred service ordering, safeguards and temporary marker cleanup
are unchanged. The packaged r3 helper retains its tested five-second default.
Candidate syntax and a mock restore/order test pass; all 23 input package tests
still pass. Expected saving is about three seconds, not hardware-proven yet.
No candidate deployment or suspend performed. Phone read-only preflight found
pb3, D6 ready, workers active and patched Shell PID 14326 still running. Next
explicit user readiness for one observed timing trial, with the previous
five-second helper retained as fallback.

### Two-second timing trial confounded by a subsequent unguarded sleep (2026-09-30)

User reported touch did not recover properly. Capture shows first deep sleep
12:01:14–12:05:48 UTC used the candidate: D6 enumerated at 12:05:51; left/right/
pen appeared 12:05:52/56 and 12:06:00. Recovery unit exited success in ~12 sec.
However a second sleep occurred 12:10:28–12:11:32 after the one-shot marker had
been removed. No pre-unbind or post-recovery occurred for that second cycle;
kernel resume exhausted zero-header retries and lost hidraw. Therefore current
transport failure cannot be attributed solely to the two-second delay. Ask
whether user saw input failure before or only after this second sleep. The
sleep inhibitor is not an absolute barrier to an explicit sleep request.

Shell overlay remained loaded. Earlier disposed/null-descendant pattern absent
in capture, but clutter_actor_event propagation assertions occurred before the
second sleep; UI recovery still needs physical confirmation, not unit status.
Removed two-second trial suspend/recovery units from search paths (retained
disabled copies), then used manual five-second rebind and sequential worker
restart WITHOUT suspend/reboot/GDM restart. Recovery returned D6 ready and all
workers active; awaiting physical check. Packaged helper still defaults to five
seconds. Evidence `artifacts/pocketblue-input-delay-2s/phone-trial-result.log`
and `recovery-5s.log`.

User clarified failure occurred after the SECOND (unguarded) sleep, not the
two-second guarded wake. After five-second manual recovery, user reports only
right touch works. D6 ready and all workers active; patched Shell PID 14326
still running. No disposed-object/null-descendant errors in the follow-up window,
but clutter_actor_event propagation assertions remain. Thus the Shell patch is
not a complete solution to ignored left input. Saved `left-after-recovery.log`
and restarted ONLY left worker (no controller reset, suspend or session restart).
Await physical confirmation; result in `left-worker-recovery.log`, all under
`artifacts/pocketblue-input-delay-2s/`. Hold timing optimization and repeated
suspend testing until both sides are physically working again.

User confirmed left touch recovered after the left-only worker restart at
12:23:52 UTC. Read-only check at 12:31:33 found D6 ready, both touch workers
active, right event8 and left event9. A worker restart both reprograms its D6
feature report and recreates its uinput device; this does not yet distinguish
controller stream state from compositor input-device state. Do not call the
underlying resume issue fixed.

The local Mutter 50.4 source places the observed clutter_actor_event assertion
in ENTER/LEAVE handling (not directly touch delivery); installed Mutter is
50.5, so treat this as a clue, not an exact-version diagnosis. Prepared the
passive touch-count capture to also report advertised axis ranges and per-contact
coordinate-change bounds. Coordinates are sparse evdev changes, not a complete
initial slot-state snapshot; missing axis samples do not establish missing
coordinates. SYN_DROPPED invalidates the capture. libinput debug-events is
available for a simultaneous reader limited to the two virtual touch devices,
without grabbing them. A separate libinput context does not prove Mutter
received an event. Next capture needs explicit user readiness; no new suspend,
controller reset, or graphical-session restart performed in preparation.

### Passive coordinate baseline retry (2026-09-30)

The first capture had no contacts because the user missed the input window;
do not classify it as a touch failure. User requested a repeat. The repeat
captured 17 left and 238 right contact starts, also seen as 17/238 TOUCH_DOWN
events in independent libinput readers. Both streams therefore reached libinput
in this window; this does not establish Mutter delivery. Raw report counts:
left 0x3c=847, right 0x0a=2680, heartbeat=60. No driver restart, feature write,
device grab or suspend was performed.

Right contacts include 83 shorter than 50 ms (median 110 ms), versus zero on
left (median 230 ms). Ask about finger count and perceived interrupted drags
before interpreting this as fragmentation; the physical gestures were not
identical or counted. Left activity occurred at capture seconds 0.17–10.08,
right at 17.17–58.09, so the announced 30-second split was not followed exactly.
Both advertise X=0..9600, Y=0..7200. Standalone libinput coordinates must not
be assumed to reproduce Mutter's tiled-monitor mapping. Evidence under
`artifacts/pocketblue-phone-installed/`:
`touch-coordinate-working-baseline-retry.log` and
`touch-libinput-working-baseline-retry.log`.

User clarified that multiple fingers were used in the baseline capture; the
right-side contact count is not evidence of fragmentation by itself.

### Guarded two-cycle resume trial (2026-09-30)

Staged the five-second RPM recovery helper under `/run/duo2-input-two-cycle`,
changing only its opt-in marker to `/run/duo2-input-two-cycle/enabled`. Runtime
suspend drop-in and deferred resume service remain enabled across both cycles;
unlike the earlier one-shot test, no marker is removed after the first wake.
All trial files disappear on reboot. Local staging script:
`artifacts/pocketblue-input-r3/stage-two-cycle-trial.py`.

Cycle 1 slept 12:46:47–12:57:01 UTC. Deferred recovery completed at 12:57:16
with success, D6 ready, all three workers active, saved recovery state cleared.
User confirmed touch recovered fine. Evidence:
`artifacts/pocketblue-input-r3/two-cycle-first-result.log`.
Cycle 2 requested after checking the marker and hook were still present;
awaiting physical confirmation. This tests the workaround, not a kernel fix.

Cycle 2 slept 12:58:50–13:01:25 UTC; deferred input recovery finished 13:01:40
(15 seconds). User confirmed both panels work fine. D6 ready, all three workers
active, recovery Result=success/ExecMainStatus=0 and saved state cleared.
Both guarded cycles therefore passed the physical touch check. This is limited
validation of the workaround, not proof of long-term reliability or a native
kernel resume fix. Evidence: `artifacts/pocketblue-input-r3/`
`two-cycle-second-result.log`.

Shell is NOT error-free: at 13:01:47 the same Shell PID 14326 logged disposed
UnlockDialogClock, AuthPrompt, St.Button and St.BoxLayout accesses from
unlockDialog.js animation/swipe handling. ENTER/LEAVE propagation assertions
and tablet dimension warnings also remain. These are distinct from the patched
keyboard.js paths and occurred despite successful touch recovery; do not infer
they caused the earlier left-only failure. Investigate unlock-dialog lifecycle
separately before calling the Shell changes complete.

The runtime recovery hook and its /run opt-in remain enabled for this boot to
avoid another unguarded follow-up sleep. No persistent image/package update,
desktop restart or third suspend was performed. They disappear on reboot.

### Unlock-dialog teardown candidate prepared (2026-09-30)

Confirmed the extracted libshell-18.so exactly matches the installed phone
library (SHA256 `5f59fa9e6c098053be2569233bd26f2a0f9cbc77b6484d2cba301c3894a46db6`,
Fedora gnome-shell-50.5-1.fc44). The observed stack is synchronous re-entry:
ScreenShield destroys UnlockDialog, its destroy handler releases the modal grab,
gesture cancellation emits tracker end, and `_swipeEnd` updates disposed child
actors through the adjustment. The existing destroy handler leaves tracker and
adjustment callbacks connected and does not stop that animation.

Prepared `pocketblue-packages/surface-duo2/gnome-shell/`
`0002-unlock-dialog-teardown.patch`: owner-track callbacks, disconnect them and
cancel the adjustment transition before destroying the tracker and popping the
modal grab; scope the lockdown settings callback to the dialog lifetime too.
Candidate source is under `artifacts/pocketblue-shell-input/candidate/js/ui/`.
The focused `test_shell_unlock_lifecycle.mjs` passes candidate and fails original;
syntax and patch-application checks pass, existing keyboard regression remains
passing. This is not a full GObject/Clutter/session test. No phone code changed,
no graphical restart and no additional suspend performed. Live validation needs
approval for a graphical-session restart, then lock/unlock and guarded resume.

User approved the restart. Added unlockDialog.js to the existing runtime overlay
without replacing the system library; GIO lookup as felix returned candidate
SHA256 `5070a97f3f99e61d37f5fa3bb98caa86d33e2071f0e2aa3e6e4cbf5a664ab6a8`.
Restarted GDM at 13:09:04 UTC. New greeter Shell PID 22123 explicitly loaded
both keyboard.js and unlockDialog.js at 13:09:13. D6 ready and both touch workers
active. Awaiting user login, then explicit lock/unlock validation. Runtime
suspend recovery remains enabled; no suspend was requested.

The OLD user Shell PID 14326 aborted during shutdown at 13:09:05 with
`clutter_sprite_finalize: assertion failed: (!priv->press_count)`. It had not
loaded the new unlock-dialog module, so this is not evidence of a candidate
regression. Preserve it as a separate input/teardown clue rather than claiming
the restart was error-free. New greeter startup completed. Evidence:
`artifacts/pocketblue-shell-input/unlock-restart-request.log` and
`unlock-greeter-start.log`. Rollback: remove only the new runtime unlockDialog.js
and restart the graphical session with approval (or reboot, which removes all
runtime overlays and the recovery trial).

User reports touch works fine after login. New user Shell PID 23787/session 175
explicitly loaded both overlay modules at 13:10:53 UTC. D6 ready, both touch
workers active. No disposed-object errors in the captured new user startup;
this is not yet a teardown test. The outgoing greeter still logged an IBus OSK
completion timeout, plus a foreground-session backlight denial during handover;
do not describe the whole startup as error-free. Evidence:
`artifacts/pocketblue-shell-input/unlock-user-start.log`.
Await explicit readiness for a lock/unlock-only test; no new lock or suspend
requested during this check. OSK usability not explicitly confirmed yet.

### Touch failure during lock-only test (2026-09-30)

User approved lock-only test. Locked session 175 at 13:12:54 UTC via loginctl;
confirmed LockedHint=yes and systemd-suspend inactive. User then reported touch
died. At 13:13:43 the same Shell PID 23787 remained running, D6 reported ready,
all input workers and GDM were active. No suspend/recovery or touch-worker
journal entries since 13:12:40; worker PIDs/start times unchanged since the
previous guarded resume. Shell logged only an AccountsService property-type
warning in this interval, not the earlier disposed-object stack. Session still
locked. No pen-proximity flock appeared in the subsequent lslocks snapshot.

This failure therefore does not require a new system suspend. It occurred with
the unlock-dialog candidate enabled, but causation (including regression) is not
established. Preserve the failed state and capture physical input through raw
D6, evdev and a separate libinput reader before restarting workers or Shell.
User readiness is required for the capture; do not capture password entry.
Evidence: `artifacts/pocketblue-shell-input/lock-only-touch-failure.log` and
`unlock-lock-only-request.log`. No recovery action taken yet.

User reported touch working again before the requested capture; no worker,
controller or graphical-session restart was performed. The subsequent 60-second
capture recorded 20 left and 12 right contact starts, raw left/right reports
3937/1206, and events from both panels in independent libinput readers. This is
a recovered-state capture, NOT a recording of the failure. At 13:16:55 the same
Shell PID 23787 and input worker PIDs 21348/21368/21376 remained running; no
suspend/recovery or worker journal entries since the lock. Session still locked,
so unlock-dialog destruction has not yet been exercised in this test.

Repeated Clutter ENTER/LEAVE propagation warnings occurred at 13:16:13 during
the capture; no disposed-object stack in that window. They do not by themselves
prove touch was dropped. Ask user to complete unlock using the OSK now that
capture has ended; never record password touch coordinates. Evidence under
`artifacts/pocketblue-shell-input/`: `lock-recovered-touch-capture.log`,
`lock-recovered-libinput-capture.log`, `lock-recovered-state.log`.

User reported both panels stopped responding again when attempting unlock and
could not log in. At 13:18:14 D6 still ready, same three worker PIDs active,
same Shell PID 23787, session locked. No pen-proximity flock, new Shell journal
entries, or suspend/recovery entries in the follow-up window. Shell answered a
five-second-bounded D-Bus Peer.Ping; all three workers were waiting in hidraw_read
at the snapshot (not evidence that input was absent during attempted touches).
No matching new spi_hid/hidraw kernel faults. Evidence:
`artifacts/pocketblue-shell-input/lock-second-touch-failure.log`.

Do not continue suspend tests or declare the unlock candidate successful.
Proposed next step: roll back only the new unlockDialog.js overlay, retaining
the previously tested keyboard overlay and runtime D6 recovery, then restart
GDM with fresh user approval and repeat a lock-only comparison. Restart itself
can clear state, so one successful comparison would not prove patch causation.
No restart, remote unlock, or worker reset performed during this failure check.

User approved rollback/restart. At 13:19:38 renamed only
`/run/duo2-shell-keyboard-trial/unlockDialog.js` to `unlockDialog.js.disabled`
(recoverable backup), then restarted GDM. Keyboard overlay and runtime D6
recovery remain enabled; no worker reset or suspend. New greeter PID 26845
started, D6 ready and both touch workers active. Awaiting physical login check.

Outgoing candidate Shell PID 23787 logged `Error: incorrect pop` from
unlockDialog.popModal during shutdown, then aborted with an authPrompt/util
stack. This shutdown was not clean; preserve the evidence and do not promote
the candidate based only on mock tests. The earlier original-dialog session
also aborted at shutdown, but with a different Clutter press_count assertion;
these are not equivalent failures. Evidence:
`artifacts/pocketblue-shell-input/unlock-rollback-restart.log` and
`unlock-rollback-greeter.log`.

User confirmed touch fine after rollback and requested continuation. New user
Shell PID 28360/session 199 loaded only keyboard.js at 13:20:10 UTC; the
unlockDialog override is absent. Requested the approved lock-only comparison on
active session 199, with no input capture or suspend, and asked user to unlock
using OSK and check both panels. Evidence:
`artifacts/pocketblue-shell-input/original-unlock-lock-request.log`.
Await physical outcome before attributing the earlier transient failure to the
rolled-back patch. Old session 175 still appears in logind's listing; active
session 199 was resolved and checked explicitly rather than reusing its ID.

User reports touch works fine after the original-dialog comparison. At 13:23:25
session 199 is unlocked (LockedHint=no), same Shell PID 28360 and touch worker
PIDs 21348/21368, D6 ready, no suspend. Captured Shell log since lock contains
only the AccountsService type warning; no disposed-dialog errors this cycle.
Evidence: `artifacts/pocketblue-shell-input/original-unlock-lock-result.log`.
This is one successful lock/unlock with the original dialog after a fresh Shell
session, not proof of candidate causality or long-term stability. Keep
0002-unlock-dialog-teardown.patch disabled and do not package/promote it. The
keyboard overlay and five-second runtime suspend recovery remain enabled for
this boot. Further physical lock/resume tests require an explicit test window.

Second original-dialog lock-only cycle requested at 13:24:21 UTC after user
asked to continue. User confirmed touch works fine. At 13:26:21 session 199
was unlocked, same Shell PID 28360 and touch worker PIDs 21348/21368, D6 ready.
No new Shell or suspend journal entries in that cycle. Two consecutive
original-dialog lock/unlock checks now pass in the same session without worker
or compositor restarts. This supports retaining the rollback, but does not
establish why the candidate session intermittently lost touch. Runtime recovery
marker remains enabled and saved recovery state absent. No new suspend requested.
Evidence: `artifacts/pocketblue-shell-input/original-unlock-lock2-request.log`
and `original-unlock-lock2-result.log`. Next: approved guarded suspend test with
original unlock dialog plus keyboard overlay; leave teardown candidate disabled.

### Guarded resume with original unlock dialog passed touch check (2026-09-30)

After explicit readiness, suspended at 13:28:09 UTC; resumed 13:30:18, deferred
recovery ran 13:30:19–13:30:34 and exited successfully. User confirmed touch
recovered fine. At 13:31:12 session 199 is unlocked, same Shell PID 28360,
D6 ready and all workers active (new PIDs 31429/31453/31458 as expected from
recovery). Saved state cleared; runtime recovery remains enabled. Evidence:
`artifacts/pocketblue-shell-input/original-unlock-suspend-preflight.log` and
`original-unlock-suspend-result.log`.

Unlike the two lock-only cycles, post-suspend unlock logged the original
disposed-dialog actor stack at 13:30:38 (unlockDialog adjustment/swipe end from
ScreenShield destruction). Touch still worked. Thus the warning is reproducible
with original code after this resume, but does not imply total input failure.
Keep the teardown candidate disabled; do not reapply it just to silence logs.
Current outcome: successful guarded recovery (~15 seconds), not a clean Shell
log, not a native kernel resume fix, and not proof of long-run reliability.

### Teardown analysis correction and contact-state diagnostic (2026-09-30)

Further inspection narrows, but does not fully diagnose, the disposed-actor
stack. It does not include `_onDestroy`/popModal; it enters swipe cancellation
under ScreenShield's `dialog.destroy()`. Clutter disposal emits destroy, destroys
children through its default handler, and later clears actions; detaching a
gesture with active points can cancel them. Thus the earlier claim that modal
grab release specifically caused this observed stack was too strong. The mock
test directly invoked `_onDestroy` and does not reproduce the complete native
destruction path. Do not use it as proof of the discarded candidate's safety or
as an explanation of the intermittent live touch failure.

Primary upstream references checked (50.5; local native source was 50.4):
https://raw.githubusercontent.com/GNOME/mutter/50.5/clutter/clutter/clutter-actor.c
https://raw.githubusercontent.com/GNOME/mutter/50.5/clutter/clutter/clutter-gesture.c
https://raw.githubusercontent.com/GNOME/gnome-shell/50.5/src/st/st-widget.c
Installed Shell JS remains the verified exact-library extraction.

Read-only EVIOCGMTSLOTS/EVIOCGKEY snapshots found no active touch slots and
BTN_TOUCH=false on both virtual panels in the currently working state. Prepared
`pocketblue/tests/capture-duo2-touch-state.py` (runtime copy
`/run/duo2-touch-state.py`) to record only slot presence and BTN_TOUCH changes,
not positions, key events, or HID payloads. A three-second live baseline passed;
evidence `artifacts/pocketblue-shell-input/contact-state-baseline.log`. Unlike
starting an evdev reader mid-contact, this can expose contacts already active
at capture start. It cannot distinguish a real held finger from a stale contact
without the user's observation, and separate ioctl reads are not atomic.
Next physical test should include an explicit hands-off interval; await ready.
No phone configuration change, lock, suspend, or restart performed this turn.

### Contact-state trial after guarded resume (2026-09-30)

Approved lock at 13:38:30; 90-second coordinate-free slot-state capture ended
normally. Left slot 0 asserted/released three times at elapsed 11–13 seconds;
both panels then remained released through the end. No right active slot was
sampled. Ask whether right swipe was performed: 250-ms polling can miss brief
contacts, so absence in this trace cannot establish a right-panel failure.
No suspend; session remained locked and D6 ready. Files under
`artifacts/pocketblue-shell-input/`: `lock-contact-state-trial.log`,
`lock-contact-state-request.log`, `lock-contact-state-result.log`.

New evidence at the lock itself: original-code Shell PID 28360 logged disposed
UnlockDialog access from main.js:718 in pushModal. Exact extracted code at that
line connects a destroy handler to `prevFocus = global.stage.get_key_focus()`.
This points to a stale/disposed previous-focus object, not necessarily the new
lock dialog. It occurred after the earlier guarded-resume unlock and with the
experimental unlock patch disabled. Treat as a focus-lifecycle clue for further
investigation, not proof of why any physical swipe failed. No recovery changes
or new patch deployment during this test.

User missed the earlier right-panel prompt. Repeated a right-only 30-second
slot-state capture after explicit readiness, asking for one slow ~5-second drag
then hands off. Right slot 0 was already active at capture start, cleared by
3.861 seconds and stayed released through 30 seconds; left remained released.
No persistently stuck virtual contact reproduced. At 1.649 seconds the right
slot was active while BTN_TOUCH was false, returning true at 2.209 seconds.
These are separate non-atomic ioctl snapshots, not synchronized evdev frames;
do not infer a broken event sequence without a SYN_REPORT-aligned capture.
Physical UI response remains to be confirmed. No lock, restart, suspend or
configuration change in this retry. Evidence:
`artifacts/pocketblue-shell-input/right-contact-state-retry.log`.

User confirmed the right drag visibly moved the UI, establishing end-to-end
response for that retry. No stuck-contact failure reproduced.

### Alternative late-focus callback guard prepared (2026-10-01)

Inspected exact extracted Shell methods: `_maybeDestroyAuthPrompt()` calls
`grab_key_focus()` when the stage focus is null; late `_swipeEnd` completion can
reach it during/after dialog destruction. Together with the later pushModal
disposed-prevFocus log, this is a plausible stale-focus path, not yet proven
as the cause of intermittent missed touch. Do not revive rejected 0002.

Prepared alternative `0003-unlock-dialog-late-callback-guard.patch` against
original unlockDialog.js. It sets a destroying flag before cleanup, removes the
adjustment transition and guards late progress/end/prompt-cleanup callbacks.
It does not change tracker destruction, signal ownership, grabs, authentication
policy or input mapping. Local source:
`artifacts/pocketblue-shell-input/guard-candidate/js/ui/unlockDialog.js`.
Focused model tests in `test_shell_unlock_focus.mjs` pass candidate and fail
original on a disposed-child write. They exercise native-style late cancellation
after child disposal, queued completion, reentrant cleanup and ordinary swipe.
Syntax and patch-application checks pass; this is not a GObject integration test.

USB SSH at 172.16.42.1 timed out during the read-only status check. No phone
configuration change, reboot, session restart, lock or suspend performed.
Live validation requires reconnecting the phone and fresh approval to restart
the graphical session; re-check boot/session/overlay state rather than assuming
yesterday's runtime files or session IDs still exist.

### Reconnected after reboot; boot-time D6 recovery (2026-10-01)

USB SSH returned at 09:39 UTC, phone uptime ~6 minutes, pb3 kernel, GDM Shell
PID 1160. Current Wi-Fi address is 192.168.1.251, not .146. Yesterday's /run
Shell overlays and suspend recovery are absent after reboot. D6 was not ready,
all three workers auto-restarting; boot kernel log contains zero/invalid SPI
headers and exhausted recovery. This precedes any new Shell candidate trial.

Performed the previously tested manual five-second unbind/rebind with workers
stopped, then checked ready before starting left/right/pen with four-second
spacing. At 09:40:28 D6 ready and all three workers active. Await user physical
touch/login confirmation. No GDM restart, candidate deployment, suspend or
persistent changes made. Runtime suspend workaround is NOT currently installed.
Evidence: `artifacts/pocketblue-shell-input/oct01-boot-input-recovery.log`.

At 09:41:31 still at GDM greeter PID 1160, no logged-in user desktop. D6 ready
and workers active; installed library hash unchanged. Re-ran both local keyboard
and late-focus guard tests successfully. Copied the tested keyboard module and
alternative unlock guard into `/run/duo2-shell-guard-trial/` with root-owned 644
files. Guard SHA256:
`72596586703d1d13044a656f98e38eb0b35e9e8c5812d5a68fd9b3520922a615`.
This staging directory is NOT referenced by a resource overlay or systemd
drop-in; no code activated and no graphical restart performed. Await physical
baseline confirmation and approval to activate/restart for the trial. No
runtime suspend hook restored yet.

User approved activation/restart. Installed runtime user-unit drop-in
`/run/systemd/user/org.gnome.Shell@.service.d/90-duo2-guard-trial.conf` pointing
at `/run/duo2-shell-guard-trial`. Initial attempt to reload gdm-greeter's user
manager stopped before restarting because that dynamic account was no longer
present (user had logged in meanwhile). Reloaded felix's active manager and
completed the approved GDM restart at 09:47:21 UTC. New greeter PID 6505 started
with the guard overlay. D6 ready, both touch workers active. No controller
reset, suspend or image update in this activation. Runtime suspend workaround
still absent. Evidence: `guard-restart-request.log` (aborted preparatory attempt),
`guard-restart-completed.log`, `guard-greeter-loaded.log` under
`artifacts/pocketblue-shell-input/`. Await physical login check before locking.

User confirmed both touch panels and OSK work after login. User Shell PID 8016,
session 26, logged loading both guard-trial modules at 09:47:46. Approved first
lock-only cycle requested at 09:53:42; user reports touch works fine. At 09:55:29
session is unlocked, same Shell PID, D6 ready and touch workers active (3667,
3672). Captured Shell log contains only the AccountsService property-type
warning, no disposed-object/focus or teardown errors; no suspend occurred.
Evidence: `artifacts/pocketblue-shell-input/guard-lock1-request.log` and
`guard-lock1-result.log`. One ordinary lock-only pass does not establish the
post-suspend fix: original code also passed ordinary lock-only trials before
failing after guarded resume. Next repeat lock/unlock, then restore the tested
runtime D6 recovery before any approved suspend test.

Second approved guard lock-only cycle requested at 09:57:46 UTC; user reports
it works fine. Request/result evidence: `artifacts/pocketblue-shell-input/`
`guard-lock2-request.log` and `guard-lock2-result.log`. No suspend requested.

Guard lock cycle 2 verification at 10:00:57 found session 26 unlocked, same
Shell PID 8016, D6 ready and workers active; no new Shell/suspend log entries.
User subsequently approved suspend. Restored the exact RPM-extracted r3 helper
(SHA256 `deea0cdc43ca47810051a65c28b786abcd50a18333f1c606b02076dfd926f063`)
and deferred recovery unit under /run using the existing stage-two-cycle script.
Only opt-in marker path is redirected to /run, with five-second rebind timing
and four-second worker spacing unchanged. Hook remains enabled across cycles.
Systemd unit verification passed before requesting suspend with the late-focus
guard loaded. Await physical wake/unlock/touch result. No input-event capture.
Evidence: `artifacts/pocketblue-shell-input/guard-suspend1-request.log`.

First guard suspend slept 10:10:21–10:13:06 UTC; deferred D6 recovery succeeded
10:13:06–10:13:21 (15 seconds). User confirmed both panels and OSK work. At
10:14:08 session 26 was unlocked, same Shell PID 8016, D6 ready and all workers
active; recovery state cleared and runtime opt-in retained. Captured Shell log
contains only the pre-existing tablet dimension warnings: no disposed-dialog,
stale-focus or teardown errors after this resume/unlock. This is the first
successful post-suspend physical check of the alternative guard, not proof of
long-term reliability. Next an explicit post-resume lock/unlock test targets
the stale-prevFocus failure previously seen on a subsequent lock. Evidence:
`artifacts/pocketblue-shell-input/guard-suspend1-result.log`.

Approved post-resume lock at 10:17:15 UTC; user confirmed touch recovered fine.
At 10:20:00 session 26 unlocked, same Shell PID 8016, D6 ready and all workers
active. No Shell or suspend journal entries during this lock/unlock. The
alternative guard has now passed two ordinary locks, one guarded suspend/unlock,
and a subsequent lock/unlock without the original disposed-dialog/stale-focus
errors. Evidence: `artifacts/pocketblue-shell-input/`
`guard-post-resume-lock-request.log` and `guard-post-resume-lock-result.log`.
This is a successful bounded trial, not a long-run reliability claim. Only
runtime overlays and runtime suspend recovery are active; both disappear on
reboot. Candidate 0002 remains rejected. Candidate 0003 and keyboard candidate
0001 may proceed to testing-package integration, preserving rollback and keeping
the distinction between Shell lifecycle fix and D6 rebind workaround explicit.

### Tested lifecycle fixes packaged locally (2026-10-01)

User requested packaging. Built in the fork, without accessing shared build
servers or modifying the phone:

- `surface-duo2-shell-0.1-1.fc44.noarch`: resource overlay with 0001 keyboard and
  0003 late-focus guard only. Rejected 0002 is absent from the SRPM. Exact
  dependency `gnome-shell = 50.5-1.fc44` intentionally blocks incompatible
  upgrades until rebased/removed. Original JS snapshots and GPL license are
  included, source hashes checked during prep, no system libshell replacement
  and no restart scriptlets.
- `surface-duo2-input-0.1-4.fc44.noarch`: existing tested helper unchanged,
  still disabled unless opted in.
- `surface-duo2-input-resume-0.1-4.fc44.noarch`: optional companion owning the
  persistent opt-in marker, requires matching input package. No new auto-enable
  of touch workers and no claim that boot-time D6 initialization is fixed.

Binary/SRPM files and checksums: `artifacts/pocketblue-input-lifecycle/`.
Build scripts: packages fork `scripts/build-duo2-shell-rpm` and existing input
builder. Shell builder tests the actual RPM payload. All 23 input tests, four
packaging tests and both JS regression suites pass; syntax/diff checks pass.
Offline ARM64 installation, RPM verification and systemd unit validation pass
in `localhost/duo2-input-lifecycle:pb3-test` (final image
`f336675b89b0d1c13ec80175a61bbf04beb546f6f5181cb525c29730e91e1300`).
Disposable-container GIO resolution matched both physically tested JS hashes;
removing the shell and resume companion removed their files/marker and left
the disabled helper a no-op. These container checks are not physical suspend,
SELinux or graphical-session validation.

Pocketblue integration recipe/docs:
`tests/Containerfile.duo2-input-lifecycle` and
`tests/README.duo2-input-lifecycle.md`. This produces a PRIVATE root stage,
not a flashable/export-ready image. The firmware-containing image was not
published. No commit/push, COPR submission, live package installation, flash,
reboot or session restart performed. Phone still uses runtime test files that
disappear on reboot; next step is validated image assembly and device deployment
with rollback, then testing packaged services without /run overrides.

### Input lifecycle boot candidate assembled (2026-10-01)

Built private `localhost/duo2-phone-candidate:pb3-input-lifecycle`, image ID
`27d80a5077fa3591b8abdcdc80589cf010bd5e4e52ccfaf8362e9085621ba377`.
New recipe `tests/Containerfile.duo2-input-lifecycle-uki` consumes the already
split lifecycle root and retains pb3 kernel/initramfs/DTB. It does not repeat
the split operation or rebuild the kernel.

Independent root and final OCI imports into the disposable calculation repo
produce the same bootable digest:
`640fa49c52f4235210a9626e8559c0da298d55a722695be45bebe788f5135c3f8d243052cba0a4525ac886af86f9bf440dd19ba1a51d2b50b837a08328913109`.
Final manifest:
`sha256:e21c52548eb3a408e7414bc15b627178f81ac2d3058e91d74ce9d49381d51708`.
Artifacts under `artifacts/pocketblue-input-lifecycle/`: `final-oci/`,
`candidate.efi`, `uki-audit.json`, root/final digest files and build/import logs.
UKI SHA256 `e32b8647be5c7b6c1cf92b26295596f172373c855a6dc032cfc2cf6e96450396`.
Embedded kernel, initramfs and DTB match source payloads byte-for-byte; exact
phone command line, new composefs argument and pb3 uname verified.

Not deployed: SSH to USB 172.16.42.1 timed out twice and last Wi-Fi address
192.168.1.251 was unreachable. No phone writes, reboot, partition changes or
boot default changes. User must reconnect/wake phone before staging checks.
Inspect actual ESP space first (previously tight), retain working pb3 and rescue
payloads; do not remove old deployments blindly. This is a private bootc update
candidate, not a raw flashing image. Device validation and removal of temporary
/run overrides by normal reboot remain pending. Nothing published or pushed.

### Touch recurrence before deployment (2026-10-01)

User woke phone and reported touch dead again. USB SSH recovered. Still pb3,
same Shell PID 8016 and runtime test hooks. Suspend at 10:34:39 UTC returned
10:39:32; deferred recovery completed 10:39:48, without a failed service or
pending saved state. D6 reports `ready`; all three workers active. Shell log
since 10:20 has only tablet dimension warnings, not another disposed-object
trace. Thus successful helper completion is not sufficient evidence of actual
touch recovery; the packaged candidate remains a workaround with unresolved
recurrence, not a proven fix.

Captured `artifacts/pocketblue-input-lifecycle/recurrence-before.log` and then
restarted only left/right workers sequentially (four-second gap), without
resetting D6 or restarting the desktop. Services remain active and D6 ready;
physical result awaits user confirmation. Restart log alongside capture.

ESP check: 511 MiB filesystem, 46 MiB free; both pb3 and obsolete pb4 UKIs
consume about 153 MiB each. New candidate cannot safely stage with this free
space. Await authorization to back up and retire the obsolete pb4 boot entry
and payload while preserving working pb3, rescue payloads and Project Mu.
No boot files changed.

### Authorized pb4 retirement and lifecycle staging (2026-10-01)

User approved backing up/removing obsolete pb4 to make room. Revalidated
running pb3 digest, default entry and exact pb4 UKI hash. Backed up the pb4
UKI and `bootc_fedora-44-1.conf` to
`/var/lib/surface-duo2/input-lifecycle-20261001/retired-pb4/`, verified hashes,
then removed only those two ESP files. All other regular boot files passed
unchanged-hash checks. Copied backups to local
`artifacts/pocketblue-input-lifecycle/retired-pb4/` and verified pb4 UKI SHA256
`26ca544d85b47e69442f7b989c6a17e8f180b28a9318d85de1ee2bbccfb93bba`.
ESP free space increased to 208,039,936 bytes. No partition or firmware writes.

Transferred final OCI to
`/var/lib/surface-duo2/input-lifecycle-20261001/oci/`; phone verification passed
for every blob and expected manifest. Local `stage-phone.py` in the artifact
directory stages via `bootc switch --retain` under a sleep inhibitor, restores
the two manual rescue menu entries in a finally block, and reselects pb3 default.
These legacy rescue entry texts must be temporarily hidden because bootc
rejects their missing version fields; their payloads remain untouched.
Staging log: `artifacts/pocketblue-input-lifecycle/phone-stage.log`.

Staging completed successfully: bootc finalized the expected lifecycle root and
manifest with verity required. Installed UKI hash matches the locally verified
candidate; original pb3 UKI and rescue/EFI payloads unchanged. Both manual
rescue entries restored and verified. Default remains `bootc_fedora-44-0.conf`
(working pb3); candidate is `bootc_fedora-44-1.conf`. No reboot performed.
Next: user-ready one-shot candidate boot, then verify packaged hooks/overlay
are loaded without the old /run overrides and test both touch panels.

User approved reboot. `bootctl set-oneshot bootc_fedora-44-1.conf` and reboot
returned success, but phone booted old pb3/fw1 root, not lifecycle candidate.
Confirmed by command-line composefs digest and RPMs (input r1; shell/resume
packages absent). Controller `ready`, three workers active, SELinux enforcing.
No candidate failure established: systemd-boot reports selected entry 0; only
LoaderEntrySelected exists after boot, not LoaderEntryOneShot/Default. The
one-shot selection was not effective; persistence/selection cause unproven.
`bootctl list` still lists candidate entry 1 first and working/default entry 0
second. Rescue entries intact. Next use explicit menu selection rather than
claiming a new-image boot or changing the safe default. Logs:
`candidate-first-boot.log`, `oneshot-investigation.log` in lifecycle artifacts.

Subsequent user reported touch died seconds after login. At 11:21 UTC uptime
16 minutes and old fw1 digest confirmed no further reboot; new RPMs absent.
Thus not a candidate regression test. Controller ready and workers active;
one-second coordinate-free evdev snapshot found no active slots or BTN_TOUCH
on either panel. Greeter logged an IBus timeout before login; no causal claim.
Captured `login-touch-failure.log`. Restarted left/right workers only.
Physical recovery not yet confirmed.

To remove menu ambiguity, verified candidate UKI hash again and changed only
entry 1's title to `Pocketblue INPUT FIX TEST (Oct 1)`. Original menu text
backed up at `input-lifecycle-20261001/candidate-entry-before-label.conf` under
the phone's `/var/lib/surface-duo2/`. Default still working entry 0, timeout 15.
User must explicitly select the labeled candidate at next boot. No further
reboot performed. Evidence: `label-and-input-restart.log`.

### Labeled candidate boot confirmed (2026-10-01 12:03 UTC)

After user reboot, command line confirms lifecycle digest `640fa49c...913109`.
Input/resume r4 and shell r1 installed; RPM verification clean. Controller
reports ready; all three workers active; no failed system units; SELinux
enforcing. Both greeter and logged-in Shell explicitly report loading packaged
keyboard.js and unlockDialog.js overlays from `/usr/share/surface-duo2/`.
Suspend hooks resolve to packaged `/usr/libexec/surface-duo2-input-sleep`,
and opt-in marker is present. No service/controller restarts performed during
this validation. Physical touch/OSK and packaged suspend tests still pending.
Evidence: `artifacts/pocketblue-input-lifecycle/labeled-candidate-boot.log`.

User confirmed candidate touch works. Requested packaged suspend at 12:22:43.
On subsequent report of dead touch at 12:34, phone had a new boot ID and was
running old fw1 fallback, with input resume unit absent, D6 `not ready`, and
workers retrying `Expected exactly one D6 device, found 0`. Previous candidate
boot journal ends 12:22:47 at `PM: suspend entry (deep)`, with no resume or
orderly shutdown recorded. Whether forced reset or spontaneous reset is not
yet known; ask user, do not attribute this solely to touch recovery. Earlier
automatic suspend on that candidate (12:19–12:21) did record helper completion.

Captured `packaged-suspend1-failure.log`, `packaged-suspend1-previous-boot.log`,
and `previous-boot-end.log`. Used a temporary, sleep-inhibited one-shot wrapper
around the tested helper's restore logic: stopped workers, five-second D6
unbind, rebind, ready check, sequential starts, preserved sensor proxy intent.
No packages/defaults changed. Controller now ready and all workers active;
physical confirmation pending. Log `cold-recovery-after-test.log`.

User subsequently recalled probably rebooting after that test; do not classify
the missing resume as a confirmed spontaneous reset. At 19:14 UTC phone is
again on old fw1 fallback, controller ready and all three workers active.
Candidate label remains present; default remains old deployment. Resume testing
requires explicit candidate menu selection first. Ask user not to force-reset
a failed wake until reachability/evidence have been checked.

At 19:20 candidate confirmed again with packaged overlays loaded, controller
ready and all workers active. User-ready suspend requested 19:22:53; user
subsequently confirmed touch recovered. Boot ID unchanged
`53ab21dc-dd45-47b7-b4d1-f1acee1df867`. Journal records suspend 19:22:55–19:23:15,
then packaged recovery completed 19:23:30. A second, not agent-requested cycle
19:24:59–19:25:02 also completed recovery at 19:25:18; its trigger is unverified.
At 19:25:50 controller ready, all three workers active, no pending recovery or
failed units; same Shell PID 2674, no disposed-object errors in this interval.
Evidence `packaged-suspend2-request.log` and `packaged-suspend2-result.log` in
lifecycle artifacts. This is successful bounded packaged validation, not proof
of long-term reliability; repeated cycles and longer sleep remain to test.

Two-minute test requested 19:26:39; user reported spontaneous wake before the
timer elapsed. Same boot ID. System entered deep at 19:26:41 and returned at
19:26:57 (16-second journal interval, not measured deep residency). IPCC resume
diagnostic reports virq 184, client 3, signal 0; /proc/interrupts maps IRQ184 to
GLINK-SMEM hwirq196608 (0x30000), bindings map client3 to LPASS. This matches
the historical ADSP wake lead in `docs/phase30-suspend-drain.md`. A pending IRQ
at resume alone does not prove the initiating wake source; do not equate this
with first-interrupt tracing. No RTC wake alarm was listed. No wake settings,
remote processors or audio services changed during this check.

Packaged input recovery completed 19:27:12; controller ready and all three
workers active at inspection. Physical touch confirmation for this cycle still
pending. Long-sleep test incomplete. Evidence:
`packaged-suspend3-request.log`, `packaged-suspend3-early-wake.log` in lifecycle
artifacts. Next investigate existing ADSP/GLINK wake handling before repeating
the long sleep; preserve separate touch-recovery and deep-sleep conclusions.

Read-only follow-up: ADSP, modem and SLPI remoteprocs all running with wake
enabled; all three battmgr wake objects enabled. Running kernel kallsyms
contains qcom_pas_suspend/resume and qcom_glink_smem_suspend/resume. Existing
patch 0016 gates GLINK masking on device_may_wakeup() being false. Pocketblue
has input suspend hooks but an empty /usr/lib/systemd/system-sleep directory;
the earlier pmOS ADSP wake-policy hook is only archived in the package fork's
reference/device-r55 tree, not installed. This is a concrete policy difference,
not yet proof that masking ADSP alone resolves wakeups. The archived hook also
stops SLPI and changes battmgr wake; do not copy those broader changes blindly.

Next controlled test: temporarily disable only ADSP wake permission across a
user-ready suspend and restore its exact prior value on resume/failure. Keep
ADSP running, preserve modem/SLPI/battmgr policy and input recovery. No wake
policy changed yet. Evidence `early-wake-preflight.log` and
`early-wake-kernel-hooks.log` in lifecycle artifacts.

User ready: armed one-use ADSP-only wake test in
`/run/duo2-adsp-wake-trial`, runtime suspend drop-in `90-adsp-wake-trial.conf`.
Helper validates Duo 2 and ADSP path/running state, records prior wake value
before mutation, disables only ADSP wake in ExecStartPre, and restores exact
value/disarms in ExecStopPost (also on failure). No remoteproc stops or battery,
modem, SLPI policy changes. Existing input helper remains active. Pending state
blocks another pre; restoration failure retains state for repair. Runtime files
disappear on reboot. Candidate/ready input preflight and unit verification passed;
suspend requested. User instructed to wait two minutes then wake, reporting any
early wake. Result/restoration not yet checked. Local helper, drop-in and
`adsp-only-suspend-request.log` are in lifecycle artifacts. Remove runtime hook
after confirming restoration; do not ship this diagnostic as production policy.

ADSP-only test result: user confirmed touch recovered. Same boot ID. Pre-hook
disabled ADSP wake at 19:31:14 (previous enabled); suspend entry 19:31:15, exit
19:34:02, a 167-second journal interval. This exceeds the two-minute target;
not a measurement of DDR residency or power drain. Post-hook restored enabled
at 19:34:02; input recovery finished 19:34:18. ADSP still running, controller
ready, all workers active, no pending state/failed units. No IPCC pending-IRQ
diagnostic in this test's selected journal interval. One positive controlled
result supports ADSP wake-policy hypothesis, not long-term reliability or
proof of exclusive causality. Ask user whether final wake was their power press.
Evidence: `adsp-only-suspend-result.log`. Restore verified and cleanup requested
for the exact temporary runtime drop-in; no production wake policy enabled.

User confirmed the final wake was a deliberate power-button press, not a
spontaneous wake. This completes the bounded ADSP-only test: no reported early
wake during the 167-second interval, power-button wake and physical touch
recovery successful. Runtime drop-in removal completed successfully; ADSP wake
is enabled again. Evidence `adsp-only-cleanup.log`. Next repeat the isolated
policy test, including post-resume audio/sensor checks, before packaging a
permanent opt-in policy. Long-term sleep reliability and drain remain open.

User ready for five-minute repeat: verified same candidate/boot ID, ADSP
running with wake enabled, controller ready, all workers and sensor proxy
active, no saved recovery state. Runtime helper/drop-in hashes match the first
ADSP-only trial. Re-armed the same one-use hook and requested suspend; no
other wake sources changed. Request evidence `adsp-only-suspend2-request.log`.
User to wait five minutes after screens black, press power once and report
early wake or failed recovery without resetting. Outcome and hook cleanup
pending; do not count this as completed validation yet.

Repeat result: user reports phone awake but cannot swipe to unlock and suspects
left panel dead. Same candidate/boot ID, Shell PID2674. Journal suspend entry
19:38:00, exit19:49:57 (717-second interval; physical wake cause not confirmed).
ADSP wake restored enabled; input helper completed19:50:12. All workers running
and D6 ready at inspection, but kernel logged zero-header/error-handler and
unready requests/discards during rebind19:50:02–04. Shell logged
clutter_actor_event propagation runtime warning19:50:06. Neither proves current
failure location. Preserve state for raw-vs-evdev comparison; do not mark input
reliable merely because helper exited successfully. No input restart performed.
Evidence `adsp-only-suspend2-failure.log`. Verified restoration and removed
exact runtime ADSP drop-in; `adsp-only-suspend2-state.log` records coordinate-free
slot snapshot. Staged capture scripts in /tmp; user-ready capture still needed,
with no password entry during recording.

### October 10 continuation: successful five-minute repeat

After reboot into the labeled candidate, verified digest/packages and controller
ready; user confirmed both panels working. Boot ID
`371f6066-3f9a-459b-8eca-b89079354298`. Reinstalled the one-use ADSP-only hook
after clean preflight. Suspend UTC12:17:41–12:23:12, a 331-second
journal interval. User confirms touch recovered. Same boot ID, ADSP wake
restored enabled12:23:12, input recovery completed12:23:27. Workers/proxy active,
no failed units or saved recovery state. Cleanup removes only verified runtime
ADSP drop-in; no permanent wake-policy change.

Important counterexample: this successful physical recovery also logged D6
zero-header/unready initialization warnings. Those warnings alone therefore
do not distinguish the earlier failed recovery. Shell logged a power-key event
lag warning and IBus completion timeout; do not call the logs error-free or
infer these caused touch failure. No disposed-object trace in the captured
interval. Earlier intermittent left-panel failure remains unresolved.
Evidence in lifecycle artifacts: `oct10-candidate-boot.log`,
`oct10-adsp-suspend-request.log`, `oct10-adsp-suspend-result.log`, and
`oct10-adsp-cleanup.log`. Next check OSK and autorotation after this resume;
reproduce/capture failed touch before worker restart if it recurs.

User confirmed OSK and autorotation work after the October 10 repeat.

### Separate opt-in wake-policy package (2026-10-10)

Added `surface-duo2-wake-policy-0.1-1.fc44.noarch` in the packages fork under
`surface-duo2/wake-policy/`, with local builder `scripts/build-duo2-wake-policy-rpm`.
Installing this optional package adds the systemd-suspend pre/ExecStopPost hook;
no base package dependency or image recipe enables it by default. Requires
input-resume >=0.1-4, preserves input recovery unchanged. ADSP-only permission
change, exact prior-value restoration, locked/exclusive saved state, hardware
identity and kernel callback symbol guards. ADSP firmware is never stopped.
Failed restoration retains state for explicit retry. Other wake policy untouched.
README records limitations, unsupported sleep modes and safe rollback.

Ten wake-policy unit tests passed (enabled/disabled restoration, failed writes,
pending/invalid state, identity rejection and hook semantics); 23 input regression
tests passed. Built binary and source RPMs locally, no shared server used.
Offline disposable ARM64 candidate container passed dependency-respecting RPM
installation, rpm verification, systemd unit verification, Python compilation,
package removal and unchanged input-package verification. No phone installation,
new image, reboot, COPR submission or git push. Live packaged wake-policy test
still pending; previous physical tests used runtime prototype, not this RPM.
Artifacts and logs: `artifacts/pocketblue-input-lifecycle/wake-policy-rpms/`,
`wake-policy-rpm-build.log`, `wake-policy-container-check.log`,
`wake-policy-input-regression.log`. Next explicitly integrate into a testing
candidate and repeat resume/audio/sensor/input checks; intermittent touch failure
remains open.

### Wake-policy candidate assembly and authorized retirement (2026-10-10)

Built optional private root via `tests/Containerfile.duo2-wake-policy`, layering
only wake-policy r1 onto the input-lifecycle root. Candidate
`localhost/duo2-phone-candidate:pb3-wake-policy` image
`70b81da0e79138ee7477dfff0d150059ba86d11578f67c9fa1d73521befa33ee`.
Root/final independent OCI imports agree on bootable digest
`6a818c3d2180adb3dac21db4d96f9dd72fa83c07ca935ace168272f6c38b974e9dfeb6228f288972fc0280889d29daaca3a0136d803803054d6332c7b12a3d06`.
Manifest `sha256:231090b7c84e862d760be4d04c101ce85a703c48ea5362f1406dabd2d0a68240`.
UKI SHA256 `af67e972873aff818ebcbb070026540d09ffe68362c402c52f324e8bf5eaa21e`;
kernel/initramfs/DTB verified byte-for-byte, exact phone kargs/new root verified.
Build/export/audit artifacts under `artifacts/pocketblue-wake-policy/`.

User explicitly authorized retiring older fw1 fallback and retaining running
INPUT FIX TEST as rollback. Verified old UKI hash
`d16a855fabd2fa3914cb4a2b0dbfd100e2a257a5fbcf90b7b23bca8fec367b5b` and running
candidate. Backed up old image, entry0 and loader.conf to phone
`/var/lib/surface-duo2/wake-policy-20261010/retired-fallback/` and copied backup
locally under the artifact directory. Selected current input-fix entry1 as
default before removing only old entry0 and its fw1 UKI. All other boot files
unchanged except intentional loader default; rescue/firmware preserved. ESP
free 208,039,936 bytes. Restore old image/menu from backup if ever needed;
do not blindly restore its loader.conf over a later entry layout.

Final OCI transfer/staging in progress; no reboot or live package installation.
README `tests/README.duo2-wake-policy.md` describes opt-in build/validation.

Staging subsequently completed successfully. Phone blob hashes and expected
manifest verified; bootc switch/finalize reports expected new verity-required
root. Installed UKI hash matches audited build; running input-fix UKI and all
rescue/EFI payloads unchanged. Manual rescue menu entries restored. Bootc
renumbered entries: input-fix rollback is now entry0 and remains default;
new entry1 is labeled `Pocketblue WAKE POLICY TEST (Oct 10)`. Input-fix label
restored explicitly to keep manual selection unambiguous. No reboot performed.
Evidence `phone-stage.log` and `staged-check.log` in wake-policy artifacts.
Next user selects WAKE POLICY TEST, then verify package/absence of trial hooks
and perform resume/input/OSK/sensor/audio tests. Packaged policy not yet booted.

First packaged wake-policy boot verified Oct10 12:49 UTC: expected root
`6a818c3d...12a3d06`, boot ID `eba6cf4c-3e32-4968-bb48-3256abd916c5`.
Wake-policy r1, input/resume r4 and Shell r1 installed, RPM verification clean.
Packaged pre/ExecStopPost hooks resolve correctly, no runtime ADSP trial or
pending restoration/input state. ADSP wake enabled while awake, D6 ready,
all three workers and sensor proxy active, no failed units, SELinux enforcing.
Logged-in Shell loads both packaged overlays. No service restarts performed.
Physical baseline and packaged suspend test pending. Evidence
`artifacts/pocketblue-wake-policy/first-boot.log`.

User confirmed touch, reported autorotation absent. No suspend in this boot;
wake-policy hook has not run. Proxy/SLPI active, HasAccelerometer true but
orientation undefined, user orientation-lock false. Short diagnostic claim via
monitor-sensor produced right-up/vertical updates, so dead hardware/SSC stream
not established. Registry temp.json write failures and zero mount-matrix
warnings captured but causality unproven. Restarted only iio-sensor-proxy.
Initially capability false during asynchronous discovery; after discovery,
HasAccelerometer true, right-up, Mutter PanelOrientationManaged=true. Physical
recovery awaits user confirmation; no GNOME/input restart or remoteproc reset.
Evidence in wake-policy artifacts: `autorotation-before.log`,
`autorotation-monitor-before.log`, `autorotation-proxy-restart.log`,
`autorotation-after-discovery.log`. Investigate startup subscription/discovery
race if recurring; restart is recovery, not a root-cause fix.

User subsequently confirmed autorotation works. First packaged suspend cycle
on Oct10 entered sleep at 12:59:39 UTC and returned at 13:09:58 (619 seconds
between journal messages). User confirmed everything recovered after the
requested both-panel touch, rotation and OSK checks. ADSP wake disabled by
packaged pre hook and restored to enabled by post hook. Input recovery finished
at 13:10:13 (15 seconds after return); D6 ready, all three input workers and
sensor proxy active, no pending input/wake restoration files and no failed
system units. This is one successful physical cycle, not proof of long-term
reliability, deep-power residency or reduced battery drain. Audio playback
remains to be checked: internal speakers are selected but muted at volume 0.
Evidence: `artifacts/pocketblue-wake-policy/packaged-suspend1-result.log`.

Post-resume audio test did not pass physical validation: three bounded
PipeWire audio-test-signal playbacks at 25% completed successfully but user
heard nothing; previous 0%/muted state was restored. User subsequently tested
GNOME audio at 100% and heard only very quiet output. Read-only inspection
found the internal speaker route selected, both SpkrLeft/Right PA controls at
29 (+18 dB), both WSA_RX digital controls at 84 (0 dB), DAC/BOOST/COMP enabled,
and expected RX routing. No hardware gain increased. Installed Duo2 HiFi UCM
matches the reference profile. This does not establish whether the problem is
resume-specific; fresh-boot playback before suspend remains the next baseline
comparison. Do not count audio as recovered based on service status or playback
exit status alone.

Fresh-boot comparison: user booted INPUT FIX TEST (root `640fa49c...913109`),
boot ID `7cadc060-e92e-4ddd-82c8-8688beb7cfc2`, with no systemd-suspend entries.
Three 25% test signals completed, restoring the previous 100% setting. User
confirmed output remains very quiet. Thus suspend and the optional wake-policy
package are not necessary triggers. At restored 100%, PipeWire reports unity
channel/soft volumes and no mute; PA controls remain +18 dB and WSA digital
controls 0 dB. The device BootSequence's conservative -36 dB settings are not
the current mixer state. Amplifier COMP ports are enabled while WSA_COMP1/2
are disabled (as configured by shared UCM includes); this is a configuration
lead, not a proven cause. No gain or compander changes made. Next isolate
PipeWire versus the ALSA/hardware path using controlled, low-level playback.

Direct ALSA comparison completed using
`artifacts/pocketblue-wake-policy/direct-audio-test.py`: four-second stereo
440 Hz PCM at -30 dBFS with short fades. Merely suspending the PipeWire sink
left ALSA busy; stopping audio units raced desktop reactivation. Temporary
runtime masks on the five audio units allowed the test. Saved ALSA mixer state
was restored before playback and again afterward; all temporary masks removed
and all five units verified active. User heard louder output than the earlier
PipeWire test, but still quiet. This is subjective, not a measured gain
comparison; the intentionally attenuated signal prevents concluding hardware
under-amplification from that observation alone. Next compare actual mixer and
stream levels during matched playback; do not raise amplifier limits.
At the subsequent continuation, USB networking was absent (172.16.42.1 routed
via the host's default LAN gateway) and the last Wi-Fi address 192.168.1.251
was unreachable. No further live changes or playback performed.

Oct18 separated listening tests at -20 dBFS: user heard nothing through
PipeWire, but described direct ALSA as reasonably loud. Same PA/digital mixer
settings during both. Silent playback inspection then showed PipeWire opening
the hardware as S24_LE, despite a S16LE source; unity stream/sink volumes.
Installed diagnostic `/etc/wireplumber/wireplumber.conf.d/91-duo2-speaker-s16-test.conf`
(source in wake-policy artifacts), matching only the Duo2 internal speaker
node/card and setting `audio.format = "S16LE"`. Restarted only WirePlumber.
Silent verification now shows hardware S16_LE, stereo 48 kHz, sink volume 1.00.
Listening validation pending; do not yet call this a fix or package it.
Rollback: remove that diagnostic override and restart the user's WirePlumber.

User confirmed the subsequent PipeWire -20 dBFS tone was audible and similar
to direct ALSA. Speaker-only S16LE workaround is physically validated for this
boot; reboot/resume playback validation remains outstanding. Hardware-config
RPM release 56 now ships the equivalent rule under `/usr/share/wireplumber/`
without changing the reference UCM, pen descriptions or gain limits. Local
noarch RPM/SRPM build and `%check` passed in `/tmp/duo2-hardware-rpm.PQCBTi`.
No COPR submission, push, image rebuild or live RPM install performed. Phone
continues using the persistent diagnostic `/etc` override. Retire that override
when a future image containing the packaged rule is verified. Underlying
24-bit kernel/DSP failure remains unproven; do not describe it as repaired.

GNOME Sound validation: after requesting a 25% volume test, user confirmed
both speaker channels work with the S16LE override. This validates desktop
playback as well as pw-play, not just direct ALSA. Post-suspend listening test
is next; current boot remains INPUT FIX TEST rather than WAKE POLICY TEST.

Oct18 09:54 UTC suspend validation: user confirmed sound recovered, but journal
shows the suspend attempt failed, not a successful sleep interval. Qualcomm
Bluetooth `hci_uart_qca serial0-0` / `qca_suspend` returned -110 for both deep
and fallback s2idle. systemd-suspend failed at 09:54:07; input recovery completed
at 09:54:23, D6 ready, boot ID unchanged. Count this only as audible playback
after aborted suspend. Bluetooth suspend timeout is the next blocker; repeat
audio validation after a genuine suspend once isolated. No Bluetooth settings
changed yet and failed-unit evidence retained.

Retry requested Oct18 09:55:44 UTC: saved observed rfkill state hci0/id0
soft-unblocked, hard-unblocked; `bluetoothctl show` reported no default
controller. Temporarily soft-blocked only rfkill id0 (Bluetooth), verified
Wi-Fi stayed unblocked, and requested suspend. Awaiting manual wake/result.
IMPORTANT: restore Bluetooth with `rfkill unblock 0` after confirming it still
identifies hci0; this temporary diagnostic block is not a permanent fix.

Retry failed identically: at 09:55:47–48 `qca_suspend` returned -110 for deep
and s2idle despite hci0 rfkill being soft-blocked. User confirmed no sleep.
Input recovery completed at 09:56:03, D6 ready. Verified rfkill0 still hci0/
Bluetooth and restored soft-unblocked; Wi-Fi unchanged. Radio soft-block is
therefore insufficient to bypass this driver's failing PM callback. Driver
is `/sys/bus/serial/drivers/hci_uart_qca`, device serial0-0. No unbind/reset
performed; a scoped Bluetooth driver rebind is a possible next diagnostic,
not yet a validated recovery. Real suspend/audio validation remains pending.

Oct18 09:58: targeted serial0-0 unbind/rebind completed; verified exact
hci_uart_qca driver and qcom,wcn6855-bt compatible before changing binding.
Firmware download/setup completed, but BlueZ still has no default controller.
`btmgmt extinfo` identifies an unconfigured controller missing public-address.
No address invented or provisioned. rfkill hci0 is now id2, soft-unblocked;
Wi-Fi id1 unchanged, D6 ready. Do not reuse old rfkill id0. Prior pmOS helper
explicitly unbound Bluetooth for suspend and restored its saved address after
rebind; current Pocketblue input helper does not do that. Reset alone has not
established a suspend fix. Next isolated test can leave Bluetooth unbound for
one suspend and rebind afterward, with user readiness first. Factory address
source documented in phase14 is stock persist `/bluetooth/.bt_nv.bin`; no
matching local provisioning file was found in the inspected live directories.

Oct18 09:59:30 UTC: user ready; verified D6 ready/no pending input recovery,
exact Bluetooth serial0-0 driver/compatible, then unbound only serial0-0 and
queued suspend. Bluetooth deliberately remains unbound for this single test.
NEXT: after wake, inspect suspend journal and rebind serial0-0 to
`/sys/bus/serial/drivers/hci_uart_qca/bind` if still unbound. No persistent
disable rule installed; Wi-Fi untouched. Await physical wake report.

Successful real sleep with Bluetooth detached: kernel recorded deep suspend
09:59:31–10:03:10 (219 seconds), then another 10:03:46–10:04:01 (15 seconds).
Both systemd operations succeeded on unchanged boot ID; cause of the second
request/wake not established. Input recovery finished 15 seconds after each,
D6 ready. User confirmed sound recovered. Thus S16LE speaker playback now has
physical post-suspend validation, with Bluetooth detached for isolation; this
does not establish battery drain or full-system sleep reliability. Reattached
serial0-0 afterward, verified hci_uart_qca binding, no failed system units.
Bluetooth functional recovery/public-address provisioning remains unresolved,
and reattaching may restore the earlier suspend blocker. No permanent sleep
workaround installed.

## Low-brightness regression investigation (2026-11-13)

Both panels were at raw brightness 199/2047. The current Fedora Mutter package
lacks the accepted pmOS hybrid-dimming patches, and neither backlight has its
flicker-free udev tag. Restoring those in candidate packages, not yet deployed.
A direct 560/560 check still flickered on the left; right was stable. Therefore
the old 560 threshold is not yet acceptable on the current platform. Testing
640/640: user confirms both stable. The panel driver synchronizes both values;
candidate floor is therefore 640 for both. Evidence and build logs:
`artifacts/brightness-flicker-20261113/`. Separate GMU timeouts remain unresolved.

Minimum-brightness trial accepted: new GNOME PID31968 maps the staged patched
Mutter. Logical minimum20 yields physical brightness and actual_brightness640
on both panels; user confirms both flicker-free. Slider transitions and durable
RPM/image deployment remain pending. The user-only override and udev tags persist
across login/reboot, but the greeter still uses vendor Mutter.

User also confirms both panels remain stable through repeated minimum/high
slider sweeps, with no reported flashes, stale images or uneven dimming.
Minimum and transition acceptance is specific to GNOME; KWin remains separate.

Permanent brightness image 9908fda1… built and staged with verified unchanged
kernel/initrd/DTB, matching independently computed composefs digests and preserved
2d620b19… rollback. Mutter duo2.2, hardware-config58, Rust input4 (Mutter dependency
relaxed; identical accepted input source). Staged configuration/boot checks pass.
Normal activation reboot appears stalled (USB ping alive, SSH closed, no ADB or
fastboot); manual power-button restart required. Post-boot acceptance pending.

## Packaged deployment verified after restart

Boot356a0387-e197-4584-a882-0a0418d82b7b uses expected9908fda1… root.
All package payloads, Rust binaries/services, SELinux and input preflight pass;
no failed system units. GNOME PID2808 maps vendor /usr/lib64/libmutter-18.so.0.0.0.
Archived and removed the temporary user library override, duplicate /etc udev
rule and migration-only vendor override after exact-content checks. Packaged
99-duo2-packaged-mutter.conf still clears LD_LIBRARY_PATH. Both vendor udev tags
read640. Logical minimum20 produces physical640/640 after cleanup.
Final post-boot physical confirmation requested; trial minimum and slider sweeps
were already accepted. Rotation/wake and KWin brightness remain separate checks.

Post-reboot physical acceptance: user confirms both panels flicker-free at
minimum brightness with the packaged fix. GNOME low-brightness regression closed.
The response did not separately confirm touch/pen; retain automated input checks
as automated evidence only.
