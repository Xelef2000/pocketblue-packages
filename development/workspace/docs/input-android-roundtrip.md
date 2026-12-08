# Touch and pen: reliability and Android reference round trip

Started 2026-10-18 at the user's request. Target: reliable boot/resume input
and Android-quality tracking in Pocketblue. This is not a claim of equivalence
or a license to publish the vendor library, firmware, or private device data.

## Current offline checkpoint — 2026-11-09

The user confirmed that Linux needs flashing again and requested completion of
pen work from existing recordings first. Do not start restoration or request a
new physical recording while useful offline work remains.

The pen parser passes all eight recordings (156,820 frames), including a
continuous audit of 1,285,828 parser-state comparisons. Complete manager
substitution passes all seven eligible recordings: **142,327 frames and 199,229
processing windows**. Data-only memory replay also passes that entire eligible
corpus, without executable library segments or instruction emulation during
processing. The older interpolation-pause recording still reaches out-of-range
DFT selector 255; its parser and other bounded stages remain usable separately.

A standalone Python replay archive now loads exported private initialization and
model data instead of a native library. It runs with isolated Python and site
packages disabled. All seven eligible standalone recordings pass (142,327 frames and 199,229
windows), matching report bytes, summary counts and storage-write events. The
verified algorithms, fixture loader and reproducible archive builder are now
integrated in `tools/touch-re/`. The
reproducible archive and exact evidence are tracked in
[pen manager and runtime reconstruction](pen-manager-runtime.md).

The 100- and 105-component compositions pass all seven eligible recordings.
The expanded pen suite passes 226 tests; its two initially skipped private-libm
checks subsequently pass separately. The latest manager/conversion/verifier
integration passes 18 tests. Whole-flow hooks supersede nested leaf hooks, so
zero leaf-hook counts are not claimed as separate coverage.

These results do not resolve the older slow-fast/interpolation-pause Android
projection discrepancies or establish live Android parity. Private model and
calibration data remain required. Some arithmetic follows the shared host-math
oracle convention; retained smoothing doubles can differ from native Eigen by
one ULP despite matching emitted reports. Active feedback transport, live Linux
integration and ARM64 saved-data replay remain unvalidated.

Details: [parser](pen-parser-reconstruction.md),
[interpolation/core](pen-interpolation-flow.md),
[position and pressure](pen-position-pressure-core.md),
[outer postprocessing](pen-outer-postprocessing.md), and
[manager/standalone runtime](pen-manager-runtime.md).

## Ordered gates

1. Preserve and validate a reflashable current Linux installation before Android.
   - Inventory partition identities, GPT, active composefs digest and boot files.
   - Save mutable configuration and boot payloads privately, with hashes.
   - Boot existing RAM recovery; verify Linux root is unmounted, then take a
     consistent block-level root snapshot preserving fs-verity/xattrs/SELinux.
   - Validate the snapshot read-only and its paired UKI/root digest. Optionally
     derive an Android sparse image and verify expansion byte-for-byte.
   - Revalidate stock restore procedure and exact target partitions, preserving
     access to fastboot. No generic whole-disk Pocketblue installer.
   - Prove Linux recovery/boot from the saved artifacts before wiping for Android.
2. Restore matching stock Android, using the stock kernel for the reference.
   Earlier custom Android kernels lacked working touch and are not a baseline.
3. Capture paired raw HID reports and Android input output with timestamps,
   runtime settings, panel alignment and controller firmware identity. Tests:
   edges/corners, small targets, taps/drags, close multitouch, pen hover/buttons/
   eraser, palm rejection, quick panel crossing, rotation/posture and suspend.
   Ask for readiness before every physical capture; never capture password input.
4. Extend existing offline reverse-engineering/replay work. Separate observed
   behavior from hypotheses; record artifact hashes and replay assumptions.
   Reimplement understood behavior in maintainable Linux code with regression
   tests, rather than distributing proprietary binaries or claiming source
   recovery. Do not presume every stock algorithm is needed or active.
5. Restore Linux, verify boot/network/display/input/audio and restore private
   settings, then compare changes against recorded stock reference cases.
6. Reliability is a separate track: controller readiness and worker lifecycle
   must pass repeated cold/warm boots and real suspend cycles. Active services
   alone do not prove input. Track recovery latency and actual touch/pen events.

## Current baseline and gaps

- Running INPUT FIX TEST root starts `640fa49c52f42352`; kernel pb3. The newer
  WAKE POLICY TEST remains an additional entry, not the running baseline.
- Oct18 cold boot had D6 zero-header/unresponsive errors and `not ready`;
  controlled unbind/rebind plus staggered workers restored readiness/login.
- A Bluetooth driver timeout independently blocked sleep. A radio soft-block
  did not help; detaching serial0-0 allowed real deep suspend. It was rebound
  afterward. Account for this blocker when judging input sleep tests.
- Working S16LE speaker override currently lives in mutable `/etc`; package
  release 56 built locally but is not in the running immutable image.
- Live root: sda9, PARTLABEL pmOS-root, filesystem label pocketblue_root,
  approximately 100.4 GiB partition, 28 GiB filesystem used. Resolve by UUID/
  PARTUUID again before every read/write; device names are not sufficient.
- ESP: sda8, PARTLABEL pmOS-ESP, 2 GiB partition containing a 511 MiB FAT
  filesystem; only about 46 MiB free. Preserve Mu and RAM rescue payloads.
- Existing fw1-espfix flash export is older than the input fixes. It is not an
  adequate substitute for backing up the running installation.
- Local private OCI input-lifecycle and wake-policy candidates still exist.
- Android OTA 2023.501.541 and TWRP artifacts are present under Recovery.
  Presence alone does not validate their integrity or current bootability.

## Existing research to reuse

See `android-touchscreen-stack.md`, `phase10-touch.md`, `phase20-pen.md` and
`phase30-input-edge-precision.md`. Library: `/vendor/lib64/c1/libsurfacetouch_c1.so`;
host: `vendor.surface.touchpen@1.3-service`. The ARM64 offline replay harness
under `tools/touch-re` already processes recorded heatmaps, but has no paired
Android ground truth and does not establish pen/palm or live equivalence.

## Backup evidence

Private directory: `artifacts/input-android-roundtrip-20261018/`.
Initial live inventory and `/etc` + `/boot` archive have been captured. Tar
listing completed successfully and SHA256SUMS records the archive/inventories.
Private directory is mode 0700 and files 0600. A recursive boot payload hash
manifest supplements the initial inventory (which skipped a nested directory).
This
archive is a configuration/boot backup, NOT a consistent rootfs snapshot or
proof that Linux can be reflashed. Do not restore Android until gate 1 passes.

Archive verification also independently hashed both extracted-in-memory UKIs
against the captured live manifest. Archived rescue UKI matches the previously
hardware-validated SHA256 `e7c5dddb5159db365cd628fc27190ec6ba8f84192984f60125b9608cca76a3a5`.

### Exact backup preflight identities (must be rechecked live)

- Linux root PARTUUID `e0073649-86ce-49f8-8ac4-ca18706b270b`, filesystem UUID
  `0a779a18-7375-4429-9699-4047461af10e`, size **107845840896 bytes**.
- ESP PARTUUID `6e9bd9bc-3538-454f-a2fe-56c5bf0e6aef`, filesystem UUID
  `4D7A-08DC`, size **2147483648 bytes**.
- The old fw1 documentation's root filesystem UUID is obsolete; do not use it
  to select a live source or restore destination.
- Verify `duo2.uki_diag=1`, expected model/kernel, RAM root and no mounted phone
  filesystems before reading either block device. Save output as evidence.
- Capture into a new private `.partial` file with exclusive creation. Confirm
  transport success, exact byte length and independent source/destination hashes
  before renaming it as a verified image. Do not treat an interrupted stream as
  a backup. Run read-only filesystem checks; never repair the only saved image.
- Preserve full partition length/fs-verity metadata; don't shrink or reconstruct
  this live-state snapshot from a tar archive. Host has sufficient free space
  for a raw snapshot and validation copy as of the initial inventory.

Stock OTA ZIP passed `unzip -tq` on Oct18. Local OTA and TWRP hashes recorded
in private `stock-recovery-SHA256SUMS`; this establishes local integrity and
identity, not publisher authenticity or TWRP bootability. RAM recovery SSH
still timed out on the latest check; no root-partition backup started.

RAM recovery subsequently appeared on host USB `enp102s0f3u1`, MAC
02:00:00:00:42:02. Applied temporary IPv4 172.16.42.2/24, never-default, with
`nmcli device modify` (no LAN changes). Its SSH key matches the locally saved
rescue public key, fingerprint `SHA256:ElKvzpqIWEyUs6OvHmNsP91+NmRQkaPG+X7KpPiAyLs`;
separate pinned `rescue-known-hosts` created, normal phone pin unchanged.
Verified rescue marker, pb1 kernel, RAM root, no mounted phone filesystems,
root/ESP UUIDs and root sector count 210636408 (512-byte units). Battery 97%.

`capture-root.py` now reads /dev/sda9 via compressed SSH, after repeating
identity/unmounted checks. Private exclusive `.partial` destination, sparse
zero handling, exact byte-count/SSH exit validation, fsync and local hash
readback required before final rename. Capture started as exec session 81552;
poll this handle before assuming completion/restarting. No phone writes.
Independent source hash, read-only ext4 check, ESP block backup and actual
restore validation remain pending. Do not restore Android yet.

Restore procedure audit while capture runs: `android-pmos-transition.md`
documents the previously exercised Android round trip, but its external
`ubtouch/.../extracted_20251027_094522` boot/vendor_boot/dtbo/vbmeta images are
no longer present. Matching images must be re-extracted from the checked OTA
and verified, not substituted from another version. The old Mu gzip backup
passes `gzip -t`; capture the currently installed boot_a too before relying on
it. The old tar-root restore instructions apply to pmOS, NOT this fs-verity
Composefs Pocketblue installation: use the verified block image here.
The historical procedure relied on intact stock slot-A super, which must be
verified again before selecting a minimal Android restore. Do not assume it
is intact solely because it booted in August.

Stock boot artifacts re-extracted successfully into private `stock-images/`:
boot (96 MiB), vendor_boot (96 MiB), dtbo (24 MiB), vbmeta (8 KiB),
vbmeta_system (4 KiB). Used upstream https://github.com/ssut/payload-dumper-go
at commit c3a50ba8d784764c06143c1f82971cd81a77f9d6, built locally with its
requested Go 1.27 toolchain; no verification-disabling flags. Extraction exited
0. Payload size, SHA256 and metadata SHA256 independently matched the OTA's
payload_properties.txt. Recorded output SHA256SUMS and full partition listing.
This verifies against locally supplied OTA metadata, not independent publisher
signature authenticity. No extracted image flashed. Root capture session 81552
still active; last observed 3% at 150 seconds.

Built a minimal static ARM64 read-only SHA256 helper (`hash-source.go`) and
uploaded it only into rescue `/tmp/hash-source`. Verified empty-input SHA256
and independent host/phone hashing of `/proc/cmdline` agree. This enables an
independent source hash without a second 100 GiB network transfer. Do not run
it against a mounted or changing filesystem. Root capture still active; last
observed 4.6% at 240 seconds. Stock system/system_ext/product/vendor/odm
extraction started locally, exec session 22818; poll that handle before
assuming completion. These are private reference/fallback
artifacts only, not authorization to flash super without inspecting it.

Logical-image extraction exited 0 and all five local image hashes were saved.
Current installed Project Mu `boot_a` captured independently (not the old
August backup): verified PARTLABEL boot_a and 134217728-byte size, then a
second device read via hash-source matched local SHA256
`2350861e7caa7de6497facfd584352ad59bff0a20acadd2156da559d5da31c24`.
Artifact `current-boot_a.img`; source evidence `current-boot_a.source-hash`.
Root capture remains running, last seen 7.3% at 360 seconds. An independent
device root SHA256 read has also been started into `linux-root.source-hash.partial`;
require successful SSH completion and exact byte count before accepting it.

Independent root source hash completed with SSH exit 0 and exact byte count
107845840896: `d9a6cac310e997dc75b82ea78d57f8967b6383f34cc6e3e0f6831eb4cd0fd4dd`.
Evidence renamed `linux-root.source-hash`; the root stream is still in progress
and must match this hash before acceptance.

ESP capture completed with exit 0 and exact byte count 2147483648. Independent
device reread and local SHA256 both match
`1a9581d7038fa08aa299179bab7bcfca35da3fb718e73c695e14d5c1e4951622`.
Renamed `current-esp.img`; `fsck.fat -n` exited 0 (27 files,
119153/130784 clusters), without modifying the image or device.

Offline stock touch-library replay smoke test passed: 150 historical frames,
38 reported contacts (state_7=32, state_2=6), result
`artifacts/touch-re-work/roundtrip-20261018-smoke.json`. This only verifies the
existing harness can run the reference library, NOT Android accuracy or pen
parity. No live phone input was captured for this test.

Re-read the WOA uninstall guide on Oct18. Its partition deletion instructions
must not be copied verbatim: this device has only ESP/root at indices 8/9,
not the example's ESP/Windows/userdata trio. Preserve indices 1–7 and use the
saved exact sector geometry for the Pocketblue return. Stock slot-A contents,
TWRP bootability, complete root backup and restore validation remain gates.

Saved ESP inspection additionally confirms `bootc_fedora-44-0.conf` is the
default, points to the 640fa49c composefs UKI, and that UKI extracted directly
from the FAT image hashes to the previously recorded e32b8647 value. Prepared
private `validate-backup.sh` (shell syntax check passed) for exact root length,
independent source/hash comparison, filesystem identity, read-only e2fsck,
composefs reference/object and paired EFI/Mu hashes. It deliberately refuses
to run on the `.partial` stream. Its fstab output needs human/agent review;
passing it does not claim an actual restore has booted.

## Android capture acceptance protocol

First establish stock touch/pen operation with the stock boot image. If root
is needed for HIDRAW/evdev capture, preserve that unmodified image and document
any Magisk ramdisk modification separately; do not replace the stock kernel
with our old custom Android kernel. Recheck touch after rooting. Do not assume
an OTA's embedded defaults equal the running service configuration.

Before input tests, save build fingerprint, kernel/module identities, library
hash, HID descriptor and device-to-panel mapping, actual alignment files,
service startup/runtime settings, and firmware versions privately. Identify
the service's output event devices by name/capabilities, not event numbers.
Capture raw reports and output events concurrently with a shared monotonic
time basis, without exclusive grabs or changing feature reports. Verify any
observer does not disturb the service. Capture duration, clock choice, dropped
events/overflow and start/end markers must be recorded. A capture with gaps
must not silently become ground truth. The existing replay format is little
endian uint64 timestamp + uint16 report length + raw report bytes.

Start with a short idle/one-finger pilot to validate chronology and mapping.
Then use separately labeled tests for center/edge/corner taps and drags, close
multitouch, pen hover/contact/tilt/buttons/eraser, palm with pen, and quick
panel crossing. Repeat selected tests in folded/rotated states and after real
suspend. Keep timing/position expectations distinct from raw event evidence;
human target misses are not algorithm errors. Stop at explicit readiness
prompts before each physical sequence, and never record lock-screen PIN or
password entry. Prefer a white target background with small clear crosshairs,
no targets in the hinge or outside physical panels.

Compare paired Android outputs to offline replay before tuning Linux. Current
offline replay uses neutral alignment and zero pen/posture inputs, so any
disagreement first requires checking those assumptions, frame loss and service
coordinate transforms. Keep Android-observed behavior, recovered algorithm,
and proposed Linux implementation as separate evidence. Reliability tests
must also distinguish controller readiness, report arrival, daemon output and
compositor routing: successful service startup alone is insufficient.

## Stock super verification (Oct18, RAM recovery)

Read-only source identity: sdg1 PARTUUID
`785c2736-9e66-4bfa-e5b0-cd3c287f151f`, 29360128 512-byte sectors.
Captured only the first 4 MiB into `super-metadata-prefix.bin`; this is metadata
evidence, NOT a complete super backup. Host `lpdump --all` accepted it;
output `super-layout.txt`. Metadata slot 0 contains stock-named A partitions
plus an unrelated `system` entry. Other slots have different/stale layouts;
do not select B or infer its contents from the old August documentation.

Built private read-only `hash-extents` ARM64 helper, tested concatenated ranges
against a whole-file SHA256 locally, uploaded only to recovery /tmp. Independently
hashed the slot-0 extents in logical order directly from sdg1 (512-byte sector
units). SSH completed with exit 0. All five logical byte lengths and SHA256s
match the freshly extracted 2023.501.541 OTA images:

- odm_a: 1249280 bytes, two extents, hash 405a6c7c…
- product_a: 4035895296 bytes, hash 0b98b628…
- system_a: 1211584512 bytes, hash 921a781d…
- system_ext_a: 541798400 bytes, hash 31e98b87…
- vendor_a: 1631506432 bytes, hash 14d3afa6…

Full hashes in `stock-slot-a-extents.sha256` and
`stock-logical-images-SHA256SUMS`. This establishes that the stock A logical
contents are intact, so no super rewrite is planned. It does not prove stock
Android boots yet: boot chain, userdata layout and slot selection must still
be restored after the complete Linux backup/restore gate. No phone partition
was written during this check. Battery was 98%; root copy remains live.

Additional current A boot-chain backups completed with independent device
reread hashes, exact lengths and verified PARTUUID/labels: vendor_boot_a
(100663296 bytes), dtbo_a (25165824), vbmeta_a (65536), vbmeta_system_a (65536).
Private `current-*.img` files and corresponding `.source-hash` records preserve
these before the planned stock-image replacements. Capture script's first run
processed only vendor_boot_a because SSH consumed loop stdin; added `ssh -n`,
revalidated/preserved the completed file, and captured/verified all three
remaining targets. No backup was overwritten and no phone partition written.

Sparse restore preparation: local img2simg/simg2img 16 MiB zero-image round trip
matched byte-for-byte. Converter emitted one FILL(0) chunk, not DONT_CARE.
Private `audit-sparse.py` checks the AOSP sparse header/chunk framing, exact
expanded size/coverage and rejects DONT_CARE/unknown types. Eight positive and
negative tests pass (fill/raw, don't-care, truncation, coverage, trailing data,
invalid size, short header). Format reference:
https://android.googlesource.com/platform/system/core/+/master/libsparse/sparse_format.h
This is preparation only: the real root stream is still incomplete (31% last
observed), so no root sparse image has been generated. The real image must
also pass expansion/byte comparison and device readback; the framing audit
does not verify payload integrity or prove a successful hardware flash.

Also preserved current persist (32 MiB), metadata (16 MiB), misc (1 MiB), and
uefivarstore (512 KiB), with PARTUUID/label/size checks and matching independent
device/local hashes. All are private `current-*.img`/`.source-hash` pairs.
These are recovery/evidence copies, not authorization or instructions to
restore calibration/security state automatically. No writes to these phone
partitions are planned. Read-only inspection of the metadata image shows the
existing Android OTA/GSI directory structure; retain it for restore diagnosis.

### Full root snapshot completed and validated

Capture session 81552 exited 0 after exact-length capture, fsync and independent
local readback. Final `linux-root.ext4`: **107845840896 bytes**, SHA256
`d9a6cac310e997dc75b82ea78d57f8967b6383f34cc6e3e0f6831eb4cd0fd4dd`,
matching the separate source-device SHA256. Actual sparse host allocation is
about 48 GiB. RAM recovery still has no phone disk filesystems mounted; battery
100%. No phone partition writes during backup.

`validate-backup.sh` exited 0; evidence `backup-validation.log`. Full checksum,
ext4 identity, all five read-only e2fsck passes, active composefs image/object,
deployment fstab, EFI FAT check and paired UKI/Mu hashes passed. Fstab explicitly
mounts `UUID=4D7A-08DC /boot vfat umask=0077,nosuid,nodev,noexec 0 2`, as expected.
No repair was requested or performed. Offline snapshot validity is established;
actual restoration and boot are still not demonstrated for this snapshot.

Started host-only `package-root.sh`: img2simg, strict sparse framing/coverage
audit, simg2img expansion, full byte comparison, then final hash/rename. It
refuses existing output files. Do not use partial outputs for flashing or
restart packaging while its process remains live.

Sparse packaging session 13868 completed with exit 0. Final
`linux-root.sparse.img`: **38986475860 bytes**, SHA256
`e877e0b6dcc6f58d09a8a49f2f9acbd3f62e14fb8a26f3b6acc0b3d2dc560468`.
Audit: 210070 RAW and 210723 FILL chunks, no DONT_CARE; expanded size exactly
107845840896. `simg2img` expansion compared byte-for-byte equal with the verified
raw snapshot. `sparse-packaging.log` and `linux-root.sparse.sha256` preserve
results; private `restore-manifest.json` records both image forms and geometry.
The local expanded comparison image is retained, not a second independent
source capture. No phone writes occurred.

User has been asked to enter fastboot for target/preflight and restore testing.
Latest `fastboot devices` is empty; do not run a waiting flasher or assume the
phone changed mode. Full backup and offline packaging gates pass; actual
restore/readback/boot remains pending before Android layout changes.

### Hardware root restoration test started

Phone was still in RAM recovery. Tried `systemctl reboot bootloader` (rejected
as too many arguments); inspected this systemctl's help and used
`systemctl --reboot-argument=bootloader reboot`. It printed a missing system-bus
warning but the reboot actually succeeded: fastboot enumerated serial
0F01V80213900A, product surfaceduo2, unlocked yes, slot a. Root size
0x191C1CF000 and ESP size 0x80000000 match saved geometry; max-download-size
805306368. No need for a user button press for this transition.

Started explicit `test-root-restore.sh`, exec session **3596**, log
`root-restore-test.log`. It rechecks exact serial/product/unlock/slot/partition
sizes and the complete sparse SHA256, then writes ONLY `pmOS-root` with
`fastboot -S 256M flash`. SHA passed and transfer started, 149 sparse chunks.
Poll this live handle; do not restart, reboot or unplug mid-write. Mu, ESP,
rescue and Qualcomm partitions are not targets. An AVB-footer-copy warning
for the sparse root image is not itself a flash failure. Completion/readback
and boot validation are pending; do not restore Android yet.

Restore monitoring update: chunks 1–145 reported both send/write OKAY. Chunk
144 took 109 seconds. The same session 3596 is now waiting on the send of
chunk 146/149, with no terminal result or error. Host fastboot PID 275277 is
waiting in `usbfs_start_wait_urb`; phone remains on USB bus 5 port 1 at 480M.
Host kernel log inspection found no recent reset/disconnect for that port
(unrelated bus-7 disconnects must not be mistaken for the phone). URB count
554255 was unchanged across two observations. This does not prove device-side
write progress, but neither does an observation timeout establish termination.
Do not start another fastboot operation or reboot while this remains unresolved.

Read-only source-image analysis found ~25 GB and ~27 GB of expanded fill/data
in two late 256 MiB encoded-file offset buckets. These buckets are NOT exact
fastboot re-sparse chunk identities, so this only suggests a possible reason
for a long device-side write; it does not diagnose the wait. User was asked
what the phone screen shows, with explicit instructions not to reboot/unplug.
No readback or restore success is claimed. Verified raw/sparse backups and
Mu/EFI recovery copies remain intact on the host.

More precise read-only diagnosis: `inspect-resparse.py` models AOSP libsparse
import merging and size grouping (sources `sparse.cpp`, `backed_block.cpp`).
It predicts exactly 149 groups, and **all 146 emitted fastboot encoded KiB
sizes match**, including the first groups and current group. Output is
`resparse-model.txt`; this is a diagnostic model, not a flash-image generator.

| Group | Encoded bytes | Expanded bytes actually assigned (excluding skip padding) |
| --- | ---: | ---: |
| 143 | 263937804 | 1869787136 |
| 144 | 258586296 | 263024640 |
| 145 | 264533676 | 25155330048 |
| 146 | 268202556 | 375504896 |
| 147 | 265074436 | 383664128 |
| 148 | 268432208 | 7553597440 |
| 149 | 155874552 | 20285894656 |

Thus chunk 146 itself is NOT a multi-tens-of-GB fill. The preceding chunk 145
is. The long waits reported during the *next send*, with nearly immediate
write acknowledgements, suggest deferred bootloader work from the preceding
flash command may be delaying new downloads. This remains an inference, not
proof of current device progress or a diagnosed bootloader implementation.
Later groups 148/149 also expand substantially; expect that final command
acknowledgement may not alone establish storage completion. Still require
recovery readback and boot, and do not interrupt based on elapsed time alone.
Upstream reference:
https://github.com/aosp-mirror/platform_system_core/tree/main/libsparse

Manual checkpoint: after repeated checks, session 3596 remains live with no
completion/error for chunk 146; no cancellation or reboot has been issued.
The phone screen state has been requested over three consecutive goal turns
and remains unknown. Host-only checks cannot establish whether the bootloader
is still writing or frozen. Further recovery intervention is gated on that
physical check and direction, rather than declaring the process dead from a
timeout. Goal blocked pending user input; the underlying fastboot process is
left running and may still finish. On return, **poll session 3596 / inspect
root-restore-test.log first**, before any new device command. Do not reboot or
start another flash merely because this note says blocked. No Android restore,
post-flash checksum or Linux boot verification has occurred yet.

Follow-up: user confirmed the screen remained in fastboot. The original write
subsequently completed successfully: all 149 chunks acknowledged, total
4095.029 seconds. Chunk 146 took 1596.414 seconds and chunk 149 took 472.622
seconds. No interruption or retry was necessary. The old session/PID is gone;
`root-restore-test.log` records completion. Hardware readback and Linux boot
verification are still pending, so this is not yet a validated roundtrip.

Confirmed the same fastboot serial and the recorded TWRP image SHA256, then
temporarily booted `Recovery/surfaceduo2-twrp.img` (no persistent recovery
write). Fastboot reported send and boot OKAY, total 12.244 seconds. Waiting
for recovery ADB before checking unmounted partition identities and hashing
the restored root. Android has not been restored.

Recovery ADB appeared as `0F01V80213900A recovery`, with root access. Checked
`/proc/mounts`: neither root nor ESP is mounted. Sysfs confirms sda9 is
`pmOS-root`, sda8 is `pmOS-ESP`; root length is 107845840896 bytes. Uploaded
the existing read-only static hash helper to RAM `/tmp/duo2-hash-source`.
Full root and ESP readback hashing is running in exec session **24607**,
output `post-flash-readback.sha256`. Poll that session before rebooting;
compare both results with the recorded backup hashes. No match is claimed
until the command completes.

### 2026-10-21: hardware readback verified

Returned to recovery ADB with no hash/flash process still running. The saved
`post-flash-readback.sha256` contains complete root and ESP results:

- Root: 107845840896 bytes, SHA256
  `d9a6cac310e997dc75b82ea78d57f8967b6383f34cc6e3e0f6831eb4cd0fd4dd`.
- ESP: 2147483648 bytes, SHA256
  `1a9581d7038fa08aa299179bab7bcfca35da3fb718e73c695e14d5c1e4951622`.

Both match the independently verified pre-flash backups exactly. This validates
the sparse fastboot root write and preservation of the ESP. Neither partition
was mounted in recovery. Issued `adb -s 0F01V80213900A reboot` to validate the
restored Linux boot next. Android restoration remains pending.

User confirmed Linux displayed; USB SSH subsequently returned with the pinned
installed-system host key. Kernel is `7.2.0-rc7-duo2-pb3`, composefs digest
matches the saved INPUT FIX TEST baseline, `/boot` is mounted from sda8, and
the mutable speaker S16LE override is present. `systemctl is-system-running`
reported running with no failed units, but this alone missed restarting input
workers: all three logged missing D6, with no touch/pen devices. Kernel logs
showed invalid zero headers and an unresponsive SPI HID device. This is the
known baseline cold-boot failure, not evidence of a corrupt restored image.

Stopped the input target and workers, checked spi0.0 binding to spi_hid,
unbound for five seconds, rebound and waited for `ready`, then started left,
right and pen workers four seconds apart. Recovery completed; controller is
ready and all three workers active. User touch/pen confirmation is pending.
No persistent input change was made, and this is recovery, not a reliability
fix. Linux boot and host-side restoration checks passed; Android remains
untouched pending the final interactive baseline check.

User confirmed touch works again. Pen interaction was not separately confirmed.
The restored baseline is bootable and touch recovery is verified; the reliability
fault remains open. Proceeding with the previously requested Android reference
roundtrip: battery 98%, all five freshly extracted stock boot-chain image hashes
rechecked successfully, host root/ESP/Mu backups retained at exact recorded sizes.
Requested Linux reboot to bootloader. Only the two custom Linux partitions and
stock slot-A boot chain are planned targets; no Qualcomm firmware/calibration
partition changes, no bootloader relock, no super rewrite.

Temporary TWRP boot succeeded again. Before writes, checked unmounted sda,
4096-byte sectors, exact disk/root/ESP sizes and exact partition rows 8/9.
Replaced only 8/9 with userdata at sectors **97836–26951674**, covering their
combined 109993324544 bytes. Partitions 1–7 retained identical sector rows.
Parted emitted the expected vendor-boundary alignment warning and missing
udevadm warnings. The initial safety script stopped before formatting because
the dynamically recreated partition's sysfs uevent lacked PARTNAME (GPT did
contain userdata). Rechecked GPT row, size, absence of sda9 and mount state,
then explicitly formatted only sda8 as ext4 userdata. mke2fs and sync succeeded;
new UUID `a899fb5e-4e7b-433c-9374-4fada5450125`. Logs:
`android-userdata-restore.log`, `android-userdata-format.log`.

On-device Linux root/ESP are now removed, recoverable from verified host images.
Requested recovery reboot to fastboot for stock slot-A boot chain restoration.

`restore-stock-boot-chain.sh` checked exact serial/product/unlocked/slot A and
the five stock hashes, then successfully flashed boot_a, vendor_boot_a, dtbo_a,
vbmeta_a and vbmeta_system_a and selected slot A. All sends/writes returned
OKAY; see `android-stock-boot-chain.log`. Project Mu in boot_a is now replaced
by stock Android (its verified backup is retained). No super or Qualcomm
firmware writes. Issued fastboot reboot; Android first-boot/setup and stock
touch confirmation are pending. USB debugging will need enabling again after
the fresh userdata setup, so lack of ADB by itself is not a boot failure.

### 2026-10-23: stock Android running, non-root capture preparation

Initial boot reached stock recovery's No command screen. User reports a reboot
and factory reset resolved it. The exact recovery error was not captured, so do
not assert a diagnosed cause. ADB is now authorized; boot_completed=1, build
2023.501.541, fingerprint surface/duo2-eea/duo2:12/2023.501.541/202305010541:user/release-keys,
kernel 5.4.233-qgki-c1-p-2023_501_24. Shell UID2000, no su found.

The stock vendor.surface.touchpen@1.3-service is running. Its combined
surface_touchscreen is event5, 12 slots, X 0..17455 and Y 0..12019.
Raw digitizer hidraw0 identifies 001C:045E:0C1D. A zero-length read/open access
check succeeded as shell. Private middleware/alignment runtime data remains
restricted; do not infer root is unnecessary for the entire investigation.

Added `tools/touch-re/android-paired-capture.go`, a bounded standalone ARM64
recorder. It opens existing raw HID and stock evdev read-only, never grabs input
or changes controller reports. EVIOCSCLOCKID selects CLOCK_MONOTONIC for its
own evdev reader. JSONL includes initial slot state, raw report bytes, evdev
kernel timestamps, userspace read timestamps, counts and SYN_DROPPED markers.
Raw HID overruns are not automatically detectable; report sequence analysis is
still required, and paired timestamps alone do not prove lossless correspondence.

Android blocks sysfs input name access, so device selection uses EVIOCGNAME.
Static ARM64 build and go vet passed. Binary uploaded only to
`/data/local/tmp/duo2-paired-capture`; --probe passed all metadata/clock/slot
checks, with no active contacts. No input reports have been recorded yet and
no root/Magisk/custom kernel was installed. Await user readiness for a 60-second
non-sensitive home-screen touch/pen smoke capture, then validate both streams
before designing edge/precision tests. Never record setup passwords/PINs.

User requested preparing root access. Downloaded the release APK from official
topjohnwu/Magisk v30.7 (latest release returned by GitHub API); SHA256 matches
the GitHub asset digest:
`e0d32d2123532860f97123d927b1bb86c4e08e6fd8a48bfc6b5bee0afae9ebd5`.
Installed app successfully, without flashing or granting root. Copied the exact
stock boot image to `/sdcard/Download/duo2-stock-2023.501.541-boot.img`; device
SHA256 matches host `5123ede6f48d45bd96f12754c8e259f57afd2a4bb8160353e0522c3d7d5d6ca0`.
Stock kernel and boot partitions remain unchanged. Do not reuse the old August
patched image. Follow https://topjohnwu.github.io/Magisk/install to patch on this
device, then pull/hash and inspect the new image before any boot/flash. Preserve
the stock kernel and recovery route; no speculative vbmeta/verity changes.
Prefer the unrooted paired smoke capture first. App installation alone is not
root; protected runtime calibration access is still pending.

User patched the supplied image on this phone. Pulled
`magisk_patched-30700_n5VmH.img` (100663296 bytes). Device and host SHA256 match:
`3b5335084d6c25ed1cb5b4fb907b56ad6a7f79b035ae48c87d41a2ffa7b9c5eb`.
Unpacked both stock and patched images with unpack_bootimg. Their kernel
payloads are identical (44136960 bytes), SHA256
`08bcf7c5526881223da5e1d351c195383aac13d2294ef0e34615cc04bfea92ec`.
Both retain header v3 and an empty command line; ramdisk size changes from
12528706 to 12819994 bytes as expected for patching. Matching printed header
OS/patch fields are not the running Android build identity; use the verified
Android fingerprint instead. This inspection validates kernel preservation,
not successful Magisk boot. No patched boot or flash has been attempted.
Keep this candidate staged until the unrooted paired reference capture.

Unrooted paired capture 01 was interrupted by device sleep/wake; user enabled
Stay awake afterward. Treat 01 as invalid for the planned flat, awake baseline,
not a completed test. Before retry no recorder process remained. Started a new
60-second capture at `/data/local/tmp/duo2-stock-unrooted-paired-02.jsonl`, leaving
01 untouched. Retry completion and stream validation are pending.

Capture 02 completed after 60.0156 seconds and was pulled privately to the
roundtrip artifact directory. Host/device SHA256 agree:
`39116210c021fca9fd17029370aaba96b489296f31aa3a97b7b0e0ebb7aec69d`.
3793 HID reports, 5467 evdev events, 61 contact starts; SYN_DROPPED=0 and no
evdev timestamp reversals. Kernel-event to userspace-read delay ranged
0.0611–8.007663 ms (not end-to-end touch latency). Both panel heatmaps present:
1784 reports ID0x0a and 1783 ID0x3c, each 1000 bytes. Other reports:
0x2f/32 bytes (71), 0xfe/3 (60), 0x30/63 (44), 0x31/255 (34), 0x2e/16 (12),
0x3a/256 (5). No known full pen report families 0x0b/0x0d/0x1a or
0x3d/0x3f/0x4c, no ABS_MT_TOOL_TYPE transitions or key events in stock evdev.
Initial tool types were all zero. Thus this is a useful paired touch smoke
capture, NOT a confirmed pen reference; ask whether the pen visibly worked
and arrange a dedicated pen capture. No claim of lossless raw HID without
sequence analysis, and no precise edge targets/ground truth in this smoke run.

User reports the pen visibly worked during capture 02. Absence of explicit
tool transitions alone is therefore insufficient to reject pen activity; the
stock output is a combined touchscreen and unchanged per-slot fields are not
repeated. Scheduled a dedicated pen-only capture without fingers/palms.

Dedicated `duo2-stock-unrooted-pen-01.jsonl` completed in 60.00225 seconds;
host/device SHA256 match
`19acefa7a7415a42dc0bfbd4ca7ba8668a33496f49b8c601e6ed6e687767e255`.
17087 HID reports, 41609 evdev events, SYN_DROPPED=0, no kernel timestamp
reversals. Userspace event-read delay 0.004605–10.182113 ms, not end-to-end
latency. Pen report families are present: 0x0b/1540 (7345), 0x0b/1557 (2818),
0x0d/2000 (3387), 0x1a/4340 (3387), plus short reports including 0x07 and
0x39. No 0x3d/0x3f/0x4c full-report families were seen. Do not assume these
map to physical sides identically under stock topology; that remains to test.

Initial slot state already contained tool type 1 in slot 10; captured events
include a tool type 15 transition and BTN_TOOL_RUBBER (0x141) press. Pressure
ranged 0–48783; reported X 305–17434 and Y 50–11711. This is a usable paired
pen smoke reference, not precision/latency validation. User said done but did
not separately confirm strokes appeared on both panels for this run.
Both touch and pen unrooted references are now retained before any rooted boot.

User approved temporary Magisk boot. Rechecked patched image SHA256, rebooted
authorized ADB to bootloader, verified surfaceduo2/slot A, and issued only
`fastboot -s 0F01V80213900A boot magisk_patched-30700_n5VmH.img` (using the
private artifact path). Send and boot returned OKAY, total 12.904 seconds.
No persistent boot partition write or vbmeta change. Waiting for Android/ADB
and root verification; fastboot success alone does not establish either.

Temporary boot returned Android build 2023.501.541, stock kernel
5.4.233-qgki-c1-p-2023_501_24 and boot_completed=1. User approved Shell in
Magisk; `su -c id` confirms UID0, context u:r:magisk:s0. No persistent flash.
Live middleware hash matches the previously analysed bd74deec... binary.

Read-only runtime collection: `android-touch-runtime-20261023-v2.tar`, SHA256
`c22a2623d00ffeee79fc9718582a3db0832110c9168c4e048d23797ec8b1cfa9`.
Tar listing passed; saved privately, including touchpen HAL runtime directory,
factory alignment, init rc and IDC. Runtime counters are live, not an atomic
snapshot. The first archive without -v2 is INVALID: adb exec-out included tar's
absolute-path warning before the tar stream. Retained as failed evidence, not
an input to analysis; retry used relative members with -C /.

Factory PixelAlignmentData.bin is present (24 bytes), but runtime
TwoPanelAlignment.bin is absent. Do not assume the preload script succeeded
or that Android depends on that runtime file for edge correction. Current
ScreenRotation bytes are 0000 and HandednessMode is 01. The 24241-byte
687041108.bin decodes as protobuf with DigitizerFW and named sections including
Stylus/Touch/Calib; structure/semantics are not yet established. Private raw
decode saved as android-runtime-blob-decoded.txt. Do not equate this blob with
user-specific calibration merely from its location.

Controller ready, bus/logic error counts 0 (0), device-initiated reset count 0.
Saved private dumpsys input as android-rooted-input-state.txt: combined stock
surface_touchscreen maps raw X0..17455/Y0..12019 to a 2754x1892 pixel surface,
orientation0. This reinforces the need for explicit single-panel reference
captures before assigning Android raw report families to physical screens.
No settings, firmware features or input modes changed, no new interaction
capture started during root inventory.

Left-only pen test completed; user confirmed strokes appeared as expected on
the left screen. Private `duo2-stock-rooted-pen-left-01.jsonl` SHA256 matches
device/host: `a2b2ddc542f57288e1b659912b5fc6212f88d88f9f2d9b15044bfbab75611eb8`.
45.00226 seconds, 5847 HID reports, 9615 evdev events, no SYN_DROPPED or event
timestamp regressions. Raw full pen reports: 0x0b/1540 (2934), 0x0b/1557 (489),
0x0d/2000 (1141), 0x1a/4340 (1141); no full 0x3d/0x3f/0x4c family. Android
tool type transitioned to 1, X range1168–7835 (left part of combined raw range),
Y2750–11488, pressure0–54479. Thus the earlier Linux-derived label "right"
for 0x0b/0x0d/0x1a cannot be applied unchanged to this stock Android capture.
Do not yet conclude report IDs are panel-independent or swapped: collect the
matching right-only control under unchanged posture/orientation first. Short
reports include 0x39; their presence alone is not proof of a full left-family
stream. This was freehand, not a precision/edge coverage benchmark.

Matching right-only test completed, user confirmed correct visible behavior.
`duo2-stock-rooted-pen-right-01.jsonl` device/host SHA256 matches
`fe49da6e8bf30d6f8c86393476005502b311fd4cae21b33726d287608c00f337`.
45.03911 seconds, 11030 HID reports, 26725 evdev events, SYN_DROPPED=0,
no timestamp reversals. Full-report family is AGAIN 0x0b/0x0d/0x1a:
0x0b/1540 (4753), 0x0b/1557 (1781), 0x0d/2000 (2178), 0x1a/4340 (2178).
Android X8926–17455 is on the right of its combined coordinate range;
Y629–11768 and pressure0–65151. Initial slot10 already has tool type1,
explaining the absence of a new tool-type transition in this run.

Controlled pair establishes that outer report family alone does NOT select
the physical pen panel in the current stock flat/open configuration. This
does not invalidate observations under different Linux firmware modes, and
does not yet identify whether nested data, controller topology configuration,
or middleware state carries the distinction. Historical report-family labels
must not be used as universal routing rules. No live driver changes made.
Next: decode nested DFT data and controller/topology state, comparing the
same raw streams against Android output offline before changing Linux routing.

### Replacement scope and first pen ABI milestone

User clarified the target is full behavioral reconstruction toward an open-source
drop-in replacement, with **pen first, touch afterward**. Roadmap and publication
boundaries: `docs/open-pen-touch-replacement.md`. No full replacement exists yet.

Captured the live 1651-byte HID descriptor read-only. Implemented descriptor
length/collection decoding and strict multi-report bundle splitting in
`tools/touch-re/hid_bundles.py`; six synthetic unit tests pass. All four reference
captures split with zero framing errors; normalized summaries are the private
`*-framing-v2.json` artifacts. Initial first-byte-only counts omitted appended
report0x22: left-only has490, right-only1782, unrooted pen2818. Touch smoke has
no bundled extra reports. These are counts of records, not proof of no queue loss.

Static stock service analysis identifies0x22 pen-type/name reporting and the
31-byte pen callback consumer. Producer analysis identifies the preceding
40-byte intermediate record and direct copy into the callback, including device
identity. Assembly checked key offsets/strides; recovered C layouts compile
with static assertions. Detailed evidence/limits in android-touchscreen-stack.md.
This advances the pen output ABI, not yet pen reconstruction algorithms or a
working complete pen oracle. No phone configuration changes or additional live
interaction capture was needed. Next: upstream pen reporter/processing state,
stock pen oracle, then independently implemented algorithms with held-out tests.

Pen-only continuation: added `probe-pen-adaptor.py` using the existing isolated
hash-checked stock runtime. The stock adaptor passes synthetic batches of
0/1/2/9 reports. Expanded test also runs stock FillPenReport for all256 source
flag combinations and verifies output flags plus coordinate/pressure/tilt and
unresolved-tail copies. All pass; private result is
`artifacts/touch-re-work/pen-output-oracle-20261023-v2.json`. No live input
capture or phone changes this turn. This is an executable output-stage oracle,
not an end-to-end pen pipeline or a replacement algorithm.

Static reporter/manager exports under `pen-reporter-20261023` identify explicit
record-region routing via PostureManager and configuration-dependent pen
initialization. FillPenReport decompilation failed at60 and120 seconds; its
small no-logging copy/flag path was instead checked in assembly and executed
in the emulator. Next targets: UpdatePenTargetRegionAndPostion (0x3652d4),
manager Init (0x35d50c), parser-to-DFT processing dependencies. Touch remains
queued after pen; no completion claim for either.

2026-10-23 region continuation: both target exports succeeded, saved privately
under `artifacts/touch-re-work/pen-region-init-20261023`. Getter assembly confirms
the field offsets used by the new `tools/touch-re/probe-pen-region.py` fixture.
The original routing routine and getters pass 720 synthetic cases with zero
external calls; result: `artifacts/touch-re-work/pen-region-oracle-20261023.json`.
Checks include unchanged bytes, manager state, topology counts 0..4, both panel
orders, stitched state, localization flag and odd/even hinge gaps. No phone
changes or physical captures were performed. This validates routing behavior
under declared synthetic state, not complete initialization or raw pen replay.

Pen initialization continuation: private exports `pen-init-inputs-20261023`
identify the manager's dependency order and persistent pressure-curve lookup.
Initial zero-manager attempts correctly failed on missing storage; subsequent
absent-host-ID experiments exposed time/srand requirements. The final fixture
instead supplies an explicitly synthetic saved host ID, avoiding fabricated
random-number semantics. Optional keys 1/0/6 return nonzero (missing); key10
returns a two-byte ID. Requested sizes are respectively 241/24/2 and 2 bytes.

`tools/touch-re/probe-pen-init.py` runs full stock Init (0x35d50c), including
its internal sub-initializers. Bounded logbf/scalbnf/hypotf hooks support the
observed ordinary finite-input numerical setup. Pointer/topology/storage checks
pass; two independent runs yield identical 0x3600-byte manager buffers. Private
checked result: `pen-init-oracle-20261023-v2.json`. Earlier result without these
extra assertions is retained separately. This is a synthetic initialization
milestone, not real capture replay, calibrated output, ownership lifecycle
validation, or bit-exact Android math. No phone state was changed.

Raw pen replay continuation (2026-10-23): exports in `pen-flow-20261023`
separate signal-processing entry 0x360c84 from decoded-report conversion entry
0x3666b8. The host calls the former with InputProcessingInfo+0xd94c after each
successful IsReceivedPenSections call; the latter receives +0xec on a separate
path. New `probe-pen-replay.py` strictly unwraps observed single-auxiliary pen
reports 0x0b/0x0d/0x1a and executes the real parser/window selection. TimerEos
uses an explicit CLOCK_MONOTONIC fixture from HID read timestamps (not real
processing latency); other report types and feedback delivery are not replayed.

Private results under `artifacts/touch-re-work/`:

- `pen-parser-left-full-20261023.json`: all 5,705 selected reports, 7,987 windows.
- `pen-parser-right-full-20261023-v2.json`: all 10,890 reports, 15,246 windows.
  Earlier right `full` filename stopped at the 10,000-report limit; not complete.
- `pen-process-left-bounded20-20261023.json`: 20 reports, 28 processed windows,
  intermediate 32-byte records retained; not compared against Android events.
- `pen-process-left-20261023-v4.json`: 48 windows processed, then acosf input
  1.0000001192092896 fails the host math hook, LR 0x69cb98 (PenSnr phase diffs).
- `pen-process-right-20261023.json`: 29 windows processed, then instruction/time
  limit at 0xc2ab78 (timestamp-difference PLT). Location alone is not root cause.

StockRuntime now includes operand/call-site context when host math raises an
exception. No arbitrary clamping or vendor algorithm bypass was added. Python
compilation and six framing tests pass. Parser completion and bounded processing
are distinct milestones; complete numerical/lifecycle equivalence remains open.

2026-10-23 harness failure investigation:

- Block tracing shows repeated linked-list traversal in speed estimator
  ExtractFeatures (0x65ec9c), not an inherently slow timestamp conversion.
  Calling the original manager singleton construction path 0x2f6c14 before Init
  supplies the embedded container state omitted by the zero-allocation fixture.
  Right replay then passes its first 100 reports/140 processing windows. Earlier
  Init success and deterministic bytes were insufficient lifecycle validation.
- Read-only ADB pull of `/apex/com.android.runtime/lib64/bionic/libm.so` to private
  `artifacts/touch-re-work/android-libm-20261023.so`; device/host SHA256 both
  `021563c4554561098e8d97d8dc297bcc64ce7e141f7384e1550dc1d1fafc6e98`.
  ARM64 acosf at 0x14928 returns NaN via FP arithmetic for |x|>1. Its original
  leaf code now runs in a separate bounded emulator via optional --android-libm,
  including FP status propagation. No rounding-to-one/clamping workaround.
- Added optional four-test stock-acosf regression (domain, endpoints, sticky
  status, finite sanity); all pass. Six framing tests and 720 region cases pass.
- Longer replay reached chrono/time calls. Hooks use capture monotonic timestamps
  and the recorded wall-clock anchor, not the current host time. Timing remains
  HID-read timing, not proven Android middleware dispatch timing.
- A subsequent null call was persistent storage vptr+0x18, key1/241 bytes/option0.
  This now stores recent-pen data only in an emulator-local dictionary, with
  bounded key/size checks. No phone or host persistent-settings writes occur.
- Current private `pen-{left,right}-process-full-20261023-v4.json` are FAILED
  runs, despite their filenames: left 2,398 parsed/3,357 processed windows;
  right 998 parsed/1,397 processed windows. Both stop at 0x3a28e0 from 0x3a9ef4:
  StatsBase counter storage used by PenStudyStats::UpdateRecentPens is not yet
  initialized. Do not bypass it silently or claim full replay completion.

Trace exports under `pen-history-loop-20261023` targeted an interior address
0x65ecb0 by mistake and are not evidence for function boundaries; use original
symbol 0x65ec9c and assembly for ExtractFeatures. The phone remains stock Android;
only read-only library acquisition was performed, with no new input capture.

2026-10-23 telemetry/replay continuation:

- Exports `pen-stats-init-20261023` show counter allocation precedes version-string
  formatting in StatsBase::Init. Full StatsManager Init still needs unsupported
  C++ streams; it is not claimed complete.
- Added explicit partial counter fixture. Stock constructor, manager metadata
  prefix (stop at first StatsBase::Init), each allocation prefix (stop 0x3a07c4),
  and derived initializer execute. All 24 groups' chip/counter vector sizes are
  checked. No telemetry method or signal-processing operation is patched out.
  String metadata, sinks, scheduling and measured CPU usage remain unmodeled.
- Crucially, fixture runs BEFORE pen Init. Otherwise manager+0x3490 caches null,
  even if counter storage is allocated afterward. Added pointer assertion and
  regression test. Failed `pen-*-stats-full-20261023.json` are retained and are
  not the successful results.
- Successful selected-report processing: `pen-left-stats-ordered-20261023.json`
  completes 5,705 reports / 7,987 windows; right
  `pen-right-stats-ordered-20261023-v2.json` completes 10,890 / 15,246. Both report
  end_of_capture and failure=null. Right's first ordered run stopped at missing
  powf; the second adds a finite-input host hook with float argument/result ABI.
- Intermediate record counts 3,992 / 7,890; X ranges 1147..7850 / 8910..17455;
  Y 2765..11495 / 631..11751; maximum pressure 54479 / 65151. These are range
  sanity checks only, not event matching, and use uncalibrated synthetic state.
- All 12 tests pass (six framing, four stock-acosf, two stats-fixture). Python
  syntax checks pass. No phone interaction or state changes in this continuation.

Full host dispatch, report0x22 feedback, factory alignment, runtime persistence,
exact math and lifecycle parity are still unresolved. Next compare intermediate
outputs with timestamped Android evdev pen events before claiming equivalence.

2026-10-23 output comparison and independent-stage continuation:

- Added conservative comparator and five synthetic tests. Requires successful
  full replay and matching capture SHA256; reconstructs metadata slot state and
  rejects SYN_DROPPED. Mutually unique pressure/tool matches within 50 ms give
  696 left / 3,707 right anchors. Median dx/dy: -8/+1 and -6/+1 raw units.
  Right dy reaches 944 during motion. These are subset diagnostics, not a
  full-sequence accuracy score or proof of sample identity.
- Removing consecutive equal (X,Y,pressure,tool) values from present replay
  samples gives 2,892 left / 7,516 right versus Android 2,878 / 7,507. This
  supports unchanged-event suppression as much of the count difference, but
  does not prove why each unmatched sample occurs.
- Exported and tested the full-UEFI alignment reader: persistence key3/24 bytes,
  final two float fields scaled by 0.001, region-dependent ordering. Do not
  interpret the file as six float offsets. Sensitivity replay with both offsets
  0.1268 only changes Y by about -13 units; it does not fix dynamic discrepancies.
- Read-only `snapshot-pen-config.py` queried the live rooted service (PID1151),
  verified middleware SHA256 and read only its configuration/pointer ranges via
  /proc/PID/mem. No ptrace, process stop, injection or phone configuration writes.
  Two reads agree. Live 41,088-byte Zeta config is byte-identical to stored Zeta:
  SHA256 `18a25664e2b454586b8713fcf438351f357f834cfefb8b730c7b524be443e1cf`.
  Active pen alignment pointer contains two zeros, NOT the factory-file values.
  Private snapshot: `artifacts/touch-re-work/live-pen-config-20261023.json`.
  This is current state, not an atomic or historical capture-time snapshot.
- Independent `pen_output.py` passes 65,536 uint16 pressure cases and all 256
  flag combinations through stock reporter/adaptor comparison. Unknown callback
  prefix bytes remain caller-supplied and unresolved. `pen_pressure.py` matches
  the stock pressure smoother over 9,150 synthetic sequence steps, with explicit
  binary32 arithmetic, small-change hold, full-scale exception and state-1 reset.
- All 27 tests pass with the private binary oracles. No Linux package/driver
  changes, production deployment, commit or upload. These are small independently
  implemented reference stages, not a complete drop-in library.
- Optional bounded pre-smoothing inspection completes the full right replay.
  Private `pen-right-smoothing-inspection-20261023.json` records the 967.5–967.8 s
  clock interval. Position differences are already visible before this smoothing
  stage, although stronger downstream smoothing in Android is not excluded.

Next physical input: labelled right-panel stationary/slow/fast strokes, away
from edges and with stable pen tilt, to separate time-dependent behavior from
edge calibration. Recorder probe only is permitted before the user says ready;
do not silently start a timed capture. Touch work remains queued after pen.

2026-10-23 labelled motion capture:

- User explicitly signalled ready before starting the 60-second right-panel
  stationary/slow/fast test. User subsequently clarified that the stationary
  hold was performed at the END, not the beginning. Do not label segments from
  the originally requested timing; infer motion intervals from recorded events.
- Private `duo2-stock-pen-motion-right-20261023-01.jsonl` in the roundtrip folder:
  10,874 HID reads, 23,922 events, SYN_DROPPED=0, normal duration footer.
  Device/host SHA256 matches:
  `a3ac82b50d62d92fb27fcc583a7bcbd159680944b9eca591906639a3f4d80696`.
  Root-created 0600 capture was retrieved through read-only `su -c cat`; ordinary
  adb pull was denied. Host copy is also private. No input was injected/grabbed.
- Reconstructed 6,980 present pen-slot samples. Contact begins in the 20–25 s
  interval; the 50–55 s interval has a narrow X/Y range consistent with the
  user's stationary hold. Keep that human description alongside measured data.
- Full selected-report replay succeeds: 10,730 reports / 15,022 processed windows,
  failure=null, end_of_capture. Private result `pen-motion-right-replay-20261023.json`.
  Comparison (`pen-motion-right-comparison-20261023.json`) has 3,108 mutually
  unique pressure/time anchors: dx -18..28 (median2), dy -47..31 (median3).
  The 50–55 s hold subset has 191 anchors, median dx15/dy12. These offsets remain
  unexplained; do not call this exact parity. Fast centre motion does not reproduce
  the earlier 944-unit Y discrepancy, weakening a general speed-filter explanation.

2026-10-23 inner-edge capture and missing model initialization:

- After explicit readiness, recorded 60 seconds on the right panel near the hinge.
  `duo2-stock-pen-inner-edge-right-20261023-01.jsonl`: 16,903 HID reads,
  35,382 events, SYN_DROPPED=0, normal duration footer; device/host SHA256
  `50281bffd2f4079cc5f227225aa9581a4cff5bdd52821f2e4d684c07db4f8922`.
  Stationary contact is visible around 10–20 s; subsequent motion is predominantly
  at X8850..9856. No phone settings or processing code changed.
- Initial replay: all 16,772 selected reports / 23,480 windows complete. Among
  4,684 pressure/time anchors, dx -32..162 (median42), dy -113..244 (median1).
- Scoped live algorithm-control reads match the INITIALIZED emulator: position
  IIR/offset overrides zero, jitter limit10, edge-model enable1, edge thresholds
  identical. Comparing to an uninitialized ELF would misleadingly show differences.
- Found a real harness omission: writing only ConfigurationDataBase's config
  pointer left its nested predictor registry empty. PenPosition receives the map
  at database+8 and tests it for available border models. Empty-map replay was
  not equivalent to the stock algorithm, despite successful completion.
- Original scoped initializer 0x367d90 builds AllProjectsInfos. Then constructor
  0x368048 builds the database and SetCurrentProjectConfig(3101) at 0x389adc
  selects Zeta and copies its predictor map. Calling the constructor WITHOUT
  the project initializer fails at 0x36825c; do not substitute zero project data.
  Selected registry has five categories with vendor counts 3,3,2,2,2; all 24
  function pointers resolve to original Zeta predictors. Regression test checks
  map structure, project/config selection and pointer symbols.
- Correct model initialization is now the replay/default init path. Explicit
  `--legacy-no-project-models` retains the old incomplete fixture for comparison.
  This is still not all ELF constructors or complete Android lifecycle. Model
  functions/data remain in the private stock oracle, NOT copied into open source.
- New path required a finite-input host atan2 hook; it is explicitly NOT bit-exact
  Bionic validation. First models run is a retained failure at missing atan2;
  successful inner-edge result is `pen-inner-edge-right-models-replay-20261023-v2.json`.
- Corrected inner-edge anchors: dx -5..51 (median0), dy -8..21 (median0).
  Original right capture: 3,715 anchors, dx -76..118, dy -58..137, medians0;
  1,145 exact X/Y. Original left: 696 anchors, 453 exact X/Y, medians0.
  Centre motion: 3,108 anchors, 3,021 exact X/Y, dx -13..3, dy -12..14.
  These are conservative SUBSET matches, not overall accuracy percentages.
  Historical coordinate discrepancies above largely reflect missing models,
  not evidence of defective Android filtering or a calibration correction.
- Existing mixed pen/eraser capture also completes: 16,937 selected reports /
  23,711 windows. `pen-mixed-models-replay-20261023.json` has 977 present eraser
  samples, matching reconstructed Android count977; count equality alone is not
  sequence parity. Comparison has 4,649 anchors, medians dx/dy0, ranges dx-17..46,
  dy-19..47. All 28 regression tests pass with corrected initialization default.
- Remaining physical coverage gap: mixed capture has BTN_TOOL_RUBBER activation
  but no BTN_STYLUS (331) side-button transitions. Next explicitly prompt for a
  pen side-button hover/press/release capture; do not infer button correctness
  from synthetic flag tests or confuse the eraser button code with BTN_STYLUS.

2026-10-23 side-button capture:

- Explicit user readiness preceded a 60-second hover/side-button/tap recording.
  User reported accidental touches afterward; this is not labelled pure hover.
  Private `duo2-stock-pen-side-button-20261023-01.jsonl` SHA256 matches device/host:
  `33cece747eba2cee81da897fc9f921080e5a5a6e9e3ad18cdc401d1c5c1e5a2f`.
  Normal duration footer: 3,947 HID reads, 630 evdev events, SYN_DROPPED=0.
- Delivered events contain 14 BTN_STYLUS(331) edges (seven press/release cycles),
  234 present pen samples, zero nonzero-pressure pen samples and no delivered
  finger-slot events. The reported accidental touches therefore cannot be
  treated as confirmed delivered touch or pen contact in this recording.
- Full selected replay completes 3,785 reports / 5,299 windows. Source button
  bit2 produces exactly the same 14 ordered transitions; HID-read versus evdev
  edge deltas range -0.378..-0.108 ms. This validates observed raw-to-button
  behavior for this capture, not whether all edges were physically intended.
- Requested sequence was five roughly two-second holds, but observed cycles
  are shorter and total seven. Ask the user about actual physical actions before
  classifying extra transitions as false clicks/bounce or missed instructions.
- Added button-edge comparison and synthetic coverage. Initial released state
  is explicit; zero observed edges cannot count as successful button validation.
  This capture has zero pressure anchors, so its coordinate comparison is
  intentionally empty. Do not infer absence of pen activity from that result.

Side-button repeat (`...side-button-20261023-02.jsonl`): the user clarified that
the earlier accidental contacts were pen-tip contacts, not necessarily finger
touches. After renewed readiness, repeated the requested hover-only sequence.
Device/host SHA256:
`a25f03eb44d0d2ef78d4bb6cb8bbf5e37b7c37c0c0f83f6385ae811df4700d56`.
Normal 60-second footer: 5,717 HID reads, 463 events, SYN_DROPPED=0. Delivered
pen samples175, nonzero-pressure samples0. First button press occurs at44.859 s;
two complete holds last2.853 s and5.375 s, followed by a third press at56.390 s
whose release is outside the recording. Do not count this as five completed
cycles or infer missing physical releases. No intervening button chatter appears
within those two recorded holds. Replay completes5,556 reports/7,778 windows.
Use a longer capture if complete five-cycle coverage is required; prompt first.

Side-button complete repeat (`...side-button-20261023-03.jsonl`): explicitly
prompted and recorded120 seconds after readiness. User confirmed done. Five
complete BTN_STYLUS holds/releases at7.372/12.041,14.113/18.977,
20.554/25.839,27.160/32.596,34.141/39.637 seconds. No extra button edges;
holds last about4.7–5.5 seconds, with zero delivered pen-pressure contacts.
12,132 HID reads,737 events, SYN_DROPPED=0, normal duration footer,275 present
pen samples. Device/host SHA256 matches:
`5f58edc7fa188bb3d5ecc139d6e7b896e1220c9ec450ab88269385cba61b076b`.
Full selected replay completes11,825 reports/16,555 windows, failure=null.
All10 button transitions match in order; replay-read/event timestamp differences
range -0.314..+0.100 ms. Private results:
`pen-side-button-long-models-{replay,comparison}-20261023.json`.
This validates sustained hover/button behavior for this recording and does not
reproduce button chatter. It does NOT prove absence of all false clicks, contact
behavior, tilt robustness, or complete callback/event parity. No repeat needed
for this specific five-hold coverage check.

### Offline independent alpha substitution (2026-10-23)

Continued pen reconstruction without changing the phone or requesting physical
input. The bounded adaptive position-IIR weight reference passes 6,000 synthetic
differential sequence steps against the original ARM64 stage. Added the missing
speed-history initializer; live read-only count/inverse-scale values agree with
the initialized oracle, but adding it leaves the original-right recorded frame
data unchanged. This is startup-fixture correctness, not a residual-coordinate fix.

Explicitly replaced only CalcAlpha with the independent implementation during
the original-right replay: 4,995 calls, 10,890 report entries, 15,246 processed
windows, normal completion. Every recorded frame entry equals the matching
stock-stage baseline. Other processing, including learned edge predictors,
remains vendor code inside the private offline oracle. Added a reusable verifier
that checks setup consistency and actual substitution, not just output equality.
No Linux driver/package changes or deployment occurred.

Confirmed the substitution on the controlled inner-edge capture too: 13,066
reference calls, 16,772 identical recorded entries, 23,480 completed windows.
Matching stock/reference runs both include speed-history initialization. All
37 automated tests pass. Next work remains the surrounding position-filter state
machine and IIR/Kalman processing, followed later by the touch library.

Continued offline through IIR, selector/blending, adaptive noise and a complete
four-state position Kalman reference. See `open-pen-touch-replacement.md` for
test scopes and tolerances. Combined `--reference-position-filter` replay matches
all recorded frame data in original-right (10,890 entries/15,246 windows) and
inner-edge (16,772 entries/23,480 windows). Private results use
`pen-{original-right,inner-edge-right}-reference-position-replay-20261023.json`.
The Kalman reference is numerically close, not internally bit-identical to Eigen;
these recordings nevertheless produce identical final intermediate reports.
All48 tests passed at this checkpoint. No phone changes or new physical captures.

Expanded substitution to offset correction, jitter restriction and angle
smoothing. Original-right, controlled-inner-edge and mixed pen/eraser captures
all retain exact recorded frame data versus matched stock baselines. This covers
44,599 recorded entries/62,437 processing windows across those three captures.
All54 tests pass. Independent Kalman internals remain tolerance-checked, with
exact observed integer reports after the surrounding flow; pressure remains
inlined stock in the combined replay. See the reference document for per-stage
counts, private artifact names and explicit exclusions.

Read-only ADB metadata probe confirms device0F01V80213900A still accessible with
root, D6 at hidraw0 and stock surface_touchscreen at event5. No raw input capture
was started. Next planned physical request is controlled pen handoffs between
panels, with readiness required before the recorder starts.

The original-left matched pair also passes:5,705 entries/7,987 windows,3,981
position/offset/jitter calls each and7,962 angle calls. Across all four recordings,
50,304 entries/70,424 windows retain exact recorded frame data under the combined
bounded substitution. Last action before requesting readiness: no recorder
running, no device settings changed, Android remains the active system.

### Controlled panel handoff capture (2026-10-23)

After explicit readiness, recorded120 seconds using the unchanged read-only
paired recorder. User confirmed done, and later confirmed **pen tip only, no
eraser use**. Private capture:
`duo2-stock-pen-panel-handoff-20261023-01.jsonl` under this roundtrip's artifact
directory. Device/host SHA256 agrees:
`e0ab11933762c49172d9f040d44254ca735e2d19e255f15fbffcfa116822a60e`.
Normal duration footer:16,569 HID reads,31,634 evdev events,SYN_DROPPED=0.
Raw HID overruns remain undetectable; do not call the capture lossless.

Android reconstruction has9,124 present pen/eraser samples,5,103 with nonzero
pressure. X ranges490..17015; contact activity alternates between both sides
of the global-X midpoint. This midpoint is an inferred panel label, not a
physical event annotation or an exact count of successful handoffs. No side-button
events. Stock and independent combined-postprocess replays both complete16,232
selected reports/22,724 processing windows. All recorded frame entries match
exactly; independent position calls10,077, IIR6,170, Kalman5,077, resets65,
offset/jitter10,077 each, angle20,154. Private results:
`pen-panel-handoff-{stock,reference-postprocess}-replay-20261023.json`.

Stock replay versus Android (subset diagnostic, not full event equivalence):
3,594 bidirectionally unique nonzero-pressure anchors,2,579 exact XY and3,115
within one unit on each axis. dx[-172,22],dy[-37,26], both median0. Results:
`pen-panel-handoff-stock-comparison-20261023.json`. Residuals and skipped report
families remain; passing substitution is not full Android parity.

Tip-only anomaly: Android emits10 tool15 (eraser) samples in two short hover
groups near50.977 and53.228 seconds, all pressure0, near the hinge. The stock
replay reproduces the ordered XY/pressure/tool tuples exactly (read/event timing
differences -1.129..-0.241 ms). No eraser contacts or clicks demonstrated.
User confirmation rules out deliberate eraser use in this recording, not all
possible causes of the transient classification.

Bounded stock replay inspection at capture seconds50..54 shows the same10 reports
already carrying internal tool_state3 at+0x94, contact_state0 at+0x98 and
track_state1 at+0xa8 BEFORE smoothing. Thus the new smoothing/filter code is not
the source. `GeneratePenReport` maps that combination to source flags0x09, then
the service reports eraser hover. Root cause earlier in classification/tracking/
interpolation is not established. Trace:
`pen-panel-handoff-tool-trace-replay-20261023.json`.

Reporting reconstruction also exposed a comparison-tool bug: eraser contact is
source bit4, not pen-tip contact bit1. Fixed `compare-pen-replay.py` and added
regression coverage. New independent flag/pressure mapping passes864 bounded
state/pressure combinations against stock GeneratePenReport. Corrected mixed
capture comparison now has4,771 unique anchors (previous4,649),2,183 exact XY
(previous2,061), with the same extrema dx[-17,46],dy[-19,47]. The122 newly counted
eraser-contact anchors are exact XY. Corrected result:
`pen-mixed-eraser-contact-corrected-comparison-20261023.json`.
Raw frame-equality results are unaffected. All57 tests pass. No deployment or
device settings changes. Need the user's observed handoff behavior (delays,
unwanted lines, visible eraser behavior) to finish this physical validation note.

User feedback: handoffs "felt fine." This completes the subjective check for
this capture; no user-visible handoff problem was reported. Keep the transient
tip-only eraser-hover classification as an unresolved observation, not a proven
visible defect or a reason to repeat this test immediately.

### 2026-10-23 — trace upstream of transient eraser-hover state

No new physical capture or device modification. Saved handoff replay was
instrumented at digital-processing entry/return and then at decoded-flag writes.
Both complete normally with exactly unchanged recorded frames relative to
`pen-panel-handoff-stock-replay-20261023.json`.

At capture seconds 50.955919408 and 53.208077949 the legacy digital result has
first flag set, second clear. `ProcessPenData` copies those flags at instructions
`0x681644/0x68164c`; mapping `[8,4]` then selects cached tool state 3, subsequently
propagated into the hover reports. Thus this is upstream of smoothing, and not
introduced by the independent filters. Why the decoder briefly chooses that
result near the hinge remains under investigation. The separate Hasta button
FSM/message handlers were not invoked in this four-second trace window.

Private traces: `pen-panel-handoff-digital-trace-replay-20261023.json` and
`pen-panel-handoff-digital-writes-replay-20261023.json`. The second records 526
writes, two nonzero. Watchpoints only cover sources after their first observed
digital-processing call in the requested interval.

Added bounded independent decoded mappings, button FSM and legacy button
decision/port-combination/hysteresis references with stock differential tests.
See `docs/open-pen-touch-replacement.md` for counts and scope. These are not yet
a complete raw decoder, a deployed fix, or a vendor-library replacement.

Further legacy trace (`pen-panel-handoff-legacy-decode-replay-20261023.json`)
matches stock frames exactly. Both anomalous legacy decisions use mode 2, with
positive shifted signal dot products (24,27) and pulse/port enums 1/1. Mode 2
bypasses the mode-3 three-sample hysteresis. Earlier signal classification remains
outside the independent implementation; do not call this the root hardware cause.
Added independent pulse selection with 8,000 stock state/boundary comparisons.

ADB and root recorder probe succeed; Android serial `0F01V80213900A` still has
the D6 hidraw0 source and event5 `surface_touchscreen`. No capture is running.
Next requested physical validation is eraser-only: 120 seconds, rear eraser only,
alternating hover and short contacts on left/right with a lift over the hinge.
Avoid palm, tip and side-button use. Prompt and wait for readiness before starting.
Use a fresh filename, e.g. `duo2-stock-pen-eraser-handoff-20261023-01.jsonl`,
after checking it does not already exist. This is labelled classification and
handoff coverage, not precision calibration or a new Linux deployment.

Final verification for this checkpoint: all 74 tests pass with private stock
library/libm fixtures; new modules pass Ruff F checks. Android is awake with
OneNote focused, stay-awake setting 7, and the proposed capture filename is
absent on both host and device. Await user readiness; do not start autonomously.

### 2026-10-23 — explicitly requested eraser-only handoff capture

After user readiness, recorded 120 seconds with instructions to use the rear
eraser only, alternating hover and short contacts across both panels, lifting
across the hinge and avoiding palm/side-button/tip use. Capture completed by
duration; 19,722 HID reads, 33,141 evdev events, SYN_DROPPED 0. Raw hidraw
overruns are not detectable by this recorder. Host/device SHA256 agree:
`b275112b4e1b58a8c05174b49857d1388cba63842e12affcaa7606a694ba4fe6`.
Private file:
`artifacts/input-android-roundtrip-20261018/duo2-stock-pen-eraser-handoff-20261023-01.jsonl`.
Capture start monotonic 30805997169653 ns, end 30926018509555 ns.

Reconstructed Android samples: 10,649 total, 10,633 eraser and 16 tip; all 6,895
nonzero-pressure samples are eraser. Contact samples span both global-X halves
(2,825 left / 4,070 right using midpoint 8,728, not an exact panel-handoff count).
XY range x[688,17396], y[1061,11291]. One BTN_STYLUS press/release pair occurs at
41.981/41.997 s, near two tip-hover samples; all 16 tip samples have zero pressure.
Do not label these as accidental user input or decoder artifacts without user
confirmation and replay comparison. There was no requested side-button use.

Stock and independent-postprocess replays are running against this held-out
capture. No device library/settings/firmware changes, and no capture remains
running. User's subjective eraser behavior and any accidental contact/button use
are still to be confirmed.

Both replays completed normally: 19,380 parsed entries, 27,132 processing
windows. `verify_alpha_replay.py --stage postprocess` passes exact equality for
all recorded frames. Replacement calls: position 14,065 (IIR 7,229, Kalman
7,223, Kalman resets 20), offset 14,065, jitter 14,065, angle 28,130.
Artifacts: `pen-eraser-handoff-{stock,reference-postprocess}-replay-20261023.json`.

Important unresolved difference: stock replay versus actual Android is NOT an
exact match. `pen-eraser-handoff-stock-comparison-20261023.json` has 728 unique
nonzero-pressure anchors, zero exact XY, one within one unit; dx[-122,70],
median -7, dy[-73,70], median 2. Replay has 14,055 samples versus Android 10,649;
tip-hover counts are 15 versus 16. Repeated eraser pressures limit unique-anchor
coverage, and equal pressure is not proof of identical underlying samples.
Do not equate the successful stage substitution with full Android parity.
The button edge values match in order (one press/release); replay minus Android
timing is +3.831793 ms at press and -0.653207 ms at release. Root cause of the
coordinate/sample differences is unestablished; no correction deployed.

Await user feedback: did the eraser behave normally, and was there any accidental
tip/side-button use? No repeat capture has been requested or started.

User feedback: eraser behaved normally; no recollection of pressing buttons.
User notes the Slim Pen has a mechanical button in its eraser end, understood
to provide Bluetooth shortcuts. Do not relabel this as a confirmed accidental
side-button press. Microsoft distinguishes the side right-click/select button
from the eraser/top button and describes Bluetooth pairing for top-button
shortcuts: https://support.microsoft.com/en-us/surface/accessories/pen/use-surface-slim-pen
The observed BTN_STYLUS event belongs to the surface_touchscreen input stream
and is also reproduced by offline digitizer replay without a Bluetooth input
stream. Thus it is not evidence of a separately delivered Bluetooth shortcut.
Whether an actual mechanical action affected the digitizer signal remains
unproven. Retain as an unexplained transient, with normal subjective behavior.

### 2026-10-23 — eraser replay initialization mismatch isolated

Read-only snapshots `pen-config-after-eraser-20261023.json` and
`pen-config-history-after-eraser-20261023.json` confirm the Zeta configuration
hash, zero alignment and existing algorithm overrides are unchanged. The new
snapshot optionally includes the narrowly scoped RecentPensDb state; it remains
private (contains pen identification/history). Repeated reads agree, but this
is neither atomic nor capture-time state.

Two separately labelled offline experiments:

1. Restore the host loop's `UpdatePenTrackingDataStruct` call after each reporting
   window (`--tracking-feedback`). Decompiled Core loop at 0x335608 calls this
   at the last report after PenProcessingFlow. It produces exactly unchanged
   frames on the eraser capture, so it does NOT explain this discrepancy.
   Artifact: `pen-eraser-handoff-tracking-feedback-replay-20261023.json`.
2. Seed storage key 1 from the private 241-byte recent-pen snapshot using
   `--recent-pens-snapshot`. The stock initialization path then selects cached
   vendor enum 16 instead of fresh/default enum 62; no algorithm/model patches
   or coordinate fitting. Seed SHA256:
   `215e59a296f5d0d313b7c324c9c0c873bbbacf515098a6bd962981b096937441`.
   Key/header/hash validation is in `pen_history_fixture.py`.

History-seeded eraser replay: same 19,380 entries / 27,132 windows; now 726/728
unique-pressure anchors are exact XY (previously zero); remaining anchor errors
are (-1,-4) and (-3,0). This establishes that initial pen history explains almost
all of the measured mismatch, not that the entire snapshot is capture-time truth
or that vendor selection alone is the sole contributing field.

Removing consecutive identical replay XY/pressure/tool tuples gives 10,649
changes, matching Android's 10,649 samples. Ordered comparison gives 10,573
exact tuples; every pressure matches, 10,648 tool values match. All-sample dx
[-6,17], dy[-21,8], both median zero. This diagnostic ignores lift IDs/tilt and
does not prove event identity or full evdev semantics. Retain raw counts too.
Artifact: `pen-eraser-handoff-history-sequence-comparison-20261023.json`.

The independently reconstructed postprocess stages also match every recorded
frame with this seed (`pen-eraser-handoff-history-reference-replay-20261023.json`
versus `pen-eraser-handoff-history-seed-replay-20261023.json`, 56,260 replacement
calls). Replay verifier rejects different seed hashes or tracking-feedback modes.
No library, setting, firmware or input service was modified on the phone.

Next validation should use a fresh, explicitly PRE-capture history snapshot,
then a labelled tip → eraser → tip sequence. This avoids relying on post-capture
state and exercises recognition on switching back. Wait for user readiness;
do not start a physical recording without a prompt.

Cross-check on saved tip-only handoff: the same history seed improves exact
anchors from 2,579 to 2,663 of 3,594, and within-one-unit from 3,115 to 3,188.
Raw replay count remains 10,096; projected changes 9,130 versus Android 9,124,
so the new ordered-projection comparison correctly refuses to pair by index.
Extrema remain dx[-172,22], dy[-37,18]; no claim of complete tip replay parity.
Artifact: `pen-panel-handoff-history-seed-comparison-20261023.json`.

All 78 tests pass with private stock fixtures; modified research modules pass
Ruff F checks. Next proposed recording: 90 seconds, first 30 seconds tip, next
30 rear eraser, last 30 tip, alternating panels with lifts. Announce transitions
during recording. Save a fresh history snapshot before starting, using a new
filename, and do not turn the post-capture history into the claimed initial state.
No capture or build job remains running at this checkpoint.

### 2026-10-23 — prospective tip → eraser → tip validation

After readiness, saved `pen-config-before-tip-eraser-tip-20261023-01.json` with
read-only pen history BEFORE starting the new capture. History SHA256 is still
`215e59a296f5d0d313b7c324c9c0c873bbbacf515098a6bd962981b096937441`;
main Zeta and zero alignment unchanged. Recorded 90 seconds and announced tip,
eraser, then tip phases during recording. Human response to announcements is
not an exact timestamp label; use the observed stream to locate transitions.

Private capture:
`artifacts/input-android-roundtrip-20261018/duo2-stock-pen-tip-eraser-tip-20261023-01.jsonl`.
Host/device SHA256 match:
`3baba9861467c4afb27c742e77feaaa61019217597ad28434a62798027dfafa7`.
Start monotonic 35099027059421 ns, end 35189031015168 ns. Counts: 27,649 HID
reads, 66,341 evdev events, SYN_DROPPED 0 (hidraw overruns remain undetectable).
Android reconstructed samples: 19,480 total; 12,918 tip, 6,562 eraser; contacts
8,944 tip and 2,184 eraser. Both stock and reference-postprocess replays use the
pre-capture snapshot, with no calibration fitted to this capture.

Raised the replay's explicit maximum report limit from 20,000 to 40,000 to cover
this higher-rate capture without truncating it. Default limit remains 100;
completion checks still reject limit-terminated comparisons. No device settings
or libraries changed. Recording is complete; offline comparisons are running.

Both runs completed normally: 27,442 parsed entries / 38,418 processing windows.
Exact stock/reference comparison passes for every recorded frame, with 79,828
replacement calls: position/offset/jitter 19,957 each, angle 39,914; position
includes 10,841 IIR calls, 13,039 Kalman calls and 200 resets.
Artifacts: `pen-tip-eraser-tip-preseed-{stock,reference}-replay-20261023.json`.

Android comparison: 6,629 unique-pressure anchors; 6,108 exact XY and 6,195
within one unit; dx[-32,14], dy[-16,13], median zero for both. Replay 20,075
samples, Android 19,480; projected replay changes 19,481, so ordered projection
correctly refuses index pairing. Comparison artifact:
`pen-tip-eraser-tip-preseed-comparison-20261023.json`.
Four button edges (two press/release pairs) match in order, timing differences
[-0.514293,0.092411] ms. Actual Android eraser interval is approximately
43.158..72.946 s; do not label phases solely from nominal announcement times.
Contact coverage: tip 4,766 left / 4,178 right; eraser 1,380 left / 804 right
(global-X midpoint partition, not exact transition counts).

The pre-capture seed validation succeeds for the independent bounded stages,
but full Android equivalence still has residual coordinate and sample-count
differences. The user subsequently confirmed that switching felt normal. This
is subjective validation, not proof of complete sample equivalence.

Per-tool anchor split: all 299 eraser anchors match exactly. Tip anchors are
5,809/6,330 exact and 5,896/6,330 within one unit. Thus the earlier large eraser
coordinate discrepancy does not recur in this prospective sample; remaining
anchor differences are tip samples. This does not establish all hover or
non-uniquely matched eraser events as identical.

### 2026-10-23 — independent counter-based position interpolation

Localized the prospective capture's 521 non-exact contact anchors: 104 in
approximately 16.847..18.066 seconds, and 417 in approximately 75.055..80.012
seconds. These are residuals between stock offline replay and Android, not
errors introduced by the independent stage implementations. Other HID report
families occur around these intervals and are skipped by the pen-only replay;
their causal relevance remains unproven. Do not infer packet loss from gaps
between pen activity or treat the envelope field at offset 1 as an established
monotonically increasing sequence counter.

Reconstructed `InterpolatePosition` (ELF 0x5ec75c) as the bounded independent
`tools/touch-re/pen_interpolation.py`. Assembly confirms wrapping byte counters,
binary32 cubic interpolation, signed integer XY conversion with saturation,
and normalized floating-point pressure clipped to [0,1]. The decompiler's
integer interpretation of pressure was incorrect. The reference rejects
degenerate histories; it does not implement the caller's history lifecycle,
triangle logic, missing-report detection or scheduling.

Six thousand synthetic stock/reference differential cases pass, including
counter wrap, broad counter spacing and integer conversion saturation. Full
suite: 81 tests pass. Extended the opt-in combined postprocess substitution to
include this leaf, preserving report metadata. Complete prospective capture
replay remains identical to stock for all 27,442 frames / 38,418 windows:
90,622 substituted calls, of which 10,794 are position interpolation. Private
artifact: `pen-tip-eraser-tip-interpolation-reference-20261023.json`.

No phone settings or binaries changed. Next discriminating physical test:
repeat tip/eraser/tip with the phone supported on a surface and no finger/palm
contact, to obtain a cleaner baseline for the remaining stock-replay residuals.
Prompt for readiness before capture; no recording is currently running.

### 2026-10-24 — no-palm capture restarted

Run `duo2-stock-pen-no-palm-20261024-01.jsonl` was interrupted and explicitly
excluded from validation: the user accidentally began with the eraser. Stopped
that recorder before starting a fresh run; the first device file was retained,
not overwritten or deleted.

Saved fresh read-only state `pen-config-before-no-palm-20261024-02.json`, then
recorded `duo2-stock-pen-no-palm-20261024-02.jsonl` for 90 seconds with tip,
eraser, tip prompts and instructions to avoid palm/finger contact. Counts:
25,955 HID reads, 54,478 evdev events, SYN_DROPPED 0. Human phase changes are
not precisely timestamped; use stream transitions rather than nominal prompt
times. Recording has ended. Capture is saved privately under
`artifacts/input-android-roundtrip-20261018/`; replay validation is pending.

User confirmed all phases behaved normally, with no accidental finger/palm
contact. Host/device capture SHA256 matches:
`172cac26a7f427afb756f84beb72e309480af37432a73ba235fdb6ac30740143`.

Offline validation completed: 25,727 parsed frames / 36,017 processing windows,
with exact stock/reference equality across all frames. Combined independent
substitutions executed 73,591 calls, including 8,451 interpolation calls;
position filtering ran 16,285 times. Private artifacts:
`pen-no-palm-{stock,reference}-replay-20261024.json`,
`pen-no-palm-comparison-20261024.json`, `pen-no-palm-framing-20261024.json`.
Framing errors 0. Android has 15,812 pen samples (10,605 tip / 5,207 eraser),
with 6,622 tip and 3,736 eraser contact samples; no side-button edges.
Observed eraser interval is 40.081..70.063 seconds after capture start.

Unique pressure anchors: 4,465/4,883 exact XY, 4,707 within one unit;
dx[-12,18], dy[-17,14]. All 398 eraser anchors are exact; tip is 4,067/4,485.
Thus no-palm input does not eliminate the stock-replay residuals. The skipped
report families also remain present, so their mere presence must not be
interpreted as palm activity.

Consecutive-equal XY/pressure/tool projection now has exactly 15,812 replay
changes, matching Android's sample count. Ordered diagnostic comparison gives
15,038 exact tuples, with ALL pressure and tool values equal in order. XY still
differs (dx[-12,165], dy[-17,34], including hover), so this is not full parity.
Projection ignores lift/tracking IDs/tilt and equal counts alone do not prove
sample identity. Next offline focus: tip-specific position estimation/state,
including edge behavior, rather than assuming pressure/tool ordering is broken.

User clarified that OneNote has an approximately 2 cm non-drawing area at the
top. This limits visible ink validation and may bias where strokes were made;
it is not a reason to discard raw HID/evdev comparisons. The recorder captures
system events independently of OneNote's canvas. No claim of top-edge physical
accuracy follows from these freehand tests. In this capture, tip contact spans
reported X209..17205 / Y626..10633 (full advertised range X0..17455 / Y0..12019),
while eraser contact spans X935..15912 / Y2903..9879. Ranges do not establish
uniform spatial coverage or the physical position of the app's toolbar.

Coarse tip-anchor spatial diagnostics also weaken an edge-only explanation:
using five equal Y bands, the top band has 178 anchors and zero discrepancies;
the middle band has 2,133 anchors and 257 discrepancies (maximum 16 units).
The second/fourth/bottom bands have 67/84/10 discrepancies respectively.
These are replay-coordinate differences, not measured physical targeting error.

Reconstructed the interpolation mode state machine (ELF 0x5eba8c) independently
in `pen_interpolation_state.py`. Unlike the interpolation math leaf, this stage
uses a monotonic clock: one branch times out strictly AFTER two seconds. It
also has a path with two clock reads and resets two three-element history
tuples on entering mode 1. Numeric state/category labels remain unresolved;
the implementation does not invent semantic names for them.

12,000 stock differential cases pass, including UINT32_MAX sentinel categories,
the strict two-second boundary, history bytes and clock-call order. The first
full replay attempt rejected a sentinel under an overly narrow category guard;
it is retained as a failed artifact, not validation evidence. After extending
the guard to uint32 and testing sentinels, complete replay v2 matches all
25,727 stock frames exactly. Combined independent calls: 82,168, including
8,577 mode transitions and 8,451 interpolation calls. Artifact:
`pen-no-palm-interpolation-state-reference-20261024-v2.json`.
Full suite: 83 tests pass. This establishes stage substitution equivalence;
it does not establish actual Android scheduling equivalence or solve the
remaining coordinate residuals. No phone settings or libraries changed.

Additional diagnostic limitation: ordered tuple projection has 36 non-exact
eraser HOVER samples, despite all eraser contact samples matching in that
projection. The largest projected discrepancy (165 X / 29 Y units) is hover.
Do not generalize exact contact anchors to all eraser behavior.

Repeated the explicit stock host-loop tracking-feedback experiment on this
tip-heavy no-palm capture, rather than extrapolating from the earlier eraser
test. `pen-no-palm-tracking-feedback-replay-20261024.json` completed normally;
all 25,727 frame records and processing counts are unchanged from baseline.
That omitted update alone therefore does not explain these residuals. Next
offline target is earlier tip-position estimation and its initialized state;
no further physical capture is required yet.

### 2026-10-24 — earlier position-estimator investigation

Added independent `pen_centroid.py` for the five-sample tail-centroid leaf
(ELF 0x674c88). It takes square roots of uint32 magnitudes at stock indices
2..6, subtracts the minimum, then computes a weighted coordinate around a
signed-byte centre. Null input returns -1; constant signals produce NaN rather
than a fabricated coordinate. Six thousand synthetic stock comparisons pass
bit-for-bit for finite outputs, with explicit NaN/null checks. This leaf is
not yet substituted in capture replay and is not the complete signal estimator.
Full suite: 86 tests pass; modified modules pass Ruff F checks.

Assembly confirms `FirstFrameInTipLogic` clears bytes at +0x938/+0x939 and
sets +0x93c to 50. The larger `FindPosition` also resets/modifies these fields;
do not interpret 50 as a timeout or a fixed delay. Its decompilation timed out;
using assembly plus a new read-only bounded `--inspect-position-ns` trace of
entry/return state and output instead. No live device instrumentation or changes.

Corrected snapshot metadata wording: new snapshots say state at snapshot time,
not unconditionally "post-capture". Existing private snapshot files remain
untouched; chronology and recorded timestamps establish pre/post relationships.

Full read-only position trace completed:
`pen-no-palm-position-trace-20261024.json`. All 25,727 frame records and counts
remain identical to baseline; all 12,305 traced calls have both entry and return
snapshots. Observed +0x938..+0x93c return bytes are only (0,0,0,6,0) or
(0,0,0,6,50), and +0xb71 is zero throughout. This does not support interpreting
the initial 50 as a continuously running countdown in this capture.

Further assembly/decompilation identifies a stateful polynomial tip-offset
correction at ELF 0x66b8f0. It uses displacement plus smoothed tilt/azimuth,
resets history on report-counter gaps, has angle-wrap handling and rejects
correction components above 0.5 before scaling to output units. Trace shows
5,223 calls with nonzero output offset words (+0x64/+0x68). This earlier
correction is distinct from the already reconstructed postprocessing offset
stage. It is a candidate for further reconstruction/state auditing, not a
demonstrated cause of the Android-vs-replay differences. Private export:
`pen-tip-offset-20261024/0066b8f0.c` (verify arithmetic against assembly).

### 2026-10-24 — independent polynomial tip-offset stage

Added `pen_trig.py` with bounded binary32 cosine/bearing approximations and
`pen_tip_offset.py` with explicit polynomial coefficients and state history.
No device-specific coefficients are embedded or fitted. Verified arithmetic
against assembly: float-rounded displacement, double polynomial evaluation,
report-counter gap reset, tilt/azimuth smoothing, angle wrap, rejection above
0.5 per component and the original +0.5/truncate output conversion. The bearing
helper returns 135 degrees for (0,0); replacing it with standard atan2 would
silently change this edge case.

Both angle helpers pass 12,000 synthetic differential cases each; tip offset
passes 6,000 stateful cases with exact output AND history comparison. Added
explicit mutually exclusive `--reference-tip-offset` replay substitution and
verifier support; the rest of the pipeline remains stock for this experiment.
Full no-palm replay matches all 25,727 frames exactly with 5,226 replacements.
Artifact: `pen-no-palm-tip-offset-reference-20261024.json`. Full suite is now
91 passing tests, and modified modules pass Ruff F checks. This advances the
independent implementation; it does not solve the Android-vs-replay residuals.

Expanded read-only live configuration audit: all 17 scalar/array controls
checked match the initialized replay (including near-edge enable and speed
thresholds); the three speed-history weights also match byte-for-byte. Snapshot
helper handles top-byte-tagged heap pointers only after checking readable
mapping bounds. Initial tagged-pointer read failed without producing a snapshot;
the corrected retry succeeded. Private snapshots:
`pen-config-expanded-controls-20261024-{01,02}.json`.
These are current-state checks, not proof of historical capture-time values.

Prepared `--include-tip-offset-state` for a prospective experiment: reads only
verified embedded position-object fields (history, two coordinate pairs, entry
field, vendor index and coefficient selection), with repeated stability checks.
Layout probe `pen-config-tip-history-probe-20261024-01.json` succeeded: the five
history values were reset sentinels, entry field 50, selected vendor index 2.
Do NOT seed old captures from this post-capture snapshot. It is a partial state
snapshot, not a complete processing checkpoint. No device settings or binaries
were changed, and no new physical recording is running.

Next prospective validation: pen away before snapshot, then tip-only drawing
on both panels with a labelled upright phase followed by a tilted phase, no
palm/finger contact. Keep strokes within the OneNote canvas (do not use the top
non-drawing strip as visual evidence). Capture fresh expanded configuration and
tip history BEFORE recording; prompt for readiness and announce phase changes.

### 2026-10-25 — prospective upright/tilted tip capture

After user readiness, saved `pen-config-before-tilt-20261025-01.json` with
recent-pen history and the newly audited partial tip-offset state, before
starting the 60-second capture. Prompted upright drawing first, then roughly
45-degree tilt, both panels, tip only, palm off glass, within OneNote's canvas.
Prompts are approximate phase boundaries, not exact per-sample tilt labels;
User reports that drawing felt normal, with one brief finger contact during
the upright phase. Exact timing and panel are unknown. Retain the recording, but do not
classify it as strictly pen-only or attribute residuals to tilt without checking
for contact-related effects. The exact stage-substitution comparison remains
valid for these recorded inputs.

Capture: `duo2-stock-pen-upright-tilted-20261025-01.jsonl`, SHA-256
`a437264795dc7021165b90d3b394f36ef84441ba77c18141f453cf747e2de9d7`.
Host and phone hashes match. Recorded 14,542 HID reads and 36,956 evdev events,
zero SYN_DROPPED and zero framing errors. This does not prove lossless hidraw.
Private framing report: `pen-upright-tilted-framing-20261025.json`.
Stock and independent tip-offset replays use the pre-capture recent-pen history;
the additional tip-offset snapshot is NOT automatically restored by replay.
No device settings or processing binaries were changed.

Both prospective replays completed: 14,345 recorded frames / 20,083 processing
windows. Independent tip-offset substitution made 5,427 calls and preserved
every recorded frame exactly. Artifacts:
`pen-upright-tilted-stock-replay-20261025.json` and
`pen-upright-tilted-tip-offset-reference-20261025.json`.
Android comparison (`pen-upright-tilted-comparison-20261025.json`) finds
4,245/4,372 unique-pressure anchors exactly equal in XY, 4,303 within one unit;
dx -9..13, dy -13..13, both median zero. These subset diagnostics are not a
physical accuracy score or full middleware equivalence. Residual differences
between stock replay and Android remain; they are not introduced by replacing
this tip-offset stage. Do not attribute them to tilt without phase validation.

Follow-up analysis: the two early nonexact anchors occur at 28.222 s; the other
125 occur at 55.983..57.402 s (relative to capture metadata). Thus the late
cluster is outside the reported upright-phase finger contact. Reconstructing
all evdev slots finds no active tool-0 finger interval on the captured input
device; this does not disprove physical contact or upstream palm suppression.
Projected replay changes number 10,602 versus 10,605 Android samples, so an
ordered whole-sequence pairing is not justified.

Read-only `pen-upright-tilted-position-trace-20261025.json` records 9,934
FindPosition calls, all returned, with every recorded frame unchanged from
baseline. During the late error cluster the traced entry fields remain
(0,0,0,6,0); valid tilt words range 3227..4087. Nearby matching intervals also
contain substantial tilt, so neither a general tilt failure nor entry-field
countdown is established. The pre-capture tip history contains five reset
sentinels, but a nonzero previous counter and previous coordinates; it remains
a partial snapshot and was not seeded into this replay.

Added explicit `--reference-centroid` replay substitution, mutually exclusive
with other replacements, plus bridge tests and verifier coverage. Private run
`pen-upright-tilted-centroid-reference-20261025.json` completes but calls this
leaf ZERO times: the verifier correctly rejects it as validation evidence.
Do not count this as real-capture centroid parity. Synthetic leaf coverage
remains 6,000 cases; the new bridge checks signed centres, null/NaN handling and
upper-vector-lane clearing. Full suite: 92 tests pass; modified files pass
Ruff F checks. No phone binaries/settings changed. Remaining work is to trace
the active earlier estimator/model path and its state, not fit corrections to
these freehand coordinates or blame the reported finger contact.

### 2026-10-25 — active position-path tracing

Extended the bounded, read-only FindPosition trace with per-call child-entry
counts, matched to the active position object. Predicate entry counts do NOT
mean the predicate returned true. Exact mangled method-prefix matching rejects
ambiguous symbols (an initial substring match caught an overload and aborted
before replay; corrected without producing an artifact). Added synthetic
call-flow coverage: counts attach only within the parent call, respect the time
range, and do not mutate state. Full suite now 93 passing tests; Ruff F clean.

Private artifacts `pen-upright-tilted-position-paths-20261025.json` and
`pen-upright-tilted-position-paths-deep-20261025.json` both preserve all 14,345
baseline frames. Deep trace observes 9,934 FindPosition calls:

- CalculateCentroids: 9,934; standalone CalculateCentroidTail: zero.
- CalculateRingCentroids: 11,030.
- RunPreLsHeuristics / RunXgBoostLogic: 5,608 each.
- RunPreLsSignalTrend: 11,216.
- CombineCoarseAndFinePosition: 5,942.
- Polynomial tip offset: 5,427.

The late mismatch interval 55.98..57.41 s contains 382 position calls, 382
CalculateCentroids calls, 382 ring-centroid calls, and 191 calls each to
RunXgBoostLogic, CombineCoarseAndFinePosition and tip offset. Nearby matching
intervals also execute these methods. No distinct top-level path switch
explains the residuals; internal model choices/state still need inspection.

Private decompilation exports: `pen-active-estimator-20261025/` and
`pen-active-model-20261025/`. CalculateCentroids (ELF 0x66ccd4) contains the
normal three-sample power-weighted centroid and an inline five-sample branch;
therefore zero standalone tail-leaf calls do not prove the five-sample math is
unused. RunXgBoostLogic (0x66f72c) includes ring-history handling, feature
construction and model routing; CombineCoarseAndFinePosition (0x66fa8c) applies
axis/border-dependent combination. These are decompiler leads, not yet verified
independent implementations; check assembly before reproducing arithmetic or
argument layouts. Next reconstruct/test CalculateCentroids and trace model
selection before attempting the larger learned estimator. No phone changes,
new physical captures, public binary exports or fitted calibration performed.

### 2026-10-25 — active centroid replacement and Android pow audit

Implemented `pen_active_centroid.py` and explicit mutually exclusive
`--reference-active-centroids` replay substitution. Assembly at 0x66ccd4
confirms binary32 exponent halving, signed-byte centres, valid peaks 1..7,
normal left+middle-then-right summation and inline five-sample mode. No model
coefficients copied or fitted. 6,000 synthetic differential cases pass;
finite outputs exact, NaNs compared by class. Stock and reference use shared
host pow for these stage tests; this limitation is explicit.

Private replay artifacts and verified full-frame equality:
- `pen-upright-tilted-active-centroids-reference-20261025.json`: 14,345 frames,
  9,934 three-sample replacements, no five-sample calls.
- `pen-no-palm-active-centroids-reference-20261025.json`: 25,727 frames,
  12,298 replacements (9,953 three-sample, 2,345 five-sample).

Added optional `--stock-pow`, requiring the hash-pinned Android libm, bounded
inputs/execution and explicit setup matching in the replay verifier. It is
currently incompatible with the reference active-centroid substitution, which
uses host pow internally. Oracle uses exact Android machine code privately,
not a redistributable implementation. `pen-upright-tilted-android-pow-20261025.json`
completes 151,982 pow calls, all bit-identical to host pow; every recorded frame
is unchanged. Comparison artifact with suffix `-comparison` retains the same
4,245/4,372 exact pressure anchors. Pow does not explain this capture's residuals.
Full test suite: 96 pass; affected Python files pass Ruff F checks.

Model-argument trace `pen-upright-tilted-model-selection-20261025.json` preserves
every baseline frame. Total (model,method,history-flag) entry tuples:
(0,3,0): 5,454; (4,7,0): 244; (2,6,0): 183; (0,3,1): 61.
The 55.98..57.41 s mismatch cluster contains only (0,3,0), 191 calls.
The preceding 53..55.98 s interval includes 39 history-flagged calls; this is
a lead for transition/state investigation, not proof of cause or model error.
Model entry does not itself prove each prediction was accepted downstream.
Argument tracing has synthetic call-flow coverage; an initial synthetic test
needed Unicorn translated-block invalidation after changing its stub, then
passed. Production replay never modifies the stock code for tracing.

Next requested physical test (NOT yet started): one panel, stationary tip on
the drawable canvas; separate upright hold, slow tilt without intentional tip
travel, lift, and re-entry phases. Keep fingers/palm off glass. Fresh pre-capture
state snapshot and explicit readiness required. Purpose: distinguish movement
from tilt/history transitions; not a physical accuracy or calibration test.

### 2026-10-25 — stationary-tip capture, phase confirmation pending

After readiness and an inactive-slot probe, saved
`pen-config-before-stationary-20261025-01.json` with recent-pen history and
partial tip-offset state. Captured 60 seconds while prompting upright stationary
contact, slow tilt, lift >=10 cm, then upright return on the left panel.
Tool/model/prompt latency shortened the final return window; do not treat these
prompts as guaranteed phase timing or successful protocol execution.

Private capture `duo2-stock-pen-stationary-20261025-01.jsonl`, SHA-256
`71de2fc82cc360e32004bbf68fd197ab9d2e1f80c783a27ea1222fbb1dd4ed1c`;
host and phone hashes match. 12,611 HID reads, 21,354 evdev events, zero
SYN_DROPPED, zero framing errors. Framing artifact:
`pen-stationary-framing-20261025.json`.

Metadata monotonic start: 196865295674015 ns. Preliminary evdev reconstruction
finds contact samples from the 15-second bin through the 55-second bin, ending
with hover samples at 56.027 s; no later pen samples were observed. Thus final
re-entry was NOT established by the recording. Ask whether the user completed
the lift/return and whether any accidental contacts occurred before interpreting
phase comparisons or repeating only the missing part. No device changes.

User confirms one accidental finger contact, and believes the pen returned in
time but is unsure of timing. Full evdev slot reconstruction finds one tool-1
pen interval: hover 19.587..19.588 s, contact 19.588..55.930 s, hover
55.930..56.125 s, then inactive through the recording end. No tool-0 finger
interval is exposed. This does not contradict physical finger contact (it may
have been suppressed), and does not establish whether a physical re-entry
occurred but was unreported or happened after capture. Do not label a successful
return phase. Retain the data; repeat only the lift/re-entry check with a longer
window and explicit user confirmation, rather than discarding this recording.

### 2026-10-25 — extended lift/re-entry capture

User ready; saved `pen-config-before-reentry-20261025-01.json` before a
120-second recording. Prompts: upright contact on left canvas, lift >=10 cm,
return to same spot, then short slow line and lift. No device settings changed.
Private capture `duo2-stock-pen-reentry-20261025-01.jsonl`, SHA-256
`345139af66e77a7fc31989ce17a0b87cabfd197256cc2658165868cbe50c0678`;
host/device hashes agree. 23,668 HID reads, 13,472 evdev events, zero
SYN_DROPPED and zero framing errors (`pen-reentry-framing-20261025.json`).

Metadata monotonic start 197101123707779 ns. Slot reconstruction now confirms
two tool-1 contacts: 11.471..32.534 s and 61.831..108.947 s. Hover ends at
32.586 and 109.029 s respectively; all slots inactive at the end. No finger
interval exposed. This successfully captures a reported lift and re-entry,
unlike the previous short final phase. User confirms normal perceived behavior
after returning. Accidental-contact status was not separately specified.
Replay/comparison pending.

Replay completed: `pen-reentry-stock-replay-20261025.json` and
`pen-reentry-active-centroids-reference-20261025.json`, 23,365 recorded frames,
32,711 processing windows. Active-centroid replacement executes 18,197 times
with exact equality of all recorded frames. Full suite remains 96 passing.

Android comparison `pen-reentry-comparison-20261025.json` yields 1,086 unique
pressure anchors: 1,031 exact XY, 1,059 within one unit. First contact: 447
anchors, 55 nonexact, all at 11.471..11.860 seconds (first ~0.4 s of contact).
Second contact after the long lift: 639 anchors, ALL exact. dx -16..1,
dy -15..1 overall, medians zero. This suggests initialization/history mismatch
deserves priority over a general re-entry defect, but is not causal proof.
Projected changes 4,989 vs 5,640 Android samples differ, so do not perform
whole-sequence ordered pairing or claim complete lifecycle parity. Stationary
pressure repetition leaves many samples outside the unique-anchor comparison.
No further physical capture needed yet; next audit pre-capture vs initialized
replay state and the first-contact transient, preserving the exact post-lift
subset as a check against regressions.

### 2026-10-25 — partial position initialization audit

Compared pre-re-entry snapshot with initialized replay. Position object has
live vendor selector 2 versus replay 0; running the original InitPenParams
method with selector 2 resolves coefficient offset 9948 within the main config,
matching the snapshot. Live previous counter 6383 versus replay 0; five history
values are reset sentinels in both. Live coordinates are approximately
(14.9037,9.66555,14.5714,10.0806), replay all zero; live entry field 50 vs 0.

Added explicit `--position-state-snapshot` / `--position-state-group` experiment
and `pen_position_fixture.py`. Validates exact library/config hash, object
layout, field sizes, finite bounds, coefficient selection and snapshot predating
capture; never transplants Android pointers. Original InitPenParams is called
for parameter seeding. Tests cover per-group mutation and rejection before
mutation; verifier rejects different partial seed setups. Full suite: 97 pass.

`pen-reentry-position-seed-all-20261025.json` completes with EVERY frame
unchanged from baseline; comparison artifact of same stem plus `-comparison`
retains all previous statistics. Captured position fields do not explain the
initial transient. This excludes this partial seed, not all process state.
Separate `pen-reentry-position-seed-parameters-20261025.json` and
`pen-reentry-position-seed-positions-20261025.json` runs also complete with
every frame identical; parameter-only and coordinate-only seeding have no
observable effect on this recording either.

Read-only Android checks identify init service `vendor.touchpen_hal` in
`/vendor/etc/init/vendor.surface.touchpen@1.3-service.rc`; root getprop reports
running, process PID 1151. Unprivileged getprop returned empty, so it was not
used as evidence of a stopped service. No restart has been performed.
Proposed next physical test: first pen contact after a controlled init-managed
touch-service restart, with the pen kept away until recording is ready. Warn
about temporary touch/pen interruption and obtain user readiness first. Need
rediscover input node after restart; do not assume event5 remains valid.

### 2026-10-25 — first-contact capture after touch-service restart

User ready for the proposed restart test. Used init `ctl.restart
vendor.touchpen_hal`; process changed from PID 1151 to 23381. Root getprop
confirmed running and recorder probe rediscovered event5/hidraw0 with all slots
inactive, coordinates zero. No flashing/reboot or library/config changes.
Saved `pen-config-before-fresh-service-20261025-01.json` before recording.

90-second capture `duo2-stock-pen-fresh-service-20261025-01.jsonl`, SHA-256
`beea43f245b80df7ea3b87877472fc283cf0c6cdb4b93c3727495c2654efe98c`;
host and device hashes agree. 14,466 HID reads, 28,349 evdev events, zero
SYN_DROPPED, zero framing errors (`pen-fresh-service-framing-20261025.json`).
Prompts after recorder READY: first upright stationary contact in left-panel
canvas, then short slow lines away from edges, then lift. Exact response timing
must come from recorded events, not nominal prompt timing. User confirmation
of normal drawing behavior received; user explicitly reports no finger/palm
contact. Pen use before the start prompt was not separately confirmed.
Service remains running after capture.
Replay/comparison still pending; a service restart does not reset every kernel
or firmware state and is not equivalent to a cold device boot.

Fresh-service replay/comparison completed:
`pen-fresh-service-stock-replay-20261025.json`,
`pen-fresh-service-comparison-20261025.json`. All saved position fields
(history, coordinates, entry, vendor selector and coefficient offset) now match
initialized replay byte-for-byte. 14,229 reports / 19,919 windows processed.
First pen sample at 13.8696 s, last at 55.6781 s; all 8,247 Android pen samples
are tool 1. All 1,357 bidirectionally unique pressure anchors match exact XY,
including the first-contact subset: no coordinate residual among these anchors.
This supports an uncaptured runtime-state/lifecycle difference in prior warm
captures, not a proven specific field or correction algorithm failure.

Do NOT claim full stream parity: 11,143 raw replay samples project to 8,137
changes versus 8,247 Android samples, so whole-stream ordered pairing remains
invalid. Stationary/repeated-pressure and hover samples are not covered by the
unique-contact-anchor result. Next validation should use a fresh-service capture
with both panels and varying tilt/motion, to test whether this exact-coordinate
result extends beyond the controlled left-panel run. User readiness and a new
explicit restart warning required; no second restart has been performed.

Follow-up readiness attempt: service restart did NOT execute because `su` was
inaccessible/not found. Read-only checks show the same serial/build, slot A,
boot_completed=1, uptime about 10 minutes, touch service PID1211 and ADB shell
UID2000. This is consistent with the temporary Magisk boot having been lost
on reboot; no recording or state snapshot started. The known temporary patched
image remains at `artifacts/input-android-roundtrip-20261018/`
`magisk_patched-30700_n5VmH.img` with its earlier verified hash documented above.
Ask before rebooting into that temporary rooted image; readiness for a brief
service restart does not imply readiness for a device reboot. No flash made.

User approved restoring temporary root. Reverified patched image SHA-256
`3b5335084d6c25ed1cb5b4fb907b56ad6a7f79b035ae48c87d41a2ffa7b9c5eb`,
rebooted authorized ADB to bootloader, verified serial/product surfaceduo2 and
slot A, then used `fastboot boot` only. Send/boot both OKAY, 12.848 seconds.
Android returned with boot_completed=1, expected 2023.501.541 fingerprint,
stock 5.4.233-qgki-c1-p-2023_501_24 kernel, and `su -c id` confirms UID0 in
Magisk context. No partition writes or vbmeta changes. New broad pen capture
has NOT started; wait for user to unlock/open OneNote and confirm readiness.

### 2026-10-25 — broad fresh-service attempt paused: OneNote read-only

After readiness, restarted vendor.touchpen_hal (PID1246 ->23053), verified
running and rediscovered inactive event5/hidraw0. Saved
`pen-config-before-fresh-dual-20261025-01.json`; recorded 180 seconds as
`duo2-stock-pen-fresh-dual-20261025-01.jsonl`. Prompted left upright, left
tilted, right upright, right tilted, then pen away. Recorder completed with
18,127 HID reads, 22,090 evdev events and zero SYN_DROPPED.

User then reported OneNote was read-only and requested fixing it before
restarting the test. Preserve this attempt privately, but EXCLUDE it from
the intended drawing/normal-behavior validation; phase execution and app-level
feedback are not established. Read-only app state does not itself invalidate
raw input, but do not use this run to claim the four-phase protocol succeeded.
No replay started. Wait for the user to fix OneNote and signal readiness;
repeat using a new filename/snapshot, without overwriting this attempt.

### 2026-10-25 — repeat interrupted by device reboot

User fixed OneNote and requested restarting the test. Restarted touch service
PID23053 ->3697, confirmed running/inactive slots, saved
`pen-config-before-fresh-dual-20261025-02.json`, then started 180-second
`duo2-stock-pen-fresh-dual-20261025-02.jsonl`. Recorder emitted READY.
After left-upright prompt and ~25-second wait, issued left-tilted prompt;
next recorder poll exited255 without DONE. ADB and fastboot disappeared, and
user reported screen off followed by phone reboot. Asked user to stop drawing.

ADB returned on same serial, boot_completed=1, uptime <1 minute; both exposed
bootreason properties say only `reboot`, insufficient to identify a crash,
watchdog or user-triggered cause. `su` no longer present (temporary-root boot
lost). Interrupted root-owned capture exists but is only 593 bytes; not pulled
or interpreted, no successful sample preservation assumed. pstore denied to
unprivileged shell. No automatic test/restart/reflash attempted after reboot.
Preserve this filename and snapshot, exclude this attempt from algorithm
validation, and investigate/recover root separately before further captures.

User believes reboot was spontaneous, then approved restoring temporary root.
Before reboot, accessible DropBox index listed SYSTEM_BOOT entries but no
matching retained kernel/watchdog/crash entry. Reverified patched image hash,
serial/product surfaceduo2/slot A, and used fastboot boot only (send/boot OKAY,
12.806 seconds). Android boot_completed=1, expected build/kernel, UID0 Magisk
verified. Root inspection after this deliberate reboot finds pstore empty and
/proc/last_kmsg absent; cannot identify the earlier reboot cause from these
checks, and the intervening boot limits evidence preservation.

Recovered interrupted `duo2-stock-pen-fresh-dual-20261025-02.jsonl`: just one
metadata record, no input events. It remains excluded; the failed run cannot
support algorithm conclusions. No partition writes, test restart or service
restart performed during this root-restoration turn.

### 2026-10-25 — broad fresh-service capture 03 completed

User ready after temporary-root restoration. Restarted touch service
PID1146 ->15730, confirmed running and inactive event5/hidraw0; saved
`pen-config-before-fresh-dual-20261025-03.json`. Recorded 150 seconds with
left upright, left tilted, right upright, right tilted prompts (~20-second
waits between prompts), then pen away. Phase timing/behavior needs user
confirmation and recorded-event analysis, not nominal wait-time assumptions.

Private capture `duo2-stock-pen-fresh-dual-20261025-03.jsonl`, SHA-256
`35243de20c507fd4b00808269eead3bd1bea2cd4bbcc0c1717c39e81e05475da`.
Added a concurrent read-only tail to host `.stream.jsonl`, bounded by timeout
160 seconds, to retain data if the phone reboots before final sync. Stream,
final pull and phone file hashes all match; tail timeout124 was expected.
31,983 HID reads, 90,963 evdev events, zero SYN_DROPPED, zero framing errors
(`pen-fresh-dual-03-framing-20261025.json`). Recorder completed normally and
touch service remains running. No replay yet; no user-confirmed normal drawing
or accident-free protocol yet. No firmware/library/partition changes.

User subsequently confirms everything behaved normally, with one brief finger
touch. Phase/panel of that contact is unspecified. Retain capture for comparison
but do not classify it as strictly pen-only; check reported finger intervals
before attributing any residual to tilt, panel changes or initialization.

User then reported another unexpected reboot AFTER capture 03 had completed
and all three copies had been hash-verified. Host replays were offline; no
phone input test was running at that point. ADB returned, uptime ~1 minute,
boot_completed=1, generic `reboot` reasons, PID1155, no su. Accessible DropBox
index adds SYSTEM_BOOT 2026-10-25 18:28:52 but no kernel/watchdog/crash entry;
crash log buffer empty. Do not attribute cause to pen algorithms, Magisk,
service restart or hardware without additional evidence. No further device
restart/root boot attempted; ask whether it occurred idle with pen away.

Separately, BOTH host replays hit the bounded emulator heap at report29,998,
processed window41,997 (LR0x651940, manager entry0x360c84). Artifacts
`pen-fresh-dual-03-stock-replay-20261025.json` and
`pen-fresh-dual-03-active-centroids-reference-20261025.json` are INCOMPLETE,
not parity evidence. This is the emulator's retained-allocation limit, not
evidence of the phone reboot cause. Preserve files; fix bounded replay memory
handling or explicitly partition experiments before claiming full results.

User clarifies that the interaction was finished and the pen had already been
put down before the second reboot. Thus no active drawing was occurring at
reboot. This does not exclude delayed service/kernel/firmware or power effects,
and does not establish whether the pen was outside proximity/charging range.
Classify as delayed post-test spontaneous reboot (user report), not a known
stroke-triggered failure. Keep reboot diagnosis separate from offline replay;
leave the current unrooted stock boot untouched for now.

### 2026-10-25 — complete broad replay after bounded heap extension

Added explicit `--heap-mib 64` (default remains 32). Allocations below the
original bound keep their addresses; a separate overflow arena avoids the
stack/import/TLS regions. `free` still retains allocations: this is a bounded
offline capacity adjustment, not an Android memory-leak diagnosis or fix.
Allocation bounds/address preservation and verifier setup checks are tested.
All 99 tests passed before the next ring-history implementation; Ruff F clean.

Both `pen-fresh-dual-03-stock-heap64-20261025.json` and
`pen-fresh-dual-03-active-centroids-heap64-20261025.json` finish 31,613 reports,
44,259 processing windows. Stock allocation extent total 35,050,704 bytes.
All 29,997 completed frames preceding the failed old replay's final partial
frame match the extended stock replay. Old failed artifacts remain preserved.
Active-centroid replacement: 24,662 calls, all 31,613 frames exactly equal.

Android comparison `pen-fresh-dual-03-comparison-20261025.json`: 12,559/12,654
unique nonzero-pressure anchors exact XY, 12,619 within one unit. All 95
nonexact anchors cluster at 71.8835..72.7694 seconds (83 samples) and
73.2121..73.8403 seconds (12 samples, dy=-1 only). These timestamps are relative
to metadata mono_ns=113407435944. Projected replay changes 24,575 vs Android
24,589, so no ordered full-stream pairing or equivalence claim. Physical
finger contact timing is unknown; all reported pen samples are tool1.
This broader fresh-service test does NOT reproduce the earlier smaller test's
all-exact anchor result. Do not generalize that earlier result to all input.
Read-only replay trace and Android-pow control are the next offline checks.
Phone left untouched; no root restoration, service restart or deployment.

Follow-up controls: `pen-fresh-dual-03-android-pow-20261025.json` makes 346,670
Android pow calls with zero host-result differences and unchanged complete
frames. `pen-fresh-dual-03-position-trace-20261025.json` records 885 bounded
FindPosition calls at 70..75 seconds without changing any frame. Residual
intervals and neighboring correct intervals share the same state and
model/method/history selection (0,3,0); two earlier calls use history=1.
This is not evidence of a unique failing model branch.

Contact grouping (gap >300ms) places left contacts at 10.512..28.307 and
28.754..69.951 seconds, followed by right contact at 71.858..104.558. Thus the
first residual is ~26ms after the handoff's first right contact. This suggests
investigating handoff/transient state, not assuming spatial calibration error;
the comparison still uses subset anchors, not causal sample pairing.

Independent `pen_ring_history.py` models the ring-history fallback/recovery
state, including the 40-call history budget, 10-call recovery, invalid 3.0
sentinel, flag transitions and uint32 counter wrap. These are call counts,
not timers or a physical distance threshold. Nine methods and the emulator
bridge pass 12,000 synthetic transitions with exact state/return checks.
Constructors/copies/direct caller field accesses remain stock in replay.
`pen-fresh-dual-03-ring-history-20261025.json`: 49,888 replacements, all 31,613
frames exact. Eight methods execute in this capture; reset has zero calls
and is covered synthetically, not by this real capture. Full suite 102 tests.

Future `--include-tip-offset-state` snapshots additionally include the embedded
25-byte ring-history object at PenPosition+0x30, checked twice for stability.
No new live snapshot has been taken; existing snapshots lack this field.
Next proposed physical test: fresh service, right panel FIRST, then left.
Requires readiness and temporary root/service restart; no test auto-started.

Second ring-history validation: `pen-no-palm-ring-history-20261025.json`
preserves all 25,727 frames of the independent mixed tip/eraser capture with
23,200 substitutions. Again eight methods execute; reset is synthetic-only.
Both full replay pairs pass `verify_alpha_replay.py --stage ring_history`.
Ruff F checks pass for all changed/new modules. No replay jobs remain running.

### 2026-10-25 — temporary root restored for right-first control

User explicitly requested root restoration and test preparation. Verified ADB
serial 0F01V80213900A, stock build 2023.501.541, slot _a, and patched-image
SHA-256 3b5335084d6c25ed1cb5b4fb907b56ad6a7f79b035ae48c87d41a2ffa7b9c5eb.
Rebooted bootloader, confirmed product surfaceduo2/current-slot a, then used
`fastboot boot` only. Send/boot succeeded in 12.811 seconds; no partition
writes. Android boot_completed=1 and Magisk UID0 confirmed.

Restarted vendor.touchpen_hal PID1208 ->5163 with pen kept away as requested.
Recorder probe finds event5/hidraw0 and all tracking slots inactive. Saved
`pen-config-before-fresh-right-first-20261025-01.json`, including the new
ring-history field. Drawing capture has NOT started: user must open a writable
drawing page and confirm readiness before right-first instructions/recording.

User ready: completed 100-second right-first capture with service PID5163
unchanged. Prompted upright right drawing, then left after ~25 seconds, then
right again after another ~25 seconds, then pen away. Actual compliance and
accidental contact remain to be confirmed; prompt timing is not event labeling.
Recorder: 27,618 HID reads, 73,362 evdev events, zero SYN_DROPPED. Private file
`duo2-stock-pen-fresh-right-first-20261025-01.jsonl`, SHA-256
`90c3bcc57c6dc839b305dc3983ebb80882e17b47badebdf3762fb441426e5680`.
Final host pull and device hash match; concurrent host tail retained separately
with expected timeout124. Snapshot is
`pen-config-before-fresh-right-first-20261025-01.json`. No replay or full
algorithm-parity claim yet. No service/firmware changes during recording.

User confirms normal drawing and no accidental taps. Framing analysis has zero
errors; all three saved copies match. Contact groups (gap >300ms): right
11.439..43.320s, left44.566..65.413s, right66.851..83.903s and84.355..93.263s.
Capture metadata mono_ns=110810232352. Initial saved ring-history fields are
(0.0,0.0,0,0,0), not the Reset() sentinel; do not equate construction-time
zero state with a later explicit reset.

User then reports another reboot after putting pen down. ADB confirms fresh
uptime24.39s at19:25:18 CET, boot_completed=1 and no su. Boot reasons generic
`reboot`, no crash-buffer entries, previous-boot logcat unavailable,
/proc/last_kmsg absent, pstore permission denied unrooted. No further reboot
or root restoration attempted. Private evidence:
`android-post-right-first-reboot-20261025-01.txt`,
`android-post-right-first-reboot-details-20261025-01.txt`,
`android-right-first-system-server-wtf-20261025.txt`.
DropBox brightness warnings say requesting nits without a mapping and occur
repeatedly before/after reboot; they do not establish reboot causality.
Battery sample after reboot:100%, charging,42.0C; not proof of a thermal cause.
Asked whether pen was away, attached for charging or resting on a screen.
Offline replay jobs continue; captured input is safe and not invalidated by
the later reboot. Device stayed untouched during these host replays.

Right-first stock replay finishes27,369 reports/38,317 windows. Comparison
`pen-fresh-right-first-comparison-20261025.json`:7,450/7,835 exact anchors,
7,772 within one unit; projected20,268 vs20,281 Android samples (not ordered
parity). Exact/total by observed phase:right3,737/3,860,left1,991/2,087,
return-right1,722/1,888. Larger residuals begin at first contact in EACH phase:
11.442..13.037s,44.566..45.529s,66.851..67.808s. Smaller one-unit tails follow.
This rules out interpreting the prior result as exclusively a right-panel or
left-to-right effect. Continue offline startup/entry/handoff state investigation;
no new physical capture needed yet. Artifacts remain private.

User confirms pen was AWAY FROM THE PHONE before this reboot, not attached
for charging or resting on a screen. Classify as idle post-interaction reboot;
do not attribute it to charging attachment, contemporaneous screen contact or
pen algorithms. Delayed effects and unrelated power/service/kernel causes
remain unresolved. No additional root boot performed.

Right-first independent ring-history replay passes strict comparison:
27,369 identical frames,42,786 substituted calls. Both replay jobs completed.

### Reboot timing clarification: capture teardown is a candidate

User clarifies "pen down" was shorthand for a few seconds after the assistant
said capture had finished, not evidence that putting the pen down triggered
anything. Correct the investigation framing: recorder/host-stream teardown
must be considered alongside device/service/power causes. Do not dismiss it
because capture is described as read-only or because replay runs on the host.

Source audit of android-paired-capture.go: normal deadline writes an end
record, fsyncs, prints DONE, then deferred cleanup unregisters signal handling,
closes the output file, closes evdev, and closes hidraw. No explicit reboot,
service restart, controller write or input injection. This does NOT establish
that the underlying driver close/release paths are harmless. The concurrent
host tail also ends when its timeout expires, closing a separate ADB stream;
it reads the capture file, not the raw-input nodes. Post-capture commands were
read-only file copying/hashing. No broad process kill or reboot was issued.

Timing caveat: capture metadata wall anchor plus monotonic duration places
the end record around18:23:26 UTC; post-reboot date/uptime estimates a new
boot around18:24:54 UTC (~88 seconds later). End-record time precedes fsync,
descriptor closure and the later user-facing completion message. Approximate
cross-boot wall timing cannot rule out delayed teardown/watchdog effects.

Next diagnostic should separate recording completion, file sync/close,
input descriptor close, recorder exit and ADB-tail termination, retaining
timestamped logs on host across the transition. Start with a no-drawing control
and no service restart, then vary one teardown action at a time. This is a
proposed instrumented test, not an identified fix; no code/device changes or
new root boot performed during this source audit.

Prepared separate `tools/touch-re/android-input-teardown.go` (not a replacement
for the capture recorder). Explicit --execute/exact evdev path required; checks
digitizer ID and touchscreen name. Three default180s phases: both inputs open
and drained, close evdev/hold hidraw, close hidraw/hold process alive. JSON
stdout timestamps bracket opens/closes and process exit, with5s heartbeats.
Raw input is discarded; no capture file/fsync, tail process, controller writes,
service restart or reboot commands. Interrupted/error paths clean up input
handles and are not equivalent to normal phased completion. Reproduction here
would implicate the shared input/teardown environment; absence would not clear
the original recorder/file-sync/ADB-stream path.

Lifecycle-order and fail-stop tests pass; go vet passes; ARM64 static build
`artifacts/touch-re-work/duo2-input-teardown-20261025-01`, SHA-256
`5f0523ad8d9fb597f6cb225a239fe6ae2a319c64c390297693a9f59c5785b183`.
Not uploaded or run yet. Phone confirmed up336s on unrooted stock boot.
Need user readiness for temporary root and a no-drawing test; retain host
logs across all phases and observe beyond process exit. Do not restart the
touch service before this control, which would add another variable.

### 2026-10-25 — idle staged teardown control did not reproduce reboot

User ready; verified serial/product/slot and patched image hash again, then
temporary fastboot boot succeeded12.821s. UID0 and boot_completed confirmed.
No touch-service restart: PID1157 remained the boot-started service throughout.
Resolved event5 via /proc/bus/input/devices (sysfs name read denied); diagnostic
also validates the name through EVIOCGNAME. Uploaded only the uniquely named
diagnostic to /data/local/tmp and verified its SHA-256. No partition writes.

Host logs under `artifacts/touch-re-work/teardown-control-20261025-01-*`:
`stages.jsonl`, `kernel.txt` (dmesg -w), `system.txt` (filtered logcat).
No raw input retained in this test. Stages, monotonic seconds:
both-open46.154..226.155; evdev close226.155; hidraw-only through406.156;
hidraw close406.156; process remains alive through586.158 then exits0.
Each180s phase completed; timestamps bracket successful descriptor closures.
At uptime729.14s (>142s after process exit), ADB still available, same PID1157;
root separately verified UID0 at uptime~666s. No reboot observed and both
digitizer heartbeats continue in kernel log. Targeted panic/restart/watchdog
search found no matching crash indication in retained logs.

Interpretation: closing these two handles and exiting this no-drawing helper
did not reproduce the failure. Does not exclude original recorder's heavy
JSON/file/fsync workload, tail-session cleanup, pen-dependent state, service
restart effects, or intermittent bugs. No original-recorder reproduction or
new pen interaction attempted in this control. Next discriminating control:
original recorder without drawing/service restart, retaining host kernel logs
and observing after completion; obtain user readiness before another run.

Both bounded host log collectors ended with expected timeout124 at720s.
Final device uptime790.47s, service still PID1157 (>204s after helper exit).
Final SHA-256: stages99c816b792afbb77e47ce8bb2161e7d15f9b19a707176480e710be3d34c7cb09;
kernel0b14b775b4940fb441ab6a749d167f48b663e8d265b3535458dd2068cb74dd0c;
system3816f04bd292b63f17286c15bdd59b9845a210755a8c7b16e2987380bfe76d5b.

Cleanup check found our remote `dmesg -w` PID4967 survived local ADB timeout.
Verified exact command/PID and terminated only that logger with SIGTERM;
subsequent pidof dmesg empty. Diagnostic process was already absent. This
demonstrates that local stream timeout does not guarantee remote-reader exit;
future tail/logger controls must check their exact remote process lifecycle.

### 2026-10-25 — original recorder idle with OneNote: no reboot reproduced

User requested OneNote open for comparability. Confirmed foreground
com.microsoft.office.onenote/.ui.navigation.ONMNavigationActivity and root.
Same existing boot, touch-service PID1157; no service restart or new root boot.
Requested no drawing/touch. Original recorder ran100s with concurrent host
tail timeout110s, plus360s host kernel/filtered-system logs. Recorder completed
269 HID reads,0 evdev events,0 SYN_DROPPED; this confirms no recorded touchscreen
activity. File copy/hash sequence repeated after completion.

Capture `duo2-stock-idle-onenote-20261025-01.jsonl` in private roundtrip folder;
host stream/final pull/device hashes identical:
db4ea4a2b2697ed27b6f3bba28f9ee816a0cf906691159a10711dbca2c0cdcd0.
Capture end mono_ns1157232202265. No reboot at uptime1287.87 (>130s later).
Original tail remained alive after local timeout: verified exact PID21095/
command, SIGTERM only that reader, absent at uptime1299.18. No reboot at
uptime1419.35 (>120s after reader termination,>262s after capture end), service
still1157, UID0 retained. Both host log collectors ended expected timeout124.
Verified orphan logger PID20932 dmesg -w, terminated only it and checked absent.
Private logs `original-recorder-idle-20261025-01-{kernel,system}.txt` and framing
analysis retained. No capture/replay processing or device configuration changes.

Conclusion: original recorder idle with OneNote, file sync/exit, local tail
disconnect and later remote reader termination did not reproduce reboot.
This does not test the far larger active-pen data volume or pen-dependent
runtime state, and it deliberately omits touch-service restart. Next useful
control is active pen capture with retained kernel logs but no service restart
on this already stable rooted boot. Ask user readiness before any drawing.

### 2026-10-25 — active capture without service restart; return to library work

User agreed; OneNote foreground, root retained, boot-started service PID1157
unchanged. Original100s recorder plus110s concurrent tail,420s host kernel and
filtered-system logs; prompted right/left/right drawing then pen away. No new
root boot or service restart. User confirms normal drawing and asks to park
reboot investigation and resume library reversing; accidental-contact status
not separately confirmed.

Private capture `duo2-stock-active-no-restart-20261025-01.jsonl`, SHA-256
358b0b7c707c2f07356b8154797a92a179b0b7b07e6391a1e2257650410c50e1.
Stream/pull/device hashes identical;28,332 HID reads,82,743 evdev events,
zero SYN_DROPPED or framing errors. End mono_ns1643393324736. Service still1157
at uptime1774.81 (>131s after end). Verified tail PID22383 and terminated only
it; absent at1782.15. At2014.04 (>370s after capture,>231s after tail stop),
phone remains on same boot and service1157. Both420s log collectors ended
expected timeout124. Verified orphan dmesg -w PID22239, SIGTERM only that
logger, confirmed absent. Logs `original-recorder-active-20261025-01-*`.
No reboot reproduced in this run. Service-restart/early-boot/intermittent
conditions remain unresolved, not proven causal. No further reboot tests.

### 2026-10-25 — independent antenna-border classifier and combination arithmetic

`pen_border.py` independently implements IsAntennaNearBorder behavior for
axes0/1 and byte arguments, caller-supplied region bounds/table, stitched-axis
lookup, flips/swap, inclusive ranges, overlap precedence, and output enum.
Threshold arithmetic uses promoted integers rather than byte wrapping.
Invalid region255 returns false WITHOUT changing the caller's output enum.
`reference_border_hook.py` supplies topology from verified live-emulator
fields/GOT tables; no learned model constants are embedded.8,000 synthetic
stock comparisons validate return value, output enum and unchanged object.

Mixed tip/eraser replay `pen-no-palm-border-reference-20261025.json` validates
785 replacements (515 near-border,170 stitched lookups), all25,727 frames
exact. Invalid-region path covered synthetically only in this capture.
`pen-fresh-dual-03-border-reference-20261025.json` completes but has ZERO
calls; strict verifier correctly rejects it as stage-validation evidence.

`pen_position_combine.py` separately reconstructs finite coarse/fine arithmetic
for model branches0,2,3,4 and default handling.8,000 synthetic cases compare
exact output doubles and the entire candidate-row array. Caller-supplied model
predictions and border classifications remain inputs; no learned predictor is
implemented. Model4 subtraction updates output but leaves candidate row
unchanged, unlike addition; preserve this distinction. Includes axis flags,
negative-zero inputs, enum defaults and guarding unbounded/nonfinite inputs.
This component has no full-replay bridge yet and no real-capture substitution
claim. No phone code/configuration changed by library reconstruction.

### 2026-10-25 — coarse/fine integration and ring feature reconstruction

The subsequent `reference_combine_hook.py` now composes independent combination
arithmetic with the independent border classifier. All8,000 synthetic cases
also compare bridge output and whole object/auxiliary/row buffers against stock.
Unsupported method rows and aliased output spans fail explicitly.

Strict full-replay verification succeeds:

- `pen-no-palm-combine-reference-20261025.json`:25,727 frames unchanged,
  5,935 calls (model0:5,523;model4:264;model2:120;model3:28),528 border
  queries including85 stitched lookups.
- `pen-fresh-dual-03-combine-reference-20261025.json`:31,613 frames unchanged,
  12,419 calls, allmodel0; this capture does not validate the border branches.

`pen_ring_features.py` reconstructs the square-root amplitude normalization
before prediction. Either method6/7 selects the alternate source. Two nine-value
axes are normalized independently to sum9; a nineteenth square-root value is
written but remains unnormalized. Silent axes produce NaNs, not clamped zeros.
Assembly confirms sequential binary64 addition.6,000 synthetic comparisons
include full auxiliary-buffer equality, uint32 extremes, silence and both input
sources. No learned weights/constants or vendor source were copied.

`pen-no-palm-ring-features-reference-20261025.json`:25,727 frames unchanged,
5,639 normalization calls,264 alternate-source calls and4 silent axes. This
validates NaN behavior on saved input, not merely synthetic zeros.

`pen_model_area.py` independently classifies interior/near-edge/edge from
caller-provided antenna pairs and topology.12,000 synthetic cases, including
stitched/invalid regions and byte wrapping, match stock result and writes through
`reference_model_area_hook.py`. The second antenna pair's temporal meaning is
not assumed. Full-replay verification remains pending at this checkpoint.
No device access or deployed software changes during this offline work.

Further completed checks:

- Broad dual-panel ring normalization:31,613 identical frames,12,419 calls,
  no alternate-source calls,4 silent axes. Artifact
  `pen-fresh-dual-03-ring-features-reference-20261025.json`.
- Mixed model-area selection:25,727 identical frames,5,647 calls;
  interior5,375,near155,edge117. Broad dual:31,613 identical frames,
  12,419 calls,allinterior. Artifacts `pen-no-palm-model-area-reference-20261025.json`
  and `pen-fresh-dual-03-model-area-reference-20261025.json`.
- Near-edge model selection now independently implemented in `pen_model_area.py`:
  axis0 current then reference takes priority over axis1 current then reference;
  flips/swap affect border enum, which chooses model2/3. No match retains
  border4 and defaults model2 (not evidence of an edge).12,000 synthetic
  comparisons cover result and complete auxiliary state. Mixed replay
  `pen-no-palm-near-edge-reference-20261025.json` preserves25,727 frames with
  148 calls:model2=120,model3=28; border0=67,border1=28,border2=53.
  Border3 and defaultborder4 are covered synthetically, not in this replay.

`pen_tip_normalizer.py` additionally reconstructs stateful normalization of ten
caller-provided amplitudes, interleaved summation, phase-controlled two-value
history, and reuse of the older value when both methods select4. Zero total
produces infinity rather than clamping.8,000 stateful synthetic comparisons
match full auxiliary buffers through `reference_tip_normalizer_hook.py`.
Identity meaning is not assumed to be physical panel identity. Bounded bridge
accepts IDs0..2, failing outside that range. Live-capture replay pending.

These tests compare data buffers and replay frames, not complete floating-point
exception-register side effects or an Android ABI replacement. No trained tree
constants were incorporated. Stock prediction and remaining feature/lifecycle
logic still execute in replay.

Final offline verification for this batch:

- `pen-upright-tilted-near-edge-reference-20261025.json`:14,345 frames unchanged,
  183 calls,allmodel2,border0=35,border2=148. Still no real border3 coverage.
- `pen-no-palm-tip-normalizer-reference-20261025.json`:25,727 frames unchanged,
  5,911 calls,IDs1/2=2,982/2,929; phases0/1/2/3/4=14/2,312/3,534/38/13.
- `pen-fresh-dual-03-tip-normalizer-reference-20261025.json`:31,613 frames
  unchanged,12,419 calls,IDs1/2=6,210/6,209; phases1/2/3/4=257/12,154/1/7.
  Both tip-normalizer replays have ZERO older-history reuse calls. That fallback
  is synthetic-only evidence; do not claim it explains the recorded residuals.
- Full117-test suite passes with private stock/libm oracles; Ruff F passes.
  All replay processes finished. No phone commands, capture or deployment ran.

Next interactive validation: request a controlled tip-only perimeter/corner
capture on both panels, first upright then tilted, avoiding palm/finger contact.
Aim to expand real edge-model coverage (border3 still absent) and inspect
fallback activation; neither is guaranteed by a physical gesture. Respect
OneNote's top toolbar/dead drawing area: app refusal to draw is not a middleware
failure. Ask readiness before any timed capture; do not restart touch service
to create this test. Existing crash investigation remains parked/unresolved.
Remaining offline algorithm work includes feature-vector assembly, tip/ring
cross-features, learned-model boundary, state persistence and lifecycle/dispatch.

### 2026-10-27 — perimeter capture, physical panel labels pending clarification

User explicitly ready. Verified device0F01V80213900A, root available,
touch-service PID1157, uptime178119.56s and OneNote foreground. Stay-awake7.
No existing recorder/tail/dmesg processes found. No reboot, service restart or
settings change. Saved pre-capture snapshot
`pen-config-before-perimeter-20261027-01.json` with recent-pen and narrow
tip-offset state; config SHA18a25664e2b454586b8713fcf438351f357f834cfefb8b730c7b524be443e1cf.

160s recorder run, with approximately30s prompts for left upright, right
upright, left tilted, right tilted, then pen away/idle. Prompt boundaries are
approximate, not synchronized ground-truth markers. User subsequently reports
left/right were switched and the curved fold edge made tracing difficult.
Asked whether reversal applied throughout or only part; physical labels remain
UNCONFIRMED. Do not treat the prescribed sequence as observed panel identity,
or difficulty tracing the curvature as a digitizer failure. No repeat requested.

Capture `duo2-stock-pen-perimeter-20261027-01.jsonl` in the existing private
roundtrip artifact directory:136,900,177 bytes, SHA256
`4cc1ba6a0afc7c67848ae78ee1c6234469b15fc300f50166eeaaa6ee896e47e6`.
Phone and pulled-file hashes match. Initial adb pull lacked permission;
changed ownership of this one capture to shell:shell (mode remains0600), then
pulled successfully.42,242 HID reads,103,837 evdev events,zero SYN_DROPPED,
zero descriptor-framing errors;41,860 selected pen reports. Normal duration
footer mono_ns52990808299576. Framing artifact
`pen-perimeter-framing-20261027-01.json`. Hidraw losslessness not established.
At uptime178337.88s service remains1157; no reboot observed at this check,
not a long post-capture stability guarantee. Recorder exited normally; no
tail/log collectors started. Replay/model-coverage analysis not yet performed.

User clarification: believes left/right were reversed for all four sections.
Tentative physical order is right upright,left upright,right tilted,left tilted.
Retain uncertainty and approximate prompt timing; do not present these labels
as independently established ground truth. Fold-edge tracing was constrained
by curvature. The complete capture remains usable for offline path coverage.

### 2026-10-27 — perimeter replay and expanded edge coverage

Restarted the stopped isolated analysis pod. Increased the CLI report ceiling
from40,000 to50,000 to accommodate all41,860 selected reports; heap remains
explicitly bounded at64MiB. First pod exec attempts failed before processing;
no partial artifacts were accepted. Baseline and both substitutions complete
58,604 processing windows without failure.

- `pen-perimeter-stock-20261027-01.json`:complete stock baseline.
- `pen-perimeter-near-edge-20261027-01.json`:all41,860 recorded frames exact,
  4,830 replacement calls,model2=1,371/model3=3,459;
  border0=747,border2=624,border3=3,459. This supplies the previously missing
  real border3 coverage. Combined with earlier mixed capture, all four real
  border enums now exercised; defaultborder4 remains synthetic-only.
- `pen-perimeter-tip-normalizer-20261027-01.json`:all41,860 frames exact,
  30,350 calls,IDs1/2=15,180/15,170. StillZERO older-history fallback calls.

Android event reconstruction yields30,890 pen samples,alltip tool1;29,837 have
nonzero pressure. This does not establish absence of finger/palm contact.
No exact physical phase boundaries inferred from the approximate prompts.
`pen-perimeter-comparison-20261027-01.json`:12,379 unique pressure/time anchors,
9,521 exact XY and10,131 withinoneunit; projected counts31,016 vs30,890 so
full ordered equivalence remains unestablished. Largest anchor residual is
dy658 at51.377s; another cluster reachesdx-66 at40.740s. Anchor pairing is a
subset diagnostic, not guaranteed sample identity or physical accuracy.
Requested subjective behavior confirmation; no additional capture started.

`pen_cross_features.py` independently implements18 antisymmetric amplitude
features from caller-provided five-value tip/nine-value ring vectors. Explicit
product ordering preserves binary64 rounding without FMA/reassociation.
6,000 synthetic comparisons through `reference_cross_features_hook.py` match
all output bytes and guard regions, including signedzero and canonical NaNs.
Rejects infinities/unbounded finite inputs and overlapping output/input spans.
Full perimeter substitution and read-only39..53s position trace pending.
No proprietary trained weights included and no device changes made.

Cross-feature perimeter validation completed:32,120 replacement calls and
all41,860 frames unchanged (`pen-perimeter-cross-features-20261027-01.json`).
Full120-test suite passes and Ruff F passes. Read-only position trace remains
pending at this checkpoint. User asked whether drawing felt normal besides
curvature or showed jumps/false clicks/missing strokes; awaiting response.

User reports intermittent stopping, probably after moving beyond the active
screen/pen area; moving back inward and sometimes lifting restarted drawing.
Record as reported boundary exit/re-entry, not a confirmed driver fault or
proof all stopped strokes were outside the sensing area.

Read-only39..53s trace completed (`pen-perimeter-position-trace-20261027-01.json`):
3,656 position events, all41,860 replay frames/processing counts identical to
baseline. Around40.65..40.90s, predictions remain model4/method7/history0;
same model in neighboring39..40s and41..42s. At40.642865s Android pressure
goes tozero; contact resumes40.722841s, just before thedx-66 cluster40.740052s.
Temporal proximity supports investigating contact-entry state, not causality.
Around51.35..51.41s the model is also4/7/0 and no tip-offset calls are observed;
no corresponding pressure-zero transition in that window. The isolateddy658
anchor must not automatically be attributed to the same mechanism.

Static auxiliary-state audit confirms Create/Store routines copy substantial
per-axis state in addition to the narrow saved tip history; current snapshots
are not full processing-state snapshots. Existing bounded partial-position
seed experiment is being rerun on this perimeter capture, not transplanted to
the phone. Learned predictions and unimplemented host lifecycle remain stock.

`pen-perimeter-partial-state-20261027-01.json` completed successfully; all
41,860 frames and counts identical to baseline after legacy `all` partial seed.
Thus saved vendor/tip-correction history/position/entry fields did not change
this replay. This does not clear other unsnapshotted state or host dispatch.

Added opt-in `snapshot-pen-config.py --include-estimator-state` (requires
`--include-tip-offset-state`) and matching replay `--position-state-group estimator`.
Version1 subset contains pointer-free methods+0xe8, antenna selectors+0x268,
normalizer history+0x270, tip amplitudes+0x6e0,ring amplitudes+0x730,
flags+0xb68 and ring history+0x30. Source/destination transfers checked in
Create/Store auxiliary-state code, including assembly. No live snapshot of this
new subset has been taken. Existing capture cannot retrospectively supply it.

`pen_estimator_fixture.py` validates all fields before mutation, rejects missing
versions/malformed lengths/unverified methods/unbounded finite values and
preserves saved NaN/Inf bits. Replay changes only explicitly whitelisted spans;
tests compare the entire surrounding object. Legacy `all` keeps its old meaning
and does NOT silently include this new experimental subset. Snapshot repeats
the selected reads for stability; still not an atomic/full state capture.

Next requested interaction: one-panel centre lift/re-contact contrasted with
edge exit/re-entry, with the expanded pre-capture snapshot. Use separate prompts,
keep pen away while snapshotting, do not restart service. No test started.

Checkpoint: full122-test suite passes with private stock/libm oracles; Ruff F
passes. All replay/decompiler/test jobs from this batch finished. Phone was not
modified or accessed during this offline batch. Awaiting user readiness for
the expanded-snapshot capture.

### 2026-10-27 — restarted single-panel centre/edge capture

Initial readiness turn was interrupted after read-only connection checks;
no snapshot or recorder had started. User requested restart. Rechecked root,
OneNote foreground and servicePID1157; no existing recorders/log tails.
Expanded pre-capture snapshot `pen-config-before-centre-edge-20261027-01.json`
succeeded with recent-pen, tip-offset and version1 estimator fields. Config hash
unchanged18a25664e2b454586b8713fcf438351f357f834cfefb8b730c7b524be443e1cf.
No service restart/reboot/settings change.

100s capture: instructed only panel on user's right, pen upright/palm away;
first centre short strokes with approximately1s lifts, then outer-right edge
outward/inward strokes (not hinge), with separate prompts roughly30s apart;
then pen away/idle. Actual execution and recovery behavior awaiting confirmation.
Prompt timing is approximate, not ground-truth phase boundaries.

Private capture `duo2-stock-pen-centre-edge-20261027-01.jsonl`:24,427,757 bytes,
SHA256`9cae707c7c49b56b3dc49d210b4531b3bf197abf25f06ec26cb4b2fd40805374`.
Phone/local hashes match. Ownership of this capture only changed toshell:shell
for adb pull, retaining0600.7,912 HID reads,14,465 evdev events,zero SYN_DROPPED,
zero framing errors,7,610 selected pen reports. Framing artifact
`pen-centre-edge-framing-20261027-01.json`. At uptime186805.06s service still1157;
no reboot observed at this check. No logger/tail launched. Stock and opt-in
estimator-state replays started; no new capture running.

Both replays completed7,610 frames/10,654 windows with nofailure. Opt-in
estimator-state seeding leaves every frame identical tobaseline. Comparison
artifacts `pen-centre-edge-{stock,estimator-state}-comparison-20261027-01.json`
both report1,445 pressure/time anchors,172 exactXY,250withinoneunit;
dx median6,min-38,max20;dy min-1520,max437. This substantial residual is NOT
fixed by the selected initial estimator fields; subset matching does not prove
sample identity or physical accuracy. No attribution to model/library defect
without further analysis. All jobs finished; awaiting user's confirmation of
the actual single-panel sequence and observed edge re-entry behavior.

User subsequently confirms both sections used the right panel and drawing
resumed on moving inward from the outer edge. No further capture started.

Time-binned anchor analysis (seconds relative to capture metadata, not exact
prompt boundaries): 20..35s has27/27 exactXY anchors;35..50s has26/548,
50..70s has70/775,70..100s has49/95. The early centre subset is exact while
edge-use residuals grow; this localizes the discrepancy in this capture without
proving all centre samples match or that pressure anchors identify identical
samples. Android contactX reaches17455 during the edge portions. At54.813..54.817s,
four anchors have replayY6909 versus AndroidY8380..8429 (dx1..7); investigating
this plateau separately from the smaller median horizontal residual. Projected
sequence counts4518 versus4523 still preclude complete ordered equivalence.
Read-only position/pre-smoothing trace of52..55s started against the saved
capture; no phone interaction or changes needed.

Trace completed: `pen-centre-edge-position-smoothing-20261027-01.json`,798
FindPosition events,400 model calls (all4/7/0). All7,610 frames and summary
counts identical to baseline; no failure. Around54.813..54.817s, pre-smoothing
report leading coordinate pairs are(8519,17445)..(8589,17436), whereas final
anchored replay output hasY6909. Thus the large plateau is not already present
in those leading pre-smoothing coordinates; investigate smoothing and later
reporting/fixture state before blaming the learned edge-position estimator.
This does not establish exact correspondence of every intermediate report to
an Android event, nor explain the smaller horizontal residual. All jobs finished.

### 2026-10-27 — traced the edge plateau to physical-boundary cropping

Added bounded read-only `--inspect-filter-ns` tracing through position filtering,
offset/jitter correction, report generation and physical-boundary processing.
Private artifacts `pen-centre-edge-{filter,report-trace,crop-trace}-20261027-01.json`
all preserve every7,610 frame and processing count. The final trace has6,789
events. At54.813685812s smoothing yields internal pairs(8364,17465),
(8381,17463),(8398,17461),(8414,17459). Offset and jitter stages preserve them.
`SmartCropAndDrop` changes each to(6910,17456), before report generation.
Physical bounds are(0,12020,0,17456); final reported coordinates are axis-swapped
and scaled to(17455,6909). This identifies the operation creating the large
plateau, not the upstream cause of replay/Android divergence.

The stock boundary routine intersects the segment from the previous point
with the boundary, rather than independently clamping XY. If the previous
point lies exactly on that boundary and the next point lies beyond it, the
intersection remains the previous point. A small perpendicular-coordinate
discrepancy can consequently produce a much larger tangential discrepancy.
No evidence that Android itself misbehaved; user's inward re-entry worked.

Independent `pen_boundary_crop.py` plus private `reference_boundary_crop_hook.py`
implements this bounded intersection/drop decision, with signed32 arithmetic,
truncating division, startup/category gates and explicit caller-owned history.
8,000 synthetic differential cases pass against stock, including whole-object,
report, configuration and boundary-buffer comparisons for the replacement.
Directed coverage includes boundary projections; regression reproduces the
(8364,17465) from(6910,17456) plateau. CLI substitution
`--reference-boundary-crop` is explicit and mutually exclusive with other stages.
Full centre-edge substitution and host-loop tracking-feedback experiment running
at this checkpoint. Forward/backward prediction remain stock, not reconstructed.

Full substitution completed: `pen-centre-edge-boundary-crop-20261027-01.json`;
5,140 calls,240 coordinate changes,12 startup/category clears. Verifier confirms
all7,610 frames and counts unchanged. This validates the bounded replacement,
not replay parity with Android. Tracking-feedback experiment also leaves every
frame/count unchanged (`pen-centre-edge-tracking-feedback-20261027-01.json`).
Offline comparison of the saved pre-capture configuration against initialized
replay finds zero differing bytes across the41,088-byte configuration, and all
saved scalar algorithm controls match (heap-vector pointer excluded). Thus no
simple saved configuration/override mismatch explains the residual. Unsaved
runtime state, omitted host processing and numerical differences remain open.

Checkpoint:125 tests pass with private stock/libm oracles; Ruff F passes.
All trace, replay, decompiler and test jobs finished. No phone access, capture,
deployment, service restart or reboot during this batch.

### 2026-10-27 — first divergence is interior contact entry, not edge entry

Corrected the inference from coarse time bins: the first nonexact unique anchor
is36.590506104s, Android(13294,4636), replay(13282,4625), pressure5519. This is
well inside the right panel. Android contact had ended31.838455104s and resumes
at36.590506104s. Therefore boundary cropping amplifies a preceding discrepancy;
the original mismatch is not localized to an edge-only model.

`pen-centre-edge-entry-trace-20261027-01.json` traces36..38s and preserves all
7,610 frames/counts. Position calls use model0/method3 (134 history0,12 history1)
and include134 tip-offset visits. Near first mismatch filtering changes mode1
to2, with a nonzero offset-correction history. Crop leaves these interior
coordinates unchanged. Saved Android events expose only final output, not the
intermediate values needed to identify the first divergent stage.

Audited the ELF initializer list as another possible missing-state source.
Direct isolated probes of0x6024a8/0x62bd90 abort on unsupported libc++ string-copy
constructor imports. No initializer was skipped, stubbed to success or added to
the replay baseline; these failed probes do not exclude initialization effects.

Added independent `pen_model_features.py` and private bridge for0x672a00:
per-axis tip/ring directional moments, ring-gradient energy, periodic features,
coarse position and antenna indices. Preserves the three output slots owned by
other stages; explicit binary64 operation order, guarded shifts and NaN behavior.
6,000 synthetic stock comparisons pass initially. Both sides use the replay's
existing host sin/cos convention, not a claim of Bionic trig parity. The first
real replay failed closed because a conservative overlap guard rejected output
inside the auxiliary object; refined guard checks actual input spans instead.
Added synthetic auxiliary-contained output coverage. Retry and full suite pending.

Retry `pen-centre-edge-model-features-20261027-02.json` completes:4,878 calls,
2,439 per axis; shifts0=2,779,-1=1,988,+1=111. Stage verifier confirms all7,610
frames and processing counts unchanged. Failed first artifact is retained and
not counted as validation. Other shifts have synthetic-only evidence.

Checkpoint:128 tests pass with private oracles; Ruff F passes. All replay/test
jobs finished. Next investigation remains contact-entry state and upstream
position/offset behavior; no new user interaction is currently scheduled.

### 2026-10-27: trig audit and live intermediate-trace preparation

Private `pen-centre-edge-android-trig-20261027-01.json` replaces the replay's
double trig calls with pinned Android libm: 39,994 calls, 1,392 results differing
from host math, but all 7,610 output frames unchanged. This rules out those
differences for this recording, not every numerical or lifecycle difference.

Independent `pen_coarse_angles.py` reconstructs coarse tilt/azimuth construction
at 0x672c00 without learned coefficients. 6,000 synthetic oracle comparisons
pass. `pen-centre-edge-coarse-angles-20261027-01.json` substitutes 2,439 calls
with every output frame unchanged; the 80-degree cap has synthetic-only coverage.

Prepared `tools/touch-re/android-pen-stage-trace.sh` for three entry uprobes:
pre_filter (0x64b1a4), pre_offset (0x64a600), pre_jitter (0x64a090). Disabled
definitions passed on the stock kernel, then were removed; service PID 1157
remained unchanged. Existing wifi trace instance was untouched. Initial tracefs
printf writes failed with EINVAL; single-write echo controls passed. Thread
filter is written once with all current TIDs. Capture saves per-CPU overflow
statistics, thread lists and boot/service identities; validate them before use.
The script is uploaded but no trace was enabled and no new capture was started.
Runtime fetch readability (including tagged pointers), overhead and coverage
remain untested. Next: user-ready centre-only lift/re-contact recording paired
with intermediate tracing, to distinguish estimator versus filter divergence.

Checkpoint: 133 tests pass with private stock-library/libm oracles; Ruff F and
shell syntax checks pass. Cleanup independently confirmed: no uprobe definitions,
only the existing wifi instance, service still PID 1157. No jobs left running.

### 2026-10-30: first live pen-stage capture

User ready; confirmed awake and OneNote foreground, root and service PID1157.
Expanded snapshot `pen-config-before-stage-centre-20261030-01.json` succeeded
with unchanged config hash. Started paired recorder for60s and isolated stage
trace for50s, then prompted right-panel centre short strokes with two-second
lifts and no palm contact. Explicit stop prompt after stage trace completed.
No restart, reboot or input injection.

Private paired capture `duo2-stock-pen-stage-centre-20261030-01.jsonl` under
`artifacts/input-android-roundtrip-20261018`:4,905 HID reads,8,559 evdev events,
zero SYN_DROPPED. Trace directory under `artifacts/touch-re-work`:
`duo2-pen-stages-centre-20261030-01`,7,947 entries, all per-CPU overflow/drop
counters zero. Runtime fields are readable and show coordinate changes between
stages. No conclusion about replay divergence yet; correlation remains pending.
Both collectors exited normally; boot/service identity checks passed. Cleanup
confirmed no uprobes, only pre-existing wifi instance, service still1157.
User confirmation of normal drawing/accidental contacts remains pending.

User confirmed normal drawing and no known accidental contact. Offline replay
`pen-stage-centre-filter-20261030-01.json` completes4,705 reports/6,587 windows.
Trace covers116165..116169s. New `compare_pen_stages.py` matches stage,
counter/category/tick and a50ms timestamp bound, never selects by XY. Initial
strict counters match nothing: live report counter is replay+244 modulo256;
tick differs by18,568 or18,569. Explicit offsets and one-tick tolerance give
579 unique matches per stage with no ambiguous/unmatched entries in this range.
These offsets are recording-specific observations, not general ABI constants.
Comparison artifacts01(strict),02(offsets),03(offsets+tolerance) retained.

Exact XY/correction/mode triples:489/579 before position filter,489/579 before
offset,463/579 before jitter. First mismatch at116165736713289ns replay,
116165736464000ns live, category5: pre-filter live(7162,12316), replay(7150,12327);
correction live(15,-33), replay(12,-30). First two reports agree. Thus the first
observed divergence already exists upstream of RunPositionFilter; post-filter
or boundary cropping cannot be its sole origin. Matching remains diagnostic,
not proof of complete lifecycle parity; trace overhead is not ruled out.

`pen-stage-centre-position-20261030-01.json` adds offline position/digital traces
around entry, preserving every frame of the filter-trace replay. It visits
model0/method3 and tip-offset logic, but without live values at those earlier
stages cannot isolate the source yet. Next useful live instrumentation is
upstream position construction/interpolation, rather than another uninstrumented
edge capture. New comparison tests3/3 pass, Ruff F passes. No new device writes
or captures during this analysis, all replay jobs completed.

### 2026-10-30: upstream trace preparation

Extended offline filter tracing to RunInterpolation (0x5eae74) and interpolation
mode entry (0x5eba8c), using their verified report-pointer ABI. Replay
`pen-stage-centre-upstream-20261030-01.json` preserves every output frame.
First mismatched report(counter6/category5) already enters replay interpolation
at116165731610789ns with(7150,12327), correction(12,-30). It is emitted at the
next input window116165736713289ns unchanged before filtering. Thus in replay
this report is not newly synthesized by interpolation. We still lack live
interpolation-input values to establish whether Android differs at its input
or modifies the queued report; avoid attributing it solely to the estimator.

Prepared optional --probe-upstream/--capture-upstream modes in the Android
stage script, adding pre_interpolation and pre_smoothing(list head) to the
existing three per-report filter events. Uploaded as
`/data/local/tmp/duo2-pen-stage-trace-v2.sh`; disabled definitions accepted and
cleaned up, service1157 unchanged. No events enabled or recording started.
Next user-ready capture repeats centre strokes/lifts to compare the same
report before interpolation and before smoothing/filtering. Existing raw trace
and replay artifacts remain private and unchanged.

Checkpoint:136 tests pass with private oracles, Ruff F and shell syntax pass.
Independent cleanup check confirms no uprobes and only the existing wifi trace
instance; no jobs or captures running. Awaiting explicit user readiness.

### 2026-10-30: upstream centre capture completed

User ready; confirmed awake, OneNote foreground, rooted service1157. Expanded
snapshot `pen-config-before-upstream-centre-20261030-01.json` succeeded with
unchanged config hash. Paired60s capture and upstream50s trace started before
explicit centre-right short-stroke/two-second-lift prompt; explicit stop given
when trace completed. User behavior/accidental-contact confirmation pending.

Private `duo2-stock-pen-upstream-centre-20261030-01.jsonl` contains5,843 HID reads,
7,892 evdev events, zero SYN_DROPPED. Private trace directory
`duo2-pen-stages-upstream-centre-20261030-01` contains15,169 entries with zero
per-CPU overruns/dropped events. Interpolation and smoothing fields readable;
some smoothing calls have report=0 and must be excluded as null list heads,
not interpreted as real zero-valued coordinates. Boot/service checks passed;
cleanup independently confirmed no uprobes, only wifi instance, PID1157.
Recordings pulled, both collectors exited normally. No reboot/service restart.

User confirmed normal drawing/no accidental contact. Offline replay
`pen-upstream-centre-filter-20261030-01.json` completes5,625 reports/7,875 windows.
Comparison `pen-upstream-centre-comparison-20261030-01.json` aligns every traced
replay entry in116819..116822s:450 interpolation inputs,186 smoothing list heads,
432 per-report entries at each remaining stage. Explicit counter offset238,
tick offset41,506 with one-tick tolerance and16-bit wrapping. Observed tick
differences41,506/-24,030 differ by65,536; width is an explicit matching option,
not an assumption from the uprobe field's32-bit storage size. Null smoothing
list heads excluded. No XY-based selection; no ambiguous/unmatched entries.

First discrepancy is at interpolation INPUT,116819863870904ns replay versus
116819863904000ns live, report counter18/category2: Android(5666,12385),
replay(5678,12384), corrections(-10,-8) versus(-7,-8). Prior17 interpolation
inputs agree. At this same window queued counter15 then differs before
smoothing, consistent with propagation into interpolation history/output.
Exact input XY/correction/mode triples392/450; smoothing132/186;
position-filter316/432; offset316/432; jitter265/432. This localizes the earliest
observed disagreement upstream of interpolation, not solely final filtering or
clipping. It does not yet separate estimator inputs, model selection, correction
or host lifecycle. Next investigation should compare position-stage internals.
Comparator now tests null report exclusion and explicit16-bit tick wrap;
5 comparison tests pass, Ruff F passes. No new capture/device changes this turn.

### 2026-10-30: position-stage inputs prepared

Offline `pen-upstream-centre-position-20261030-01.json` localizes first differing
input to model0/method3/history0 with tip-offset active, following a history1
prediction. This is correlation, not proof of the cause. Added bounded
`stage_inputs` to position tracing; replay
`pen-upstream-centre-position-inputs-20261030-01.json` preserves every output
frame. At116819863870904ns position input counter31024, model0/method3/history0;
combination coarse/row3 pairs both(0.029499096446459816,-0.0045818175741430016).
Tip-offset inputs tilt590/azimuth32146,valid0,entry50,previous31023. These are
private internal values, not screen coordinates or user-facing angle units.

Optional --probe-position/--capture-position modes add three entry probes:
model selection0x67f750, combination0x66fa8c, offset0x66b8f0. Raw64-bit fields
preserve double bit patterns; captured row3 is selected only when method=3.
ABI offsets cross-checked against existing independent bridges. Uploaded script
v3, disabled definitions accepted then cleaned up; no live tracing enabled.
Existing wifi instance untouched and service remains1157. Comparator validates
the new event schemas separately rather than misreading them as report rows.
Next requested capture is again centre strokes/lifts; it should distinguish
selection/history, predicted/coarse positions, and tip-offset history inputs.

Validation:138-test full suite passes; subsequent position-schema parser test
passes in the6-test comparator suite. Ruff F and shell syntax pass. All offline
jobs finished; no capture running. Awaiting explicit user readiness.

### 2026-10-30: position centre capture completed

After user readiness, checked awake/OneNote/root, service1157, no existing
diagnostic probes. Expanded snapshot
`pen-config-before-position-centre-20261030-01.json` succeeded, config unchanged.
Started paired60s recorder and position50s trace, gave explicit centre-right
stroke/lift start and stop prompts. User behavior confirmation pending.

Private paired `duo2-stock-pen-position-centre-20261030-01.jsonl`:12,158 HID reads,
22,689 evdev events, zero SYN_DROPPED. Private directory
`duo2-pen-stages-position-centre-20261030-01`:44,650 entries, no per-CPU trace
overruns/drops. Both collectors exited normally, identities stable, cleanup
confirmed no uprobes and only wifi instance, service1157. Files pulled; no
service restart or reboot. Position event schema parses; detailed comparison
still pending, do not infer model coverage from successful registration alone.

User reports drawing felt normal (did not separately re-confirm absence of
finger contact in this reply). Offline `pen-position-centre-analysis-20261030-01.json`
completes11,945 reports/16,723 windows, traces117455..117457s. New diagnostic
`compare_position_inputs.py` pairs same-counter calls in order only when
multiplicity agrees and timestamps stay within50ms; never matches on values.
Model/combine pairing uses position object and immediate preceding model call.
Synthetic comparator tests cover equal/unequal multiplicity and missing model.

`pen-position-centre-input-comparison-20261030-01.json`:224 matched model entries
and224 matched combination entries all bit-exact;13 each unresolved (12 startup
model calls absent from live trace, plus one interval-boundary partial group).
Offset235 matched,210 exact,25 differing in angles/history; one boundary partial
group unresolved. Absence of early live calls is not proof of a branch change;
instrumentation coverage/startup remains a possible confounder.

Crucially, report comparison `pen-position-centre-report-comparison-20261030-01.json`
with counter+231, tick+36,045 modulo16-bit and1-tick tolerance matches all474
interpolation inputs exactly, all219 smoothing heads and450 filter inputs.
Only13/450 offset-entry and jitter-entry XY differ, first at117455309953422ns,
counter23: live(5049,12920),replay(5046,12920) before offset. Thus this opening
segment does NOT reproduce the preceding capture's upstream coordinate mismatch;
small angle/history differences alone cannot be blamed for it. Do not conflate
these distinct discrepancies. Later lift/re-contact window under examination.

Later replay `pen-position-centre-reentry-20261030-01.json` examines117462..117464s.
Input comparison:232 matched model and combination calls all exact;13 each
unresolved, again startup absence plus partial boundary group. Offset241 matched,
199 exact. Prior counter/tick offsets fail for this new contact segment;
observed counter+1,tick+44,783(mod65536),tolerance1 aligns all490 interpolation
inputs,227 smoothing heads,466 filter/offset/jitter entries. Retained failed
old-offset report-comparison01; corrected explicit segment-offset artifact02.
Do not apply one counter/time origin globally across contact resets.

Re-entry DOES reproduce upstream mismatch: first at117462179135867ns,
counter244/category3: live(7010,13633),replay(7015,13623), corrections(25,-20)
versus(27,-23).465/490 interpolation inputs exact;205/227 smoothing heads;
418/466 filter and offset entries;397/466 jitter entries. Repeated absence of
early live model calls followed by exact matched predictions is a startup/history
or instrumentation-coverage lead, not proven model arithmetic error. Next audit
should inspect position path gates/warmup and capture raw position outputs if
necessary. No new physical capture requested this turn.16 comparator tests and
Ruff F pass; both replay jobs finished, no device writes during analysis.

### 2026-10-30: model bypass gate audit

Static RunXgBoostLogic audit identifies several legitimate model-bypass gates:
source type, centroid/method selectors, and RingCorruption::ShouldForceCentroids.
The latter is exactly force!=0 OR recovery!=0; ring recovery is call-count/state
based, not a wall-clock warmup. Existing independently reconstructed RingHistory
models this, but live gate inputs have not yet been captured. Snapshot ring state
is(3.0,3.0,0,0,0), empty sentinel history with no forced recovery.

Explicit estimator-state seeding replay `pen-position-centre-seeded-20261030-01.json`
changes8 early frames(117455309953422..117455362979620ns) but leaves the later
re-entry comparisons entirely unchanged:465/490 exact interpolation inputs;
232 matched model/combination calls exact,13 unresolved;199/241 offset inputs
exact. This partial restore does not fix the re-entry discrepancy, and is not a
complete lifecycle restore. Both seeded comparison artifacts retained.

Prepared --probe-gates/--capture-gates in uploaded v4 script. Adds RunXgBoostLogic
entry selectors/source/ring state and ShouldForceCentroids entry state to the
existing position/report probes. ABI offsets verified against static code and
the existing ring-history bridge. Disabled definitions accepted and cleaned up;
service1157 and existing wifi trace instance unchanged. No capture enabled.
Offline position trace now records corresponding logic/gate inputs. Additional
gate sampling is needed to distinguish a real centroid fallback from absent
model-event coverage; do not infer the return value from a method visit alone.

Gate replay `pen-position-centre-gates-20261030-01.json` preserves every frame;
245 logic and245 force-centroid visits in the re-entry range. All captured force
and recovery fields are0 (remaining history242x0,2x39,1x38); hence the audited
predicate would be false at these replay visits. Android counterpart unknown.
141 full-suite tests pass, Ruff F/shell syntax pass. All jobs finished, awaiting
user readiness for the gate capture; no recording running.

### 2026-10-30: gate capture completed

After explicit readiness checked awake/OneNote/root, service1157; expanded
`pen-config-before-gates-centre-20261030-01.json` snapshot succeeded with
unchanged config hash. Paired60s and gate50s recording started before centre-right
stroke/lift prompt, explicit stop after trace completion. Behavior confirmation
pending. Private `duo2-stock-pen-gates-centre-20261030-01.jsonl`:7,094 HID reads,
13,635 evdev events,zero SYN_DROPPED. Private trace directory
`duo2-pen-stages-gates-centre-20261030-01`:24,288 entries,no per-CPU overruns/drops.
Parsed1,558 logic and1,558 ring-force entries,1,536 model/combination entries
each,1,505 offset entries. Detailed gate comparison pending, no causal conclusion.
Both collectors exited normally; boot/service checks passed, cleanup confirmed
no uprobes/only wifi instance/service1157. Files pulled; no restart or reboot.

### 2026-10-30: reset-lifecycle breakthrough

User reports normal drawing. Android gate trace shows force1 then recovery10..1
at two contact starts. Baseline `pen-gates-centre-analysis-20261030-01.json`
executes6,910 reports/9,674 windows but enters40-call history instead. Bounded
ring traces (`pen-gates-centre-ring-history-...`, `ring-writes-...`,
`ring-seeded-...`) reveal replay copies(0,0) as valid history; Android snapshot
has invalid sentinel(3,3). Seeding restores first-contact recovery, not later
re-entry. Constructor initializes sentinel correctly, then PenProcessing::Init
memset clears the position object (LR0x680ae4). PenPosition::Reset restores it;
manager ResetOnPenLift0x3617ec invokes the processing reset. Direct report replay
omits this surrounding lifecycle, retaining old history after lift.

Added opt-in `--diagnostic-lift-reset-gap-ms`, default disabled: call stock lift
reset before first pen report and after input gaps. All reset timestamps recorded;
parity verifier rejects diagnostic runs as baselines. This is not a faithful
Android scheduler or production policy. No device/library behavior patched.

`pen-gates-centre-lift-reset-20261030-01.json` uses500ms. In118221..118223s all
254 logic,243 model/combination,253 offset input samples match exactly, with no
unresolved multiplicity. All509 interpolation inputs,233 smoothing heads,489
each filter/offset/jitter entries also match exactly (counter+1,tick+3277 modulo
65536,tolerance1). Comparison artifacts:
`pen-gates-centre-lift-reset-{input,report}-comparison-20261030-01.json`.
Strong causal evidence for missing reset lifecycle in this window, not full
capture/library parity. Recorded reset times:118209177597041,118215151049382,
118221095943442,118230838353491,118238063091248ns.

Uploaded v5 gate trace adds host_lift_reset/position_reset probes. Disabled
definitions pass, no capture enabled. Next physical capture needs actual reset
timing before replacing the500ms hypothesis.142 tests pass; Ruff F/shell syntax
pass. No new capture in this analysis turn.

### 2026-10-30: reset-timing capture completed

After readiness, checked awake/OneNote/root/service1157 and clean probe state.
Expanded snapshot `pen-config-before-reset-centre-20261030-01.json` succeeded,
config unchanged. Started paired60s and v5 gate50s captures; explicitly prompted
centre-right short strokes separated by three seconds fully out of hover range.
Explicit stop when trace ended. User execution/behavior confirmation pending.
Private paired `duo2-stock-pen-reset-centre-20261030-01.jsonl`:4,042 HID reads,
6,588 evdev events,zero SYN_DROPPED. Private trace directory
`duo2-pen-stages-reset-centre-20261030-01`:15,800 entries,no per-CPU overruns/drops;
six host_lift_reset/position_reset entries combined. Timing analysis pending.
Both collectors exited normally, boot/service checks passed, independent cleanup
confirmed no uprobes/only wifi instance/service1157. Files pulled; no restart.

User clarification: drawing felt normal; each long pause had the pen completely
away from the device, but several strokes were drawn before each full departure
rather than one stroke per departure. Treat this as stroke groups separated by
out-of-range pauses. Do not equate individual stroke endings with hover exit or
assume exact three-second timing. This remains useful for reset-lifecycle timing;
no repeat is required solely because strokes were grouped.

### 2026-10-30: recorded firmware lift control restores replay lifecycle

Live host resets occur at119003885794000,119010100950000 and119017413267000ns,
while reports are still arriving, not after an idle timeout. Recorded HID0x07
control reports coincide with these resets. Stock UpdatePenProcessingPenLift
(0x33f10c) sets info+0xec9c = PenProcessInfo+0x1350; PenProcessingFlow consumes
that flag and calls ResetOnPenLift. Replay had skipped the entire0x07 family.

Added opt-in `--include-pen-control`: feed0x07 through the existing validated
section envelope and stock parser, then drain the normal ready windows. No
manually injected reset or guessed delay. Metadata records this option and
substitution parity checks reject differing control-report policies.
`pen-reset-centre-control-20261030-01.json` completes3,854 reports/5,394 windows
without failure. All four captured0x07 reports produce lift=1 windows. The traced
reset occurs at the corresponding recorded read timestamp119003885575331ns.

`pen-reset-centre-control-reentry-20261030-02.json` inspects119007..119010s.
All288 matched logic,277 model/combination and287 tip-offset inputs are exact;
one boundary sample per stage remains unresolved by the conservative pairing.
All578 interpolation,252 smoothing-head and538 each filter/offset/jitter samples
match Android exactly. Report alignment uses counter offset0, tick offset3277
mod65536, tolerance1; no coordinate-based matching. Comparisons are private
`pen-reset-centre-control-{input,report}-comparison-20261030-01.json`.
The earlier reentry-01 artifact inspected an inactive interval and is not parity
evidence. Later re-entries still need checking. This corrects replay lifecycle,
not a deployed Linux driver or a complete independent library.

Later validation `pen-reset-centre-control-later-20261030-01.json` also agrees:
119014..119018s has518 exact interpolation,210 smoothing-head,484 each
filter/offset/jitter samples;119021..119023510574000ns has342,155,321 respectively.
The full later comparison includes unmatched tail samples because live tracing
ends119023530574000ns; all matched samples are exact. Position comparison has
429 exact logic,349 exact model/combination,391 exact offset inputs, with64 per
stage unresolved at the truncated live boundary. Private later comparison names
use `pen-reset-centre-control-later-{input,report}-comparison-20261030-01.json`.

Older centre/edge capture replay with control reports completes7,615 reports,
10,659 windows (`pen-centre-edge-control-20261030-01.json`). Its pressure-anchor
comparison improves172→462 exactXY of1,445, but large edge residuals remain
(dy -1520..437). The35..40s bin is now155/155 exact;45..50s only26/393,
50..55s52/417. No claim of full edge parity. Recorded lift controls occur at
31.985,37.602,59.568,62.285,73.378 seconds from capture start. Thus the old centre
re-entry mismatch was lifecycle-related; remaining edge behavior needs live
intermediate tracing, not a coordinate-fit workaround.143 tests and Ruff F pass.

Next proposed physical capture: right-panel outer-edge approaches after a clear
out-of-range pause, with v5 gate/intermediate tracing. No capture started.
Read-only preflight confirms root, unchanged service1157/boot ID, no uprobes,
only the independent wifi trace instance, battery87% charging. User readiness
required; keep OneNote writable and avoid its upper dead strip and finger/palm
contact. Private binaries/models remain private; no device deployment or flash.

### 2026-10-30: outer-edge intermediate capture

After explicit readiness, confirmed awake/root/service1157 and clean diagnostic
trace state. Expanded snapshot `pen-config-before-control-edge-20261030-01.json`
has unchanged config hash. Started70s paired capture and60s v5 gate trace;
explicitly prompted upright right-panel centre→outer-right-edge→inward strokes,
with three-second out-of-range pauses and no palm/finger contact, below OneNote
toolbar. Explicit stop delivered after trace completed; execution confirmation
pending. Private capture `duo2-stock-pen-control-edge-20261030-01.jsonl` contains
11,478 HID reads,19,290 evdev events,zero SYN_DROPPED. Private trace directory
`duo2-pen-stages-control-edge-20261030-01` collected. Both collectors exited
normally; independent cleanup check confirms no uprobes, only wifi instance,
service still1157. No service restart or device deployment. Analysis pending.

User confirms drawing felt normal, with no accidental finger/palm contacts or
jumps reported. Boot ID and service PID are unchanged across tracing; all CPU
overrun/commit-overrun/dropped-event counters are zero. No repeat requested.

Offline replay with control reports completes11,264 reports/15,768 windows.
`pen-control-edge-analysis-20261030-01.json` inspects119857..119865s: all585
logic and799 model-entry argument samples agree. Combination inputs differ in262
of799 calls (coarse_y262, coarse_x107); one initial offset-history previous
counter differs, while319 other offset inputs agree. First prediction-value
difference is counter135518 at119859657581984ns, model4/method7 followed by
model2/method6; the preceding model0/method3 call agrees. The names coarse_x/y
describe combination arguments, which here already hold learned predictions;
matching model-entry metadata does NOT mean those predictions match.

`pen-control-edge-reentry-20261030-01.json` inspects119869..119874s after a
recorded lift reset: all594 matched logic,612 model-entry and541 offset inputs
agree, but33 combination calls differ. Therefore initial warm state alone is
not sufficient. Conservative boundary pairing leaves1 logic/3 model/combine
calls unresolved. Private comparisons use corresponding `input-comparison`
names. No model weights or live algorithm patched.

Prepared v6 optional `--probe-features` / `--capture-features`: two additional
combination-entry events snapshot the25 raw Entry unions per prediction axis,
at position+0xb90/+0xc58. They preserve missing-value bits and do not assume
every slot is used. Offline position tracing records the same arrays separately
from existing stage comparisons. Disabled definitions validate on Android;
cleanup independently confirms no uprobes, only wifi, service1157 unchanged.
Next capture requires explicit readiness; no new recorder is active. Purpose:
distinguish divergent model features from predictor dispatch/model differences.

Validation:144 tests pass; expanded position-trace emulator test separately
passes with raw64-bit feature patterns on both axes. Ruff F and shell syntax
checks pass. All replay/test jobs completed; awaiting readiness for v6 capture.

### 2026-10-30: edge prediction-feature capture

After explicit readiness, confirmed awake/root/service1157 and clean probes.
Expanded snapshot `pen-config-before-features-edge-20261030-01.json` succeeds
with unchanged config hash. Started70s paired capture and60s v6 feature trace;
explicit start instructions: right-panel centre→outer-right edge→inward,
upright pen, three-second fully-away pauses, no fingers/palm, below toolbar.
Explicit stop delivered after trace completion. User behavior confirmation
pending. Private `duo2-stock-pen-features-edge-20261030-01.jsonl` has12,040 HID
reads,22,164 evdev events,zero SYN_DROPPED; trace directory is
`duo2-pen-stages-features-edge-20261030-01`. Collectors exited normally; files
pulled. Independent cleanup confirms no uprobes, only wifi trace instance,
service1157 unchanged. No restart/deployment. Feature comparison pending.

User reports normal behavior. No stronger claim about individual contacts is
inferred. Both feature axes have3,982 snapshots; boot ID/PID unchanged, all
CPU overrun/drop counters zero. Offline replay
`pen-features-edge-reentry-20261030-01.json` completes11,818 reports/16,544 windows,
inspecting120545..120552s after the first recorded lift. New
`compare_prediction_features.py` pairs source-counter/model/method/axis with
equal multiplicity and50ms bound, never coordinate matching.1,988 feature rows
matched,2 unresolved at boundary. Raw differences include irrelevant high32 bits
when both Entry unions have the low32 missing tag0xffffffff; do not equate raw
equality with semantic feature parity. Position comparison has924 exact logic,
994 exact model-entry arguments,537 exact offset inputs;360 combination-value
differences. Private comparison filenames use `pen-features-edge-reentry-`
`{feature,input}-comparison-20261030-01.json`.

Important difference: active edge-model features23/24 have a substantial common
scale mismatch. At counter160755, Y23 is2910.9389430613155 live versus
3540.2008509118705 replay; Y24 is997.9238027537255 versus1213.6464435556293.
Ratios vary between~0.82225248 and~0.93569514 in this segment. Several other
active features differ only at rounding scale; the uncomputed opposite-axis
feature array also retains old live values versus zero-initialized replay.
These observations do not prove every differing slot affects output.

Static tracing: CalculateEdgeXgBoostFeatures calls NormalizeSignalByVoltage,
which scales by square(input+0x3f4 / config+0x128); final two edge features also
multiply PenHistoryDb gain ratios. Extended read-only snapshot controls with
PenHistoryDb+0x148,24bytes. `pen-config-gain-audit-20261030-01.json` shows six
gain floats agree with initialized replay except one single-precision ULP,
not the large scale discrepancy. This is a post-capture audit, not atomic state.
RecentPensDb saved average before capture is0.732714056968689. Narrow replay
`pen-features-edge-voltage-20261030-01.json` records input voltage0.7835991978645325
and reference0.800000011920929 for counters160755..160769. GetLastAveragePenVoltage
supplies this input; HandlePenVoltage updates an accumulated estimate after300
samples. A warm accumulator/lifecycle mismatch is plausible but unproven.

Prepared v7 adds read-only position_voltage entry probe (counter, voltage raw
float bits, reference raw float bits) to feature mode; replay records matching
voltage inputs. Disabled nested-pointer fetch definition accepted and cleaned
up, PID1157/no uprobes/only wifi confirmed. No enabled recording. Next user-ready
edge capture must measure actual live voltage rather than infer it from features.
146 full tests passed before the final voltage extension;19 comparison tests,
Ruff F and shell syntax pass afterward. No Linux deployment or production fix.

### 2026-10-30: direct voltage edge capture

After explicit readiness, confirmed awake/root/service1157 and clean probes.
Expanded snapshot `pen-config-before-voltage-edge-20261030-01.json` succeeds
with unchanged config hash. Started70s paired capture and60s v7 feature/voltage
trace, then explicitly prompted right-panel centre→outer-right-edge→inward
strokes with three-second fully-away pauses, upright pen and no palm/fingers,
below OneNote toolbar. Explicit stop delivered after trace completion; user
behavior confirmation pending. Private capture
`duo2-stock-pen-voltage-edge-20261030-01.jsonl`:13,458 HID reads,24,837 evdev
events,zero SYN_DROPPED. Trace directory:
`duo2-pen-stages-voltage-edge-20261030-01`. Both collectors exited normally;
files pulled. Independent cleanup confirms no uprobes, only wifi instance,
service1157 unchanged. No service restart or deployment. Comparison pending.

User confirms drawing felt normal. Trace has1,364 voltage entries and3,992
feature entries per axis; no CPU overrun/drop, unchanged boot ID/PID. Offline
`pen-voltage-edge-analysis-20261030-01.json` completes13,232 reports/18,522
windows. Direct source-counter pairing confirms voltage divergence: counter
190490 and subsequent reports use0.7661452293395996 live versus
0.9028869271278381 replay. Capture-time stored average is0.7696688175201416.

Static HandlePenVoltage analysis finds a long-running EWMA accumulator: update
sum=alpha*sum+sample; after300 samples publish(1-alpha)*sum to RecentPensDb.
ResetState on lift does not clear it, but pen-ID changes reset it. Scoped
post-capture read-only audit `pen-config-voltage-state-audit-20261030-01.json`
reads manager+0x530+0xcb8+0x5c (28 scalar bytes), showing51,596 accumulated
samples and alpha0.9985724687576294. This supports warm initialization as a
hypothesis; audit is not exact pre-capture state.

Added opt-in `--diagnostic-voltage-warm-start`, requiring processing and a
pre-capture recent-pen snapshot. After the first matching pen-ID check, infer
sum=saved_average/(1-alpha), mark count300 and restore last average, once only.
Explicitly approximate diagnostic state, not production lifecycle behavior.
Metadata records application count; stage-parity verifier rejects these runs.
Experiment `pen-voltage-edge-warm-20261030-01.json` pending. No device library
patch, restart or active capture. New snapshot control includes narrow voltage
averaging state for prospective exact-state work.

The initial warm experiment01 was a no-op (applications=0): neither the standalone
pen-ID check nor voltage-update leaf entry is reached by this active path.
Do not interpret it as evidence against the hypothesis. Bounded identity probes
01/02 confirm these hooks were unused. Revised diagnostic checks the embedded
postprocessor in the normal replay window loop before processing, applying once
after its pen ID matches the snapshot. Identity probe03 confirms applications=1.

`pen-voltage-edge-warm-20261030-02.json` completes with one application. All317
traced voltage samples in the inspected segment now agree bit-for-bit. All2,660
unique pressure/time coordinate anchors agree exactly (baseline1,837/2,660),
without spatial fitting or parameter tuning. Combination inputs improve641→872
exact of958; remaining differences may include unused opposite-axis predictions.
All798 matched logic,958 model-entry,480 offset inputs agree. This is strong
causal evidence for warm voltage averaging state, not full stream/library parity:
anchors exclude ambiguous pressure/hover samples, and the accumulator was
inferred rather than captured exactly. The diagnostic remains opt-in and barred
from stage-parity baselines. Older centre/edge capture cross-validation running.

Independent `pen_voltage_average.py` reconstructs scalar EWMA updates, float32
rounding,300-sample publication threshold and gates.1,000 synthetic cases match
the stock scalar routine exactly. It does not implement pen identity/lifecycle,
signal-derived voltage estimation or persistence. No stock model weights added
to source. No phone behavior modified.

Cross-validation completes: `pen-centre-edge-warm-20261030-01.json` with its own
pre-capture saved average0.7178995013237, one application, has all1,445 pressure/
time anchors exactXY (previously462 with control reports alone,172 without).
Private comparison `pen-centre-edge-warm-comparison-20261030-01.json`. Thus the
large observed outer-edge residuals in that recording disappear without fitting
coordinates. Together with2,660/2,660 in the direct-voltage recording, this
supports two replay omissions: firmware lift controls and warm EWMA state.
No repeat physical capture needed solely for this localization.

Remaining caveats: warm-state inference is diagnostic, not exact state restore;
full projected output count in the voltage capture is8,218 versus8,217 Android
(baseline8,182), so full sequence equivalence remains unproved. Opposite-axis
stale features can still differ without changing the active output. Learned
model replacement and complete lifecycle are unfinished. Next use the new
prospective scalar snapshot to validate exact warm-state initialization and
continue independent algorithm reconstruction. All replay jobs finished;151
tests pass and Ruff F passes. No active device capture or Linux deployment.

### 2026-10-30: exact captured voltage fixture and sequence audit

Added `pen_voltage_fixture.py` and opt-in `--voltage-state-snapshot`. Validates
pinned library/config, scalar layout, active pen identity, matching stored/live
recent-pen bytes, finite bounded state and identical averaging parameters.
CLI requires processing, matching recent-pen seed, a pre-capture timestamp, and
excludes inferred warm-start. After identity matches, copies only accumulator,
actual sample count and last average once. Does not transplant clock-relative
fields, pointers or identity state. Metadata includes snapshot SHA/application
count; substitution verifier requires identical applied fixture on both sides.
This remains a partial runtime fixture, not complete Android lifecycle parity.
Synthetic mutation/identity tests pass; pinned stock initialization accepts the
existing audit's parameters and correctly waits for matching pen identity.
No existing capture has the exact averaging-state snapshot taken beforehand:
prospective physical validation is required, not a post-capture retrofit.

Audited residual projected counts in the voltage recording. Android emits one
consecutive identical XY/pressure/tool tuple (other event fields may differ),
which the old one-sided projection retained only on Android. New explicit
`symmetric_projection_comparison` applies the same fixed duplicate-removal rule
independently to both streams; no alignment search or coordinate-based trimming.
All8,216 shared tuples match in order. Replay has two extra tuples at
121448779274920ns; last Android sample is121448772603000ns, and recording ends
121448779332680ns, consistent with final HID having arrived before its evdev
outputs were collected. This does not prove complete event/lift/tilt equivalence.
Private artifact `pen-voltage-edge-warm-projection-20261030-01.json` records both
old and symmetric projections.154 full tests pass before the final projection
test addition;9 comparison tests and Ruff F pass afterward. No active capture.
Next: user-ready short right-edge capture with exact pre-capture voltage state.

### 2026-10-30: prospective exact-voltage-state capture

After explicit readiness, confirmed awake/root/service1157 and clean probes.
Expanded `pen-config-before-exact-voltage-edge-20261030-01.json` includes exact
voltage averaging scalars; fixture validation succeeds, captured count51,596,
config hash unchanged. Started70s paired and60s v7 feature/voltage collectors.
Explicit start: right-panel centre→outer-right-edge→inward strokes, upright pen,
three-second fully-away pauses, fingers/palm away, below toolbar. Explicit stop
after trace completion. User behavior confirmation pending.
Private `duo2-stock-pen-exact-voltage-edge-20261030-01.jsonl`:13,094 HID reads,
23,446 evdev events,zero SYN_DROPPED. Trace directory:
`duo2-pen-stages-exact-voltage-edge-20261030-01`. Both collectors exited normally;
files pulled. Independent cleanup confirms no uprobes, only wifi instance,
service1157 unchanged. No restart/deployment; prospective replay pending.

### 2026-10-30: exact-state replay and independent voltage normalization

User confirmed normal drawing. Initial strokes had shorter pauses; later strokes
used the requested three seconds. Do not discard or relabel the early strokes:
replay uses recorded firmware lift reports, not the requested timing.

`pen-exact-voltage-edge-analysis-20261030-01.json` finishes all18,036 processing
windows, with the captured voltage fixture applied exactly once. In the inspected
122493–122499s segment,223/223 counter/time-matched voltage/reference pairs are
bit-exact. Position model entries847/847, logic729/729 and offset503/503 match;
combine inputs781/847 match. Raw feature snapshots805/1694 match completely;
many differences are missing-tag payloads, not active feature values. Some active
features2/3 differ by tiny floating-point amounts; Android libm audit pending.

Full capture coordinate comparison has1,444/1,503 exact unique pressure/time
anchors,1,466 within one unit; residual extrema dx[-11,8],dy[-2,11]. Symmetric
projected streams are NOT identical (8039 vs8040 changes, first mismatch45).
Unlike the earlier diagnostic warm-start result, this prospective exact-state
capture must not be described as complete coordinate parity.

Independent `pen_voltage_normalization.py` reconstructs float32 voltage ratio
and squared scale, followed by double-precision multiplication of unsigned
tip/ring powers. It passes1,000 pinned stock-oracle cases. The opt-in replay
substitution executes1,555 times and leaves all12,884 recorded frames and all
processing counts identical to the matched stock replay. Artifact:
`pen-exact-voltage-edge-reference-normalization-20261030-01.json`.
Verifier now recognizes this stage and tests every registered substitution stage.
157 full tests pass; expanded verifier tests8/8 and Ruff F pass. This validates
one bounded stage, not learned predictors or the complete Android library.
No phone changes or new interaction needed for these offline checks.

Android libm follow-up (`pen-exact-voltage-edge-stock-math-20261030-01.json`):
running pinned trig and pow removes the tiny feature2/3 differences but leaves
every recorded frame unchanged. Remaining non-missing feature differences are
198 x-axis snapshots:66 each for model/method0/3,4/7,2/6, slots8–24. Android has
nonzero values while replay has zeros. All66 combine mismatches are coarse_x.
This is a narrower state/feature-population lead, not a math-library explanation.
Static inspection of `PerformXgBoostPrediction` shows these slots are copied
from auxiliary+0xca0..0xd20 when auxiliary mode+0xe4c is6/7, then the selected
predictor is invoked. Their stale-looking values must therefore not be dismissed
as unused without checking the predictor's branches. Next: trace provenance of
that auxiliary feature range and verify which fields each predictor consumes.

### 2026-10-30: extended feature cache provenance and predictor sensitivity

Added read-only replay trace of extended auxiliary features and the edge-update
antenna gates. Both provenance replays finish with frame records unchanged.
At counter229551, x antenna13 has bounds0..29 and method6, so x edge ratios are
not refreshed; y antenna39 has bounds21..41. Across the inspected window the
x antennas are13/14, never at the outer update boundary.

`probe_prediction_feature_influence.py` runs each registered stock predictor on
time/counter/axis-matched live and replay features, then changes only slots8–24.
At the first and last discrepant counters229551/229662, model4/method7/vendor16
x predictions reproduce the respective observed coarse_x bits exactly. Replacing
only those extended slots reproduces the live result. Memory-read tracing shows
the predictor consumes extended slots. Models0/2 are unaffected in these tests.
This is a causal isolated-stage test, not an independent predictor implementation
or proof of full stream parity. Private results:
`pen-extended-feature-influence-20261030-01.json` and
`pen-extended-feature-influence-last-20261030-01.json`.

Auxiliary data itself is stack-local and zeroed, not a persistent uninitialized
stack artifact: `CreateLsLogicAuxiliaryData` copies0x410 bytes from
position+0x2d0 to auxiliary+0x9a0; `StoreLsLogicAuxiliaryData` saves that range
back on its accepted path. The extended x/y features therefore reside at
position+0x5d0/+0x658,17 doubles each. The existing estimator snapshot omitted
these ranges. Stock `PenPosition::Reset` preserves them (synthetic oracle test).

Added explicit `--include-edge-feature-state` snapshot option and replay
`--position-state-group edge_features`, copying only those272 scalar bytes.
They are separate from the old estimator subset; older snapshots fail closed.
Read-only device audit `pen-config-edge-cache-audit-20261030-01.json` succeeds,
and its current x cache matches the recorded live extended x values exactly.
This later snapshot must NOT be represented as pre-capture state for the old
recording. Next validation needs a fresh pre-capture snapshot and matched replay,
including the voltage state and actual firmware lift events. No production
patch, service restart, reboot, or active tracing. Three new fixture tests pass,
including exact write spans and retention through stock lift reset.

### 2026-10-30: prospective edge-cache capture completed

User explicitly ready. Boot ID df2699ff-7645-4276-9fa4-5b280f9c55ff,
service1157/root unchanged. Saved fresh full requested scalar snapshot
`pen-config-before-edge-cache-20261030-01.json`, including edge cache and voltage,
before enabling collectors. Paired capture70s and stage trace60s; initial direct
script execution lacked execute permission, so invoked the same v7 file with
`sh` successfully before giving the explicit start instruction. Paired collector
was already running, so retain its real timing rather than assuming identical
collector boundaries.

Requested right-panel centre→outer-right-edge→inward strokes, fairly upright,
three-second fully-away pauses, below toolbar, no finger/palm contact. Explicit
stop after completion. User behavior confirmation pending. Private paired file
`duo2-stock-pen-edge-cache-20261030-01.jsonl`:9,760 HID reads,17,426 evdev events,
zero SYN_DROPPED. Stage directory `duo2-pen-stages-edge-cache-20261030-01` has zero
overruns/dropped events on every CPU. Files pulled; cleanup independently verified
no uprobes, only wifi trace instance, unchanged boot ID/service1157. No active
capture or service restart. Next: paired replays with/without the prospective
edge-cache fixture, retaining the exact voltage seed and recorded lift events.

User subsequently confirmed drawing was normal. Accidental finger/palm contact
was not separately confirmed or denied; do not infer its absence from that reply.

### 2026-10-30: prospective replay matches after narrow ring-history restoration

Completed baseline and edge-cache-seeded replays of the new capture with its own
exact voltage state and recorded0x07 lift reports. Both finish13,374 windows;
their recorded frames are identical. Both have1,479/1,572 exact coordinate
anchors. All93 differing anchors occur in seconds123794–123795, at startup.
After the first observed host-lift reset at123802313786000ns, the fixed symmetric
XY/pressure/tool projection matches all4,076 changes in order. This recording
does not demonstrate an output improvement from the extended edge-cache seed;
do not conflate it with the earlier isolated predictor sensitivity proof.

Seeded startup-stage inspection matches1,282/1,282 paired predictor/combination
inputs (46 unmatched boundary/multiplicity cases excluded). It exposes differing
ring-recovery counters and downstream tip-offset history. Seeding the old `all`
tip-state subset changes no frames. Seeding the estimator subset makes all1,572
anchors exact and the complete symmetric projection6,034/6,034 exact, no tails.

Added explicit `--position-state-group ring_history` to isolate the25-byte
RingCorruption state at position+0x30. It produces exactly the same recorded
frames as the broader estimator seed. Capture-time state was(3.0,3.0,0,0,0);
replay initialization leaves(0.0,0.0,0,0,0). The3.0 pair is the already-reversed
invalid-history sentinel, whereas zero is considered usable history. This
accounts for replay entering a40-call stale-history path at startup. No guessed
reset, coordinate fit, or post-capture snapshot was used. Do not change global
initialization blindly: this is a running-service capture, not a cold-start
Android lifecycle test.

Private artifacts: `pen-edge-cache-{baseline,seeded,tip-state,estimator-state,
ring-history}-20261030-01.json` and corresponding comparison files; detailed
startup trace `pen-edge-cache-seeded-inspect-20261030-01.json`.
Fixture tests verify ring-only restoration changes exactly25 bytes and leaves
the surrounding object untouched. The6,034 match is a fixed duplicate-collapsed
XY/pressure/tool projection, NOT complete evdev/tilt/tracking or open-source
library parity. No device deployment; no active capture. Next implementation
work can proceed offline with these lifecycle/state distinctions recorded.

Validation after the ring-only fixture change:160 full tests pass with the
pinned private stock library/libm; Ruff F passes.

### 2026-10-30: independent extended edge-ratio arithmetic

Implemented `pen_edge_ratios.py`: the17 cached features computed from two
selected tip powers, three opposite-axis tip powers, three ring powers, a
selected farther ring power, and the already-converted gain. Square roots,
division order, and binary64 summation order match the pinned arithmetic block.
This contains no learned model weights. Antenna selection, cache persistence,
edge-position conversion, and predictor dispatch remain separate work.

`test_pen_edge_ratios.py` compares2,000 synthetic inputs against stock block
0x673028..0x673148, including zero powers and zero denominators. The private
replacement bridge skips that block, writes the17 features, and preserves its
live ratio/branch-flag results for subsequent code. Tests cover both output
indices96/113, entire auxiliary-buffer writes, D0, and NZCV. FPSR exception
flags are deliberately outside this bridge's modeled contract; do not claim
arbitrary machine-state equivalence.

Two complete replay substitutions pass the matched-stage verifier:
- `pen-edge-cache-reference-edge-ratios-20261030-01.json`:1,220 calls,
  9,554 identical frame records against the ring-history-corrected baseline.
- `pen-exact-voltage-reference-edge-ratios-20261030-01.json`:1,495 calls,
  12,884 identical frame records against that capture's existing baseline.

Both have zero nonfinite feature outputs and unchanged processing counts.
The second comparison proves replacement-stage equivalence, not elimination of
that older recording's independently documented warm-state/live discrepancies.
No physical capture, phone mutation, or Linux deployment in this work.

Validation:162 full tests pass with pinned private stock oracles; Ruff F passes.

### 2026-10-30: edge refresh gate and edge-position conversion

Reconstructed `CalcEdgePositionInAnt` (0x67e934) in `pen_edge_position.py` plus
a private ABI adapter. Selection distinguishes lower/upper and boundary/adjacent
antenna mappings, then vendor-specific versus generic coefficient tables. If
both flags are set, lower wins mapping selection but upper still supplies the
negative direction. With neither flag set, stock returns zero. Arithmetic uses
float32 slope/intercept promoted to binary64, separate multiply/add, correction
clamped to ±float32(0.6), then signed correction plus the antenna index. The
independent code accepts coefficient data; it does not embed private calibration
tables or learned weights. Tests compare4,000 full stock-leaf calls/replacements,
both axes, four vendor slots, generic selection, both/neither flags, clipping,
and unchanged position-object memory.

`pen_edge_gate.py` reconstructs the already-resolved antenna refresh predicate:
method6/7 and an antenna at either boundary or its immediate inner neighbor.
The private adapter replaces0x672e80..0x672ecc's decision without changing the
external bounds-resolution logic.4,000 stock-block comparisons cover both axes,
degenerate/boundary ranges and unsupported methods. This is NOT all antenna
selection: panel-region resolution and exact raw-signal index construction are
still stock in full replay.

First full position-conversion substitution completes283 calls and preserves
all9,554 recorded frames against the state-corrected baseline. Further full
replay and regression results follow below. No phone mutation or new capture.

Full replay results:

- `pen-edge-cache-reference-edge-gate-20261030-01.json`:2,590 decisions,
  1,220 refreshes/1,370 skips, all9,554 frame records unchanged.
- `pen-edge-cache-reference-edge-position-20261030-01.json`:283 conversions,
  all9,554 frame records unchanged.
- `pen-exact-voltage-reference-edge-position-20261030-01.json`:351 conversions,
  all12,884 frame records unchanged.

All pass the matched-stage verifier with unchanged processing counts. Captured
conversion calls use vendor-specific coefficients, so generic/both/neither cases
are supported here by synthetic tests, not claims of observed device coverage.
Next offline work: physical-region/antenna sample selection feeding the edge
ratios, then composition of the independently verified stages. Learned predictor
replacement and complete Android lifecycle/event semantics remain unfinished.

Validation:166 full tests pass with pinned private stock library/libm; Ruff F passes.

### 2026-10-30: antenna-region lookup and composed edge replay

Added `pen_antenna_region.py`: independent axis/count/table lookup with the
stock out-of-range sentinel 255. Topology remains caller-provided data, not
embedded private tables. The private adapter replaces the pinned leaf at
0x68633c. Tests cover 2,000 randomized stock-oracle calls across both axes,
empty/full tables and out-of-range antennas. Full replay performs 64,211
substitutions and preserves all 9,554 frame records against the ring-history
corrected baseline (`pen-edge-cache-reference-antenna-region-20261030-01.json`).
This lookup is not the complete edge bounds or raw-signal index construction.

Added an explicit four-stage composition: voltage normalization, resolved edge
refresh gating, extended ratios, and edge-position conversion. On the same
recording it performs respectively 1,295, 2,590, 1,220 and 283 calls (5,388
total), preserving all 9,554 frames and processing counts. Artifact:
`pen-edge-cache-reference-edge-pipeline-20261030-01.json`. The verifier requires
all four components to execute and checks that their counts sum to the total;
an installed but unused component cannot qualify as composed validation.

These are bounded substitutions into the stock replay, not complete middleware
parity or an independent learned predictor. No phone changes or new physical
capture were needed. Raw antenna sample selection remains a next offline task.

The second recording also passes composed substitution:
`pen-exact-voltage-reference-edge-pipeline-20261030-01.json`, 6,511 calls
(1,555 normalization, 3,110 gating, 1,495 ratios, 351 conversion) and all 12,884
frames unchanged against its matched stock baseline. Combined: 11,899 calls
and 22,438 unchanged frame records. This does not resolve that older recording's
documented live-vs-replay state differences; it validates substitution parity.
All 169 regression tests pass with pinned private stock library/libm; Ruff F
passes. No capture is active.

### 2026-10-30: raw edge sample-index reconstruction

`pen_edge_samples.py` reconstructs the sample indices selected by the arithmetic
in 0x672f28..0x673028 after physical bounds/window selection. It returns two
same-axis tip indices, three opposite-axis tip indices, three adjacent ring
indices and a farther ring index, plus lower/upper flags and the saved byte
offset. Signed-byte conversions and unsigned-byte wrapping are retained; the
function does not silently clamp invalid indices or construct the source windows.

2,000 synthetic comparisons against the stock instruction block exercise both
axes, lower/upper boundaries and inner neighbors, varying tip window centers
and both ring-offset branches. Distinctly labelled signal buffers verify the
actual loaded doubles rather than only inferred register indices. The first
audit-enabled test run exposed a harness issue: stopping at the audit hook's
address prevented its dispatch. The test now dispatches the audit then stops
without executing the next stock instruction.

`--audit-edge-samples` adds a read-only entry/exit comparison in full replay:
it independently predicts the source reads and checks their raw bits, flags,
saved offset and far-ring address against stock. It executes all original stock
instructions; this is NOT a replacement-stage parity test.

- `pen-edge-cache-sample-audit-20261030-01.json`: 1,220 exact selections,
  all 9,554 frames and all pre-existing baseline fields unchanged.
- `pen-exact-voltage-sample-audit-20261030-01.json`: 1,495 exact selections,
  all 12,884 frames and processing counts unchanged. Optional position/filter
  tracing present in the older baseline was not requested for this run.

All recorded selections in these two captures are axis 1 / upper-edge branch.
Do not claim recorded coverage of axis 0 or the lower-edge path: those currently
have synthetic coverage only. Next: integrate an independent selection bridge
with explicit live-register contracts, then combine with the verified edge
arithmetic. Physical window construction and predictor replacement remain stock.
No device changes or physical capture; private signal/topology data stay local.

Validation after the harness correction: all 171 regression tests pass with
the pinned private library/libm; Ruff F passes.

### 2026-10-30: independent sample-selection substitution

`reference_edge_samples_hook.py` now replaces 0x672f28..0x673028, rather than
merely observing stock instructions. It supplies the selected raw doubles,
gain conversion, saved byte offset, edge flags, full W8 offset, feature index
and far-ring pointer/index. The live-out contract was checked against the
following ratio and position-conversion instructions. Dead scratch registers
and FPSR exception side effects are not modeled. Topology, resolved physical
bounds and construction of input windows remain stock.

Both stock and replacement paths pass the 2,000-case selection harness, now
including three vendor gain slots and the default gain. The optional audit
cannot be combined with the replacement in the replay CLI: these are separate
tests, not a hook-order-dependent claim of observing skipped instructions.

Full-recording substitution checks pass:

- `pen-exact-voltage-reference-edge-samples-20261030-01.json`: 1,495 sample
  selections, all 12,884 frames unchanged.
- `pen-edge-cache-reference-edge-sampling-pipeline-20261030-01.json`: five-stage
  composition, 6,608 calls including 1,220 sample selections; all 9,554 frames
  unchanged. The existing four-stage option is retained separately so historical
  artifacts keep their original meaning. The verifier checks all five stages
  actually execute and their counts sum correctly.

All 172 regression tests pass with pinned private stock library/libm; Ruff F
passes. Device read-only checks confirm the same boot ID, service PID 1157 and
root access. No diagnostic probes are active; the unrelated wifi trace instance
is untouched. Checking the older perimeter recording for missing branch coverage
before requesting additional physical input.

Older perimeter coverage check (`pen-perimeter-sample-audit-20261030-01.json`)
ends intentionally at the 20,000-report limit, not end of capture: 7,278 exact
read-only selections, axes 0/1 = 2,017/5,261, lower/upper = 2,786/4,492. This
expands real-recording branch coverage beyond the two right-edge captures.
It is not a full-recording substitution or live-Android parity result. A full
five-stage replacement replay uses the historical perimeter baseline's original
recent-pen seed, 64 MiB heap, 50,000 limit and control-report policy for a fair
comparison. The older pre-capture snapshot lacks the subsequently added exact
voltage/ring/cache state, so full end-to-end Android equivalence still requires
a new prospective multi-edge capture with those fields.

Full perimeter five-stage substitution now passes the matched verifier:
`pen-perimeter-reference-edge-sampling-pipeline-20261030-01.json`, all 41,860
frames and 58,604 processing windows unchanged. Component calls: normalization
14,280; gate 28,560; ratios 14,825; conversion 5,375; selection 14,825 (77,865
total). Selection axes 0/1 = 3,501/11,324; lower/upper = 6,364/8,461. This is
real-recording coverage of both axes and both edge directions, not solely the
earlier upper-edge path. Generic coefficients remain unobserved here.

Next user interaction: fresh prospective multi-edge recording, with current
voltage, estimator/ring and extended-cache snapshot taken immediately beforehand.
Reason: older perimeter recordings validate replacement-vs-stock replay but lack
the later complete partial-state fixture for checking actual Android output.
Ask for OneNote open on a blank page and pen away; wait for ready before snapshot
and collectors, then explicitly instruct start/stop. Keep drawing below toolbar;
do not demand tracing the inaccessible hinge or offscreen edge. No collector is
active now. Read-only recorder probe passes, no active contacts, and phone v7
stage script SHA matches the host script; no service/device restart performed.

### 2026-10-30: prospective multi-edge capture

User explicitly ready. Saved `pen-config-before-multiedge-20261030-01.json`
with recent pen, tip state, estimator/ring state, extended edge cache and voltage
fields before collectors started. Configuration hash unchanged. Boot ID remains
df2699ff-7645-4276-9fa4-5b280f9c55ff and service PID 1157, root available.

Started paired recorder for 90 seconds and v7 feature trace for 80 seconds.
After both reported readiness, explicitly prompted left-panel accessible-edge
strokes for approximately 30 seconds, then right-panel strokes for approximately
30 seconds, then stop/pen completely away. Requested upright pen, no palm contact,
three-second fully-away pauses and staying below the OneNote toolbar/inside the
usable edge. Prompt timing and physical execution are not exact ground truth;
subjective behavior/accidental-contact confirmation remains pending.

Pulled `duo2-stock-pen-multiedge-20261030-01.jsonl` to the private roundtrip
artifact directory and `duo2-pen-stages-multiedge-20261030-01` to touch-re-work.
Recorder reports 18,029 HID reads, 33,513 evdev events, zero SYN_DROPPED.
All eight CPU trace buffers report zero overruns/commit overruns/dropped events.
Both collectors exit successfully. Trace directory temporarily made readable for
ADB pull, then restored to no group/other permissions. Independent cleanup check:
no uprobes, only unrelated wifi trace instance, same boot ID and service PID.
No recording remains active. Replay and full comparison are next; do not claim
matching Android output before analyzing this capture.

User confirms drawing felt normal. Coverage limitations: insufficient time for
the top edge of the left panel, and Android's navigation bar prevents drawing
at the bottom edge on both panels. Do not count these areas as exercised or
interpret missing strokes there as digitizer/library rejection. Accidental
finger/palm contact was not separately answered. Analyze the usable captured
strokes first; no repeat requested yet.

Prospective multi-edge replay results:

- `pen-multiedge-stock-ring-history-20261030-01.json`: exact captured voltage
  seed plus narrow ring-history seed, recorded lift controls, pinned Android
  libm; 17,767 frames / 24,873 processing windows. Read-only sample audit matches
  5,454 selections (axes 0/1: 2,182/3,272; lower/upper: 1,597/3,857).
- `pen-multiedge-reference-edge-sampling-pipeline-20261030-01.json`: all 17,767
  frames and processing counts unchanged, 29,393 executed component calls;
  matched-stage verifier passes.
- `pen-multiedge-comparison-20261030-01.json`: all 4,203 unique pressure/time
  anchors have exact XY, all 10,323 fixed symmetric projected XY/pressure/tool
  changes match, no unmatched tails. Raw replay sample count 11,662 includes
  unchanged outputs; Android exposes 10,323 samples. No spatial fit used.

Timing is not exact (projected timestamp deltas approximately -7.21 to +16.30
ms). Projection excludes tracking IDs, lift semantics and tilt; no side-button
edges occurred. This is not full evdev or complete middleware equivalence and
does not cover the app-obscured bottom edges or incomplete left top-edge run.
The optional prediction-feature comparison was not performed: this replay did
not enable position tracing (the comparison tool rejects the absent trace).
Detailed live stage trace remains available for later analysis if required.
No repeat or further device intervention needed for this validation milestone.

### 2026-10-30: post-gate physical edge bounds

Added independent `pen_edge_bounds.py` and pinned adapter replacing
0x672ecc..0x672f28 (or the invalid-region continuation at 0x6733f4). Default
axis bounds are retained unless axis=1, mode=1, antenna exceeds the default
upper bound and region count is at least two. Only then is antenna-to-region
lookup used; 255 exits as invalid, otherwise the region's byte bounds are read.
Lookup is lazy and private calibration/topology remains caller-supplied data.
This is the post-refresh-gate resolution, not the earlier similar gate-input
resolution, and not source-window construction.

Stock and replacement each pass the same 2,000 randomized synthetic cases,
including equality, single-region modes, invalid mapping and region-zero aliasing.
`pen-multiedge-reference-edge-bounds-20261030-01.json` passes the matched-stage
verifier with 5,454 calls, 1,428 region lookups and all 17,767 frames unchanged.
No invalid regions occur in this capture: their coverage is synthetic only.
All 175 tests and Ruff F pass. No phone changes, capture or interaction needed.

### 2026-10-30: earlier bounds and upstream DFT helpers

The independent bounds adapter now also supports 0x672e18..0x672e80. Unlike
the later check, invalid mapping continues at 0x673170; do not merge the two
control-flow contracts. Both stock/replacement pass 2,000 cases per entry.
`pen-multiedge-reference-edge-pre-bounds-20261030-01.json` preserves all 17,767
frames over 10,640 calls / 1,933 region lookups; no invalid live mappings.

Traced power provenance: FindPosition copies input+0x35c/+0x3a4 into
position+0x1f8/+0x1b0; auxiliary preparation copies these to aux+0x7d0/+0x818.
The edge-stage call at 0xc2b570 resolves to the already-reconstructed voltage
normalizer. Upstream CalculateSquaredMags calls CalculateMagAroundCentralAntenna
(0x686374), which creates measured/model-facing power windows from signed-16
real/imaginary bins and physical ROI limits.

`pen_dft_peak.py` / private bridge replace FindMaxMagUsingDftResults0x6870d4:
sum of squared signed components, strict-greater update (first tie wins), start
index/zero power on empty or all-zero ranges. 2,000 synthetic calls verify both
stock and replacement, including max power 0x80000000 and unchanged guard bytes.
`pen-multiedge-reference-dft-peak-20261030-01.json`: 20,878 calls, no empty/zero
cases observed, all 17,767 frames unchanged.

`pen_dft_window.py` reconstructs ordinary nine-bin centered windows. Inside the
ROI, both outputs receive measured squared power. Outside, raw output is zero
and model-facing output extrapolates selected boundary power with caller-supplied
coefficients, binary32 operations and unsigned truncation/saturation. Lower and
upper shifts are asymmetric; preserve observed behavior rather than imposing
symmetry. 2,000 cases each for stock/replacement include narrow ROI (both sides
clipped), both axes, three hover modes, boundary/interior centers and guard bytes.
Unsupported window shapes/centers fail closed, with no hidden stock fallback.
This does not yet implement malformed/sentinel windows or full signal lifecycle.

`pen-multiedge-reference-dft-window-20261030-01.json`: 35,626 calls, 17,813 per
axis, modes0/1/2 = 26,270/8,172/1,184, 17,249 extrapolated windows. Matched-stage
verification preserves all 17,767 frames. Added a distinct nine-stage
`--reference-signal-pipeline`; original four/five-stage options remain unchanged.
Composition validation requires every constituent to execute. Full replay tests
of this composition are in progress. Regression suite:182 pass; subsequent
targeted composition-verifier and expanded window tests pass, Ruff F passes.

Nine-stage composition results now complete:

- `pen-multiedge-reference-signal-pipeline-20261030-01.json`: 101,991 component
  calls, all 17,767 frames unchanged against the prospective matched baseline.
- `pen-perimeter-reference-signal-pipeline-20261030-01.json`: 282,458 component
  calls, all 41,860 frames unchanged. Includes 97,260 power windows (36,949
  extrapolated; all three hover modes), 63,948 peak calls (8 zero-power cases),
  28,560 pre-gate bounds and 14,825 post-gate bounds. Both axes and both edge
  directions execute; no invalid region mapping occurs.

Combined composition: 384,449 calls / 59,627 unchanged frames. All nine
constituents execute and the strict matched-stage verifier passes for each run.
No complete middleware/learned predictor replacement is claimed.

Extra synthetic tests include simultaneous clipping on both sides of a narrow
ROI, power saturation at uint32 maximum and high valid antenna indices. A
center of123 / window end127 caused the stock scalar signed-byte loop to write
beyond supplied output in the isolated test. The bounded independent function
now rejects ROI/center indices above122 rather than emulating that unsafe
sentinel-adjacent layout. This was synthetic, not observed on the phone. The
expanded tests pass; full182-test suite and Ruff F pass.

Next requested interaction: fresh tilted-tip strokes and hover/re-contact on
both panels, within the unobscured drawing area, with current pre-capture state.
Reason: current exact Android comparison used upright strokes; older tilted
perimeter data lacks the newer exact partial-state fixture. Wait for explicit
ready, take snapshot immediately before collectors, then give start/stop
instructions. No capture or phone changes performed during this offline work.

### 2026-10-30: prospective tilted-tip/hover/re-contact capture

User explicitly ready. Saved `pen-config-before-tilt-recontact-20261030-01.json`
with recent pen, voltage, tip, estimator/ring and edge-cache fields before
recording. Configuration hash unchanged, boot ID
df2699ff-7645-4276-9fa4-5b280f9c55ff and service PID1157/root unchanged.
Paired recorder90s and stage trace80s both reported readiness before start.
Prompted left panel approximately30s then right approximately30s: naturally
tilted tip (~45 degrees), short central stroke, brief hover, re-contact, then
pen completely away for three seconds; no palm or button presses. These are
instructions, not verified execution/precise phase boundaries. Explicit stop
and pen-away prompt delivered; subjective confirmation pending.

Private capture `duo2-stock-pen-tilt-recontact-20261030-01.jsonl`:12,042 HID
reads,15,333 evdev events, zero SYN_DROPPED. Stage directory
`duo2-pen-stages-tilt-recontact-20261030-01`: all CPU overrun/commit-overrun/drop
counts zero. Both collectors finish normally; both artifacts pulled. Changed
ownership only of this diagnostic trace directory to shell for transfer, then
restored root ownership without broadening its access modes. Cleanup confirms
no uprobes, only unrelated wifi trace instance, same boot/service. No active
recording. Replay/comparison not yet performed; no parity claim for this capture.

User reports the interaction felt normal. Accidental palm/finger contact was
not separately confirmed or denied. Starting paired stock/reference replays
using this capture's own snapshot and recorded control reports.

Initial tilted/re-contact analysis found a replay lifecycle gap, not a difference
introduced by the replacement stages. Stock and nine-stage-enabled replay frames
are identical (11,753 records), but central strokes execute only the two DFT
helpers: peak13,464 and power-window21,818. The strict composition verifier
correctly rejects a nine-stage coverage claim because seven components never
execute. Do not weaken that check.

Against Android, the initial replay has 1,585/1,740 exact coordinate anchors;
both fixed projected sequences have4,705 changes, first mismatch at index1,875.
Mismatching anchors cluster around127415.36–127419.83s. Intermediate tracing
shows ring recovery/force differences. Six Android host-lift resets were captured,
but replay admitted only three0x07 envelopes. The other three reset times align
with recorded0x39 envelopes at127396811429994,127411299721968 and127416194095976ns.
The0x39 reports use the same single-section framing as0x07, with a differing
payload flag; they were previously skipped. No gap-based reset is inferred.

Added explicit `--include-pen-recontact-control` (requires existing control
option) to send the original recorded0x39 envelope through the stock parser and
normal processing flow. This option name does not establish every firmware
semantic of0x39. Historical0x07-only behavior remains reproducible; verifier
rejects mismatched0x39 policies. Replays with this option are being checked.
The optional generic filter-stage matcher found no paired rows with its default
counter/tick policy; those unmatched rows are not evidence of filter failure.

The recorded-control replay now completes successfully:
`pen-tilt-recontact-stock-controls-20261030-01.json`, 11,756 parsed reports and
16,456 processing windows. Its comparison artifact
`pen-tilt-recontact-controls-comparison-20261030-01.json` reports all 1,740
pressure/time coordinate anchors exact and all 4,705 fixed projected
XY/pressure/tool changes identical to Android, including the formerly divergent
interval. No coordinate fitting or inferred resets were introduced. The only
policy change is admitting the three recorded 0x39 envelopes through the normal
stock parser. This supports the missing-control diagnosis for this capture; it
does not prove complete report semantics, timing, tilt or event-lifecycle parity.

Matched independent power-window replay
`pen-tilt-recontact-reference-dft-window-controls-20261030-01.json` passes the
strict `dft_window` verifier: 21,818 substitutions preserve all 11,756 frames.
The central-stroke capture still does not establish nine-stage edge coverage.
All 183 unit tests and Ruff F checks pass. User reports normal drawing. No live
library was replaced, no capture remains active, and no further physical input
is needed to close this replay discrepancy. Next offline work remains the
unreconstructed parsing/preprocessing, learned prediction and lifecycle/ABI
parts rather than tuning coordinates to compensate for skipped control input.

### 2026-10-30: independent tip/ring power assembly

Reconstructed the bounded assembly surrounding the power-window helper, not
just another call-through wrapper. `pen_power_assembly.py` computes both axes
of the tip and optional ring using the independent nine-bin window function,
checks the tip's first-maximum antenna (unsigned powers, first tie wins, byte
index wrapping), and reports whether either tip center is at a physical end.
Ring windows do not contribute to that boundary flag or consistency return.
All coefficients, ROI and physical counts remain caller-supplied data.

Private bridge `reference_power_assembly_hook.py` replaces CalculateSquaredMags
at 0x683168, including its VerifyMaxAntIndex calls and all nested window calls.
It selects source windows from the captured per-axis/per-transmitter indices,
updates cooked/raw arrays and center bytes, and returns the consistency result.
No nested stock algorithm runs inside this replacement. Nonstandard windows,
selectors beyond the bounded 16-slot axis bank, unsupported ROI/coefficients
or hover modes fail explicitly. Diagnostic logging is not reproduced.

Synthetic differential validation uses 1,000 cases, comparing the return value
and entire object/output/input/DFT blocks, including untouched guard regions.
Covers both axes, all three hover modes, tip-only and tip/ring, noncontiguous
selectors, all-zero data, random signed complex values and physical ends.
Additional portable tests cover tie/wrap semantics and ring-only boundary state.

Saved-capture stage verification passes:

- `pen-tilt-recontact-reference-power-assembly-20261030-01.json`: 7,967 calls,
  all 11,756 frames unchanged; tip-only5,025, tip/ring2,942.
- `pen-multiedge-reference-power-assembly-20261030-01.json`: 11,986 calls,
  all 17,767 frames unchanged; tip-only6,159, tip/ring5,827, one inconsistent
  peak result, 3,765 boundary results.

Added distinct `--reference-power-signal-pipeline`: replaces the previous
pipeline's nested `dft_window` component with the larger `power_assembly`
component. It does not install an unreachable nested window hook or inflate
its coverage counts. Historical pipeline options are unchanged. Verifier
requires every component to execute with matched setup and unchanged frames.
Multi-edge combined replay passes: 78,351 calls and 17,767 unchanged frames.
Older perimeter and mixed tip/eraser regression replays are in progress; they
are not complete Android-equivalence baselines. No live device code changed.

Both older regression runs now pass strict matched verification:

- `pen-perimeter-reference-power-signal-pipeline-20261030-01.json`: 217,609
  component calls, all 41,860 frames unchanged. Power assembly executes32,411
  times, with14 inconsistent peaks and9,457 boundary results.
- `pen-tip-eraser-tip-reference-power-signal-pipeline-20261030-01.json`: 45,676
  component calls, all27,442 frames unchanged. Power assembly executes15,926
  times, including two inconsistent peaks; edge-path coverage is sparse.

Combined with multi-edge, the larger pipeline preserves87,069 frames over
341,636 executed component calls. This count is lower than counting every
nested leaf because one power-assembly invocation now replaces two/four nested
windows plus verification; it is not less processing coverage. Both transmitter
modes and real peak-rejection paths are exercised. Learned model execution and
raw parser/host lifecycle are still proprietary oracle dependencies.

Next physical validation: a fresh labelled tip/eraser/tip run, with the current
expanded partial-state snapshot and both recorded0x07/0x39 controls admitted.
The old mixed capture's snapshot predates the newer state fields, so its existing
Android residuals cannot establish current end-to-end equivalence. Do not fit
coordinates or transplant newer state into that old capture. Wait for explicit
ready before snapshot/collectors. Current device remains on the same boot and
PID1157, root works, zero active uprobes. No recording has been started.
Final validation after composition-verifier coverage tests:187 unit tests pass;
Ruff F passes. No pending replay or test processes.

### 2026-10-30: fresh mixed-tool power-assembly validation capture

After explicit readiness, saved
`pen-config-before-mixed-power-20261030-01.json` with pen history, tip offset,
estimator and edge-feature state. Config hash remains
18a25664e2b454586b8713fcf438351f357f834cfefb8b730c7b524be443e1cf.
Both collectors reported readiness before start. Prompted three approximately
25-second phases: tip on both panels, back eraser on both panels, tip again
including hover/re-contact. Requested central unobscured drawing areas and no
palm/finger contact. These are instructions, not confirmed execution labels.
Explicit stop/pen-away prompt delivered; subjective confirmation pending.

Paired100s capture `duo2-stock-pen-mixed-power-20261030-01.jsonl` contains21,401
HID reads and37,042 evdev events, zero SYN_DROPPED. Stage90s capture directory
`duo2-pen-stages-mixed-power-20261030-01` has zero overruns/commit overruns/drops
on all CPUs. Both collectors finish normally and artifacts were pulled.
Only this diagnostic directory was temporarily chowned to shell for transfer,
then restored to root without widening permissions. Same boot
df2699ff-7645-4276-9fa4-5b280f9c55ff and servicePID1157 afterward; no uprobes,
only unrelated wifi trace instance. No recording active and no phone code
changes. Replay and comparison pending; no new parity claim yet.

User confirms normal behavior. No separate statement about accidental contact
or exact phase switching was supplied. Started matched stock and independent
power-signal-pipeline replays with this capture's own recent-pen, voltage and
ring-history snapshot plus both recorded control-envelope types enabled.

Mixed-tool stock replay completes:21,101 reports /29,535 processing windows.
Comparison `pen-mixed-power-comparison-20261030-01.json` has2,807/2,807 exact
coordinate anchors. All11,059 Android projected XY/pressure/tool changes are an
exact prefix of replay's11,061 changes. Do not call this full sequence equality:
two extra replay changes use the final HID timestamp129385549462725ns; recording
ends129385549550434ns, only0.087709ms later. Last recorded evdev SYN is
129385541937000ns. Endpoint censoring is plausible, not proven; preserve the
untrimmed comparison and do not delete samples to manufacture equal counts.

The power-signal candidate preserves all21,101 frames, with17,758 DFT-peak and
10,017 power-assembly calls. Seven edge stages have zero calls, so strict full
composition verification correctly rejects coverage. A separate power-assembly
replay is running for the scoped stage-validation claim. No verifier relaxation.

Standalone `pen-mixed-power-reference-power-assembly-20261030-01.json` now passes
strict matched verification:10,017 calls, all21,101 frames unchanged. Android
anchor split is2,741 tip and66 eraser, all exact. Recorded Android samples include
6,408 tip and4,651 eraser samples (3,440 and2,023 with nonzero pressure).
No further input is required for this bounded validation. All replays finished;
no capture active. Remaining work is independent learned prediction, raw parsing
and host lifecycle/ABI, including eventual complete event/timing equivalence.

### 2026-10-30: learned predictor execution research

Inventory finds24 compiled Zeta predictors, rather than an external weights
file. Explicit provenance distinction: independent execution code can consume
vendor-derived model data locally, but this does not create independently
trained or redistributable model parameters. No extracted constants/programs
are being published or deployed. Raw ELF and derived values stay private.

Added portable `pen_decision_graph.py` and a fail-closed private symbolic
extractor for four small Nabu near-border predictors. Missing Entry values use
low32 bits equal0xffffffff, not simply IEEE NaN. Decisions preserve strict
less-than/NaN behavior; leaf sums preserve binary64 addition order. Four-model
oracle tests cover threshold neighbors, missing finite/NaN payloads, random bits
and combinations. Fully expanded graphs scale poorly: attempted larger Keyphus
graphs exceeded the explicit symbolic-state bound or encountered unsupported
selection forms; they remain outside that extractor's supported set.

Added bounded `pen_decision_program.py` instead to preserve shared control flow
and ordered sums. Private lowering proves read-only constant addresses through
acyclic dataflow, uses explicit feature loads, and rejects unproved accesses or
unsupported operations. Known load veneers are accepted only as one floating
load plus a direct return branch into the same pinned symbol. No native
predictor instructions execute inside this evaluator. This is an independent
inference mechanism with vendor-derived programs/data, not independent weights.

Initial eight near-border predictor tests caught pre-indexed feature-load
writeback; fixed both lowered address analysis and execution semantics, then
all eight pass boundary/random oracle tests. `--reference-near-border-models`
selects only those eight; baseline metadata remains matched. Broader18-model
lowering (adding main position and outer-border predictors, not six delta
predictors) is being validated separately. No new user interaction required
for the current offline tests; no recording active.

Near-border real replay passes:4,782 calls across the four Keyphus near-border
functions preserve all17,767 multi-edge frames. Nabu variants have isolated
oracle coverage only on this run. Broader18-model tests also pass exact binary64
output comparisons against stock, using every private constant and adjacent
representable values as test candidates, random raw64-bit vectors and mixed
candidate vectors. Missing tags, infinities, signed NaNs and finite payloads
whose low word is0xffffffff are included. Feature buffers remain unchanged.

`--reference-position-models` uses those18 position/near/outer-border programs;
the six delta predictors are excluded from this option. Matched replay passes
17,839 calls /17,767 unchanged frames on multi-edge and7,898 calls /21,101
unchanged frames on the fresh mixed-tool recording. Historical near-only option
remains distinct. Model-derived constants stay in process memory; no extracted
model files were added to public sources. Larger delta-program extraction and
oracle tests are in progress, with bounded explicit callee-save frame handling.

All24 programs now pass isolated binary64 oracle comparisons. The18-model
perimeter replay also passes41,990 calls /41,860 unchanged frames. Six delta
models have full pinned-symbol lowering, explicit bounded save/restore slots,
matched stack-register validation and balanced frames. Additional randomized
caller-register tests confirm stock results are independent of incoming callee
state and the original code restores that state. They do not silently omit
unrecognized stack or memory operations.

Added a distinct `--reference-predictor-models` option for all24 Zeta programs.
On multi-edge it preserves17,767 frames over17,839 calls; on mixed-tool it
preserves21,101 frames over7,898 calls. These counts equal the18-model option
because delta predictors never execute in either recording. Explicitly retain
that coverage limit: installed hooks are not evidence of live delta calls.
Perimeter replay with all24 installed and the final full suite are running.

Implementation/ABI/provenance notes are in `pen-predictor-execution.md`.
No model files were exported or distributed, no production deployment occurred,
and no native predictor execution is used inside the selected model adapters.
The source-model dependency remains: this is not independently trained data.
Next planned interaction after offline checks: a new slow/fast stroke capture,
with its own expanded pre-capture state, to exercise motion on fresh input. Do
not promise a speed change will activate a configuration-disabled delta path.

The all24-installed perimeter replay passes41,990 calls /41,860 unchanged
frames; again no delta calls. Total across all-model-installed multi-edge,
mixed-tool and perimeter runs:67,727 actual predictor executions /80,728
unchanged frames. These are not24-model live-coverage claims: eight Keyphus
entries execute across the edge recordings and two on central mixed-tool data.
Other model variants/delta paths have isolated oracle tests, not physical
coverage with this pen/configuration.

At the later read-only preflight, ADB no longer lists the phone and fastboot
also lists no device. No reboot, service restart, capture, flashing or power
command was sent during this offline work. Cause of disconnection unknown;
manual reconnection/wake is needed before another capture. Offline artifacts
are intact. Final full-suite run is still completing locally.

Final suite completed:195 tests pass in309.972s; Ruff F passes. All regression
replays and tests are finished. No background capture or pending device action.
Next required user action is reconnecting/waking the phone and confirming ready
for the slow/fast-stroke capture; take its snapshot only after readiness.

### 2026-10-30: fresh slow/fast pen capture

After explicit readiness, saved expanded read-only state to
`pen-config-before-slow-fast-20261030-01.json` (configuration SHA unchanged:
`18a25664e2b454586b8713fcf438351f357f834cfefb8b730c7b524be443e1cf`).
Collected `duo2-stock-pen-slow-fast-20261030-01.jsonl` and stage directory
`duo2-pen-stages-slow-fast-20261030-01` with bounded 100s/90s collectors.
Explicit prompts requested slow strokes, fast strokes, then alternating speeds
on both panels in the unobscured middle drawing area, tip only with brief lifts.
User reports drawing felt normal. Accidental contact or exact section completion
was not separately confirmed; instructions are not proof of exact motion.

Recorder reports 18,160 HID records, 18,732 evdev events, zero SYN_DROPPED.
All eight trace buffers report zero overrun, commit overrun and dropped events.
Both collectors finished naturally. Boot ID remains
`df2699ff-7645-4276-9fa4-5b280f9c55ff`, service PID remains1157, no uprobes
remain; only the unrelated wifi trace instance remains. Files pulled locally;
trace directory ownership restored to root without broadening permissions.

Next: replay baseline and all24 predictor substitutions with this capture's
own recent/voltage/ring-history snapshot and both 0x07/0x39 control-report
options; verify exact frame equality, actual model coverage, and comparison
against captured Android output. No live replacement deployed.

Slow/fast analysis completed: stock-controls and reference-predictor-models
replays both finish17,776 reports /24,870 windows. Strict predictor verifier
passes all17,776 frames over4,442 independent executions. Per-entry calls:
abbc0c1, abcd941, aba2d45, ab7b145, a122842209, a178bc2209,
abfe086, ac46946. Delta entries still never execute; changing physical speed
does not establish their live coverage. Capture SHA256:
`c9a5596d69686a5e2eb8728abdf238fb171b581e76b6468a68423b2fcaa6b716`.

Android comparison is NOT completely exact: 2,228/2,245 coordinate anchors
match exactly (2,244 within one unit); fixed projected streams both contain
5,201 changes, of which5,164 are exact. Pressure/tool agree throughout. All37
coordinate differences occur at indices63..119, timestamps
131067414610052..131067625965938ns. Replay-minus-Android differences are
x[-1,0], y[0,13]. Preserve the mismatch; do not trim this interval or fit it away.

Bounded inspection replay `pen-slow-fast-inspect-20261030-01.json` covers
131067300000000..131067800000000ns. Saved position/feature/stage comparisons
use the same slow-fast prefix. Position model/combination/offset/logic match
all resolved rows (one unresolved per stage). Feature unions differ, including
potential unused/missing payloads; this alone does not identify a causal feature.
Default exact-tick stage matching leaves many rows unmatched. Existing explicit
one-tick tolerance resolves all106 interpolation inputs exactly,102 downstream
rows and48 smoothing entries. This diagnostic alignment does not change replay.

Earliest localized difference is between interpolation entry and smoothing
entry: counters242 and244 have live correction_xy(-13,0), replay(0,0), with
otherwise matching sampled fields. It persists through position_filter/offset;
37 jitter-entry XY differences follow. Thus the current evidence points to
correction generation/state in the interpolation path, not predictor execution.
The precise cause is not yet established. Next offline step: inspect that path's
state/control inputs using these saved artifacts; no new capture is required yet.
No phone mutation, active recording or background replay remains.

### 2026-10-30: slow/fast correction timeout localized

Extended read-only offline filter tracing to the pinned interpolation offset
helper(0x5ec9fc) and triangle helper(0x5ec640), including pointer-free mode,
retained correction/methods and prior-position fields. Inspection artifact
`pen-slow-fast-interpolation-inspect-20261030-01.json` preserves baseline frames
exactly. Further trace fields now also include timer, prior category, validity
pair and hold flag for the next run.

Replay previously computed and retained(-13,0) at131061796980315ns. At
131061805025992ns category0 changes interpolation mode0→1. The first returning
category1/state7/invalid report at131067414610052ns changes mode1→2 after the
long gap; PositionOffsetInterpolation clears the retained correction. Android's
saved smoothing entries instead retain(-13,0) for counters242 and244. This
explains the magnitude and propagation of the mismatch but not why Android's
mode/control state differs. It is NOT evidence that the timeout should simply
be disabled, nor that live state should be fitted into the old capture.

Existing live traces lack the mode/timer/validity fields needed to decide among
timer refresh, input-validity and reset/state differences. Prepared explicit
`--probe-interpolation` / `--capture-interpolation` modes in the bounded trace
script. They add three read-only entry probes with scalar state, not memory
writes or generic pointer traversal. Updated strict trace parser and synthetic
tests (8 pass); shell syntax and Ruff F pass. Uploaded as
`/data/local/tmp/duo2-pen-stage-trace-v8.sh`. Disabled-only probe validation
succeeds; no capture started. Cleanup confirms same boot/PID1157, zero uprobes,
only unrelated wifi instance. No service restart or live algorithm change.

Next requires readiness: paired recording with short tip strokes followed by
complete lifts of several seconds, first left then right. Explicit start/lift/
return prompts; obtain fresh pre-capture state. Capture interpolation scalar
events to identify the mode/timer difference without modifying stock behavior.

### 2026-11-03: temporary root restored after user-reported reboot

ADB confirmed stock2023.501.541, slot_a, boot_completed1 and no su. Reverified
the saved Magisk image SHA256
`3b5335084d6c25ed1cb5b4fb907b56ad6a7f79b035ae48c87d41a2ffa7b9c5eb`.
Rebooted to bootloader, confirmed surfaceduo2/slot a, then used fastboot boot
only. Send/boot succeeded in12.966s; no partitions flashed. Android returned
with boot_completed1 and UID0 in Magisk context. New boot ID:
`dad3fb42-3243-4e96-9b98-1609bb830961`. No touch-service restart or capture.
The prospective interpolation test needs a new snapshot on this boot and user
readiness with OneNote open before recording.

### 2026-11-03: prospective interpolation-pause capture

After explicit readiness saved expanded state as
`pen-config-before-interpolation-pause-20261103-01.json`; configuration hash
remains18a25664e2b454586b8713fcf438351f357f834cfefb8b730c7b524be443e1cf.
Recorded `duo2-stock-pen-interpolation-pause-20261103-01.jsonl` with100s paired
collector and `duo2-pen-stages-interpolation-pause-20261103-01` with90s v8
interpolation tracing. Explicit prompts: left strokes10s, pen away8s, left
return10s, right strokes10s, pen away8s, right return10s, then stop. Actual
User confirms normal drawing and lifting the pen away. There may have been a
very short finger contact; do not treat this as a guaranteed pen-only capture.

Both collectors completed naturally:14,816 HID records,32,712 evdev events,
zero SYN_DROPPED; all eight trace buffers zero overruns/commit overruns/drops.
Artifacts pulled; trace directory ownership restored to root without broadening
permissions. Same boot dad3fb42-3243-4e96-9b98-1609bb830961 and service PID1206.
No uprobes remain; only unrelated wifi trace instance. No active recording,
service restart or algorithm changes. Next: matched replay and comparison of
new live interpolation timer/mode fields; no parity claim yet.

Analysis: `pen-interpolation-pause-stock-controls-20261103-01.json` completes
14,493 reports /20,287 windows. Android comparison is not exact:3,393/3,771
unique pressure anchors exact; fixed projected streams have9,306 replay versus
9,315 Android changes. Possible finger contact is user-reported, not an established
cause. Do not trim the mismatch or claim this recording is fully reproduced.

New reusable `check_interpolation_modes.py` audits independent transitions from
observed live entry state, pairing same-object/counter offset entries within50ms.
All5,089 matched transitions agree;104 entries superseded and1 pending are
explicitly excluded. This is live-input state-machine validation, not full replay
or exact clock-call validation. Three synthetic tests and Ruff F pass. Artifact:
`pen-interpolation-pause-mode-audit-20261103-01.json`.

Live Android demonstrably transitions1→2 after2.2697s and18.5189s gaps, clearing
correction as expected. Thus the earlier capture is NOT evidence for removing
the timeout. The old capture lacks these fields, so its differing retained
correction remains unexplained.

Read-only inspection `pen-interpolation-pause-inspect-20261103-01.json` preserves
all baseline frames. At137409952395ns replay mode1→2 agrees with live entry at
137410822000ns; timer stamps135141124635 vs135141091614ns differ only33,021ns.
The137.3..137.8s diagnostic interval has a fixed input tick offset: live12348 vs
replay14532 at counter236 (also confirmed at237/238), so default matching yields
no pairs. Explicit offset-2184 modulo65536, tolerance1, resolves106 interpolation,
47 smoothing and97 each filter/offset/jitter inputs, all exactly equal. This
alignment is based on counter/time/tick, not coordinates; it does not alter replay
and does not excuse mismatches elsewhere. Saved aligned comparison uses suffix
`stage-aligned-comparison-20261103-01.json`.

No device changes or active jobs remain. Next offline work: localize other
coordinate mismatch intervals against stage traces and investigate initialization/
report-state differences, retaining the validated timeout behavior.

### 2026-11-03: first-stroke tip-history divergence

Saved first-interval replay/position/stage comparisons under
`pen-interpolation-pause-first-*-20261103-01.json` (103..104.2s). All125 resolved
model/combination inputs and138 logic inputs agree, but only39/135 tip-offset
history entries agree. The first tip call has a different previous counter;
next direction history differs slightly, and the following replay call has
reset history to65535 while Android retains finite history. Earliest resolved
interpolation-input mismatch is already in correction_xy, before interpolation.
This is distinct from the old slow/fast timeout discrepancy.

Added explicit `warm_history` partial fixture (tip history, previous/current
positions, entry byte and ring recovery; no parameter or pointer transplantation).
Stock-backed validation checks exact mutation boundaries and rejection before
mutation;11 replay-verifier tests also pass. Prospective snapshot replay
`pen-interpolation-pause-warm-history-20261103-01.json` does NOT improve the
3,393/3,771 anchor result. Older slow/fast warm replay likewise retains2,228/2,245.
Keep this as a negative diagnostic option, not a default or a claimed fix.

To distinguish geometry inputs from correction filtering, prepared v9
`--probe-geometry`/`--capture-geometry`: adds a read-only tip-entry probe for four
raw double words (previous/current XY) alongside existing mode/history probes.
Offline position inspection now records the same four words separately from
the old stage-input schema. Strict parser tests9 pass, Ruff F and shell syntax
pass. Uploaded `/data/local/tmp/duo2-pen-stage-trace-v9.sh`; disabled-only probe
validation accepted. No capture started, no touch service restarted.
Next needs user readiness for a short central tip-stroke/pen-lift capture on
both panels. No need to aim at edges; avoid palm contact if practical. Save a
new snapshot, retain all failures/unmatched rows and do not fit correction values.

### 2026-11-03: prospective tip-geometry capture

After explicit readiness, saved expanded snapshot
`pen-config-before-tip-geometry-20261103-01.json` (configuration hash unchanged).
Captured `duo2-stock-pen-tip-geometry-20261103-01.jsonl` (100s) and
`duo2-pen-stages-tip-geometry-20261103-01` (90s v9 geometry mode). Prompts:
left central slow strokes15s, complete lift8s, left return10s, right central
strokes15s, complete lift8s, right return10s, then stop. Actual execution and
drawing behavior: user reports everything felt normal and believes there were
no finger contacts. Exact prompt timing is not independently verified.

Collectors finished naturally:19,252 HID records,43,926 evdev events, zero
SYN_DROPPED. All eight CPU buffers show zero overrun/commit overrun/dropped events.
Pulled both artifacts, restored trace directory root ownership without widening
permissions. Same boot dad3fb42-3243-4e96-9b98-1609bb830961, service PID1206;
no uprobes remain and only unrelated wifi trace instance exists. No active
recording or processing job. Next: baseline replay and comparison of tip-entry
previous/current geometry against the newly captured scalar values.

Tip-geometry baseline completes18,984 reports /26,576 processing windows.
`pen-tip-geometry-comparison-20261103-01.json`: all4,811 coordinate anchors and
all13,024 fixed projected XY/pressure/tool changes equal Android exactly, with
no extra tail. Timing, tilt and full evdev lifecycle are not covered by that
projection. User reports normal drawing and believes no finger contacts occurred.

Added optional geometry comparison to the counter/order/time-based stage matcher
(3 synthetic tests pass; Ruff F passes). At936.3..937.8s, all177 resolved geometry
pairs match bitwise; all164 model/combination and182 logic inputs match. One
row per stage is unresolved. Tip history matches176/177; the first previous
counter differs (live12061, replay0) without producing output disagreement here.
The new capture therefore does not reproduce the earlier divergence. Keep
older failing recordings and negative warm-history experiments as open evidence.

Live mode audit:6,207/6,207 paired transitions agree,224 entries superseded and1
pending. No timer exception was added. All24 predictor substitution replay is
being validated independently against this clean baseline; do not claim its
result until completion. No live middleware changes or new capture.

Predictor substitution completed and strict verification passes:14,536 calls
preserve all18,984 frames. Only a12284/a178bc execute (7,268 each); the other22
installed entries, including delta models, have no coverage from this central
stroke capture. Capture SHA256:
`e673e4b69c19f16710b33793d663445c491983b944972427768a2b8a5c9bef6e`.
Independent inference still uses privately derived vendor model parameters,
not independently trained open weights. Fifteen focused comparison/audit tests
pass. No active recording/replay remains. Older slow-fast/interpolation-pause
mismatches remain unresolved; this successful prospective run is not their fix.

### 2026-11-03: bounded failing-prefix audit and geometry semantics

Used500-report diagnostic prefixes (not complete-capture parity results) of
the failing interpolation-pause recording. New geometry inspection reproduces
the original full baseline's first500 frames exactly. Explicit host tracking
feedback and the captured estimator-state subset each leave those frames
unchanged. Artifacts `pen-pause-prefix-{geometry,feedback,estimator}-20261103-01.json`.
Together with warm_history, these are negative experiments, not fixes.

Added bounded read-only geometry-write inspection. The100-report artifact
`pen-pause-geometry-writes-20261103-01.json` identifies writes to the first pair
at position+0x9e0 by CalculateRingCentroids(0x66d174),
StoreLsLogicAuxiliaryData(0x670154) and CalculateTiltAndAzimuth(0x670424), besides
FindPosition's entry copy. The second pair is updated in FindPosition. Thus
legacy previous/current geometry labels must NOT be read as exclusively temporal
positions: tip correction can use ring-related versus tip-related geometry.
Added this caveat to trace and independent tip-offset source documentation.

The failing recordings predate live geometry probes; the new geometry capture
matches completely. We cannot determine the missing live first-pair values in
the old recordings or declare their cause fixed. Next needs a prospective v9
geometry capture varying upright/moderately tilted tip strokes and complete
lifts on both panels, to seek the divergent path with all necessary fields.
No algorithm change on the phone, no capture or replay remains active.

### 2026-11-03: prospective upright/tilted geometry capture

After readiness saved expanded snapshot
`pen-config-before-geometry-tilt-20261103-01.json` (configuration hash unchanged).
Recorded `duo2-stock-pen-geometry-tilt-20261103-01.jsonl` (100s) and
`duo2-pen-stages-geometry-tilt-20261103-01` (90s v9 geometry mode).
Prompts: left upright12s, left tilted12s, complete lift8s, right upright12s,
right tilted12s, lift6s, right upright8s, then stop. Actual execution/behavior
confirmed normal by the user, who believes there were no finger contacts.
Requested angle is not a measured physical angle.

Natural completion:12,799 HID records,28,031 evdev events, zero SYN_DROPPED;
all eight buffers have zero overrun/commit overrun/dropped events. Pulled
artifacts and restored trace-directory root ownership without widening modes.
Boot remains dad3fb42-3243-4e96-9b98-1609bb830961, touch-service PID1206;
zero uprobes, only unrelated wifi trace instance. No active recording or replay.
Next: stock replay, Android comparison and tip/ring geometry diagnosis if the
earlier divergence reproduces. No live algorithm modification.

Upright/tilted baseline completes12,518 reports /17,524 windows. All2,983
coordinate anchors and all8,333 fixed projected XY/pressure/tool changes equal
Android, with identical stream lengths and no tail. Artifact:
`pen-geometry-tilt-comparison-20261103-01.json`. The older intermittent mismatch
does not reproduce; it remains open, not fixed by any change in this run.

All4,546 matched live mode transitions agree with the independent state machine;
198 superseded and1 pending are excluded. Non-sentinel angle fields range29..8000
across4,529 tip-offset entries, establishing variation but not physical angle
ground truth. Independent tip-offset substitution is now being validated against
this baseline. No further capture needed for that offline check.

Independent tip-offset substitution passes strict verification:4,529 calls
preserve all12,518 frames. Capture SHA256
`688b1191dcdf0b9e24d67fd5ab65b3492410bb7c3fe3b3a769b85777d075c876`.
No active recording/replay remains. This validates this bounded algorithm on
the new varied-angle input, not the remaining parsing/lifecycle/touch library.

### Retained correction and triangle math (2026-11-03)

Added `pen_interpolation_correction.py` and its private scalar ABI adapter for
the retained-correction stage at 0x5ec9fc. This is distinct from position
interpolation and timer policy. It implements hold/clear/copy transitions and
the method-change displacement limiter, including wrapping signed32 geometry,
binary32 distances and ties-away rounding. Four focused tests pass, including
6,000 oracle cases comparing complete object/report memory.

Standalone `--reference-interpolation-correction` replay passes strict verifier:

- `pen-geometry-tilt-reference-interpolation-correction-20261103-01.json`:
  9,198 calls / 12,518 unchanged frames against the matching stock baseline.
- `pen-slow-fast-reference-interpolation-correction-20261103-01.json`:
  5,592 calls / 17,776 unchanged frames against
  `pen-slow-fast-stock-controls-20261030-01.json`.

Total 14,790 substitutions / 30,294 identical frames. The older Android/replay
mismatch remains unchanged; this does not establish its cause or fix it.
The standalone option does not silently expand the legacy postprocess option.

Added `pen_triangle_correction.py`: independent numeric correction core returning
no result when the caller must preserve output storage. Both stock overloads
(0x5ecd28 and 0x5ed114) agree across 6,000 cases each, including complementary
ratios, strict 5/300 distance boundaries, signed overflow, and untouched outputs
on rejection. Two focused tests and Ruff F pass. The surrounding triangle method
selection, history updates, and statistics are NOT replaced by this numeric core;
there is no claim of complete triangle-stage replay substitution yet.

No live library changes were made. No full-suite rerun is claimed. Next physical
test should combine slow/fast strokes and complete pen-away pauses with v9
geometry probes, because older failing recordings lack those geometry fields
and the newest geometry-enabled captures do not reproduce the mismatch.

### Slow/fast strokes and pen-away pauses with geometry (2026-11-03)

User explicitly ready before capture. Sequence: left slow/fast strokes, complete
pen-away pause, right slow/fast strokes, longer complete pen-away pause, left
slow/fast strokes, then stop. User reports normal drawing and no finger/palm
contacts. No live library replacement, service restart, or reboot performed.

Artifacts:
- Snapshot `pen-config-before-speed-pause-20261103-01.json` (same config hash).
- Raw `duo2-stock-pen-speed-pause-20261103-01.jsonl`, SHA256
  `81748adc07658913c242d920d2788f44351ff93b3fdea77e6ad8a3aa6be620fa`.
- v9 trace `duo2-pen-stages-speed-pause-20261103-01`.
- Replay `pen-speed-pause-stock-20261103-01.json`.
- Comparison `pen-speed-pause-comparison-20261103-01.json`.
- Mode audit `pen-speed-pause-mode-audit-20261103-01.json`.

100-second raw capture: 12,605 HID / 30,885 evdev records, zero SYN_DROPPED.
90-second trace: all eight CPU buffers have zero overrun, commit overrun and
dropped events. Boot ID `dad3fb42-3243-4e96-9b98-1609bb830961` and service PID
1206 unchanged; diagnostic events removed, unrelated wifi trace left untouched.

Replay completes 12,321 reports / 17,247 windows without failure. All 4,118
bidirectionally unique pressure/time position anchors match exactly. Fixed
symmetric projection has 8,302 changes on each side, all identical, no tails.
This is position/pressure/tool projection, not proof of full evdev equivalence.
All 4,097 matched live interpolation-mode transitions are exact; 89 superseded
entries and one end-pending entry are excluded. Older mismatch again does not
reproduce; retain it as unresolved. No active capture or replay remains.


### 2026-11-09: Linux restoration in progress

User explicitly requested flashing Linux again after the bounded pen work.
USB Android ADB was owned by the second host server on port 5038. Wireless ADB
successfully rebooted serial `0F01V80213900A` to fastboot; product surfaceduo2,
unlocked yes, slot A were verified. The pinned TWRP image booted in RAM, and
USB recovery ADB worked via `adb -P 5038`.

Root sparse image, ESP, Project Mu and saved vendor_boot hashes match the
restore manifest. Current Android boot_a and vendor_boot_a were backed up;
vendor_boot_a already matches the saved Linux-era image and is not a target.
Primary/backup GPT bytes and a full sfdisk dump were saved before partitioning.
No sda partition was mounted. The exact original 32-entry GPT layout, sector
geometry and UUIDs were restored using the cached ARM64 sfdisk and dependencies
in recovery RAM, after a dry run. Dump comparison and root/ESP lengths passed;
partitions 1–7 retain their original entries. Android userdata is now replaced
by the saved Linux partition layout; image restoration is still in progress.

The root write is running through the previously validated
`test-root-restore.sh`, log `linux-root-restore-20261109.log`, exec session
**42005**. Do not start another flash or reboot while that process is active.
Chunk 33/149 had completed at this checkpoint, with no error. Long transfers
alone are not a reason to interrupt the flash. Inspect the existing process and
log before resuming after any interruption.

After successful root completion, the guarded
`restore-linux-esp-mu-20261109.sh` restores only pmOS-ESP and boot_a. Then boot
RAM recovery again, verify exact layout/unmounted targets, and use the saved
read-only hash helper for full root, ESP and boot_a readback. Expected hashes
are in `restore-manifest.json`. Only after matching readback, boot Linux and
verify the saved composefs digest, SSH, display, input workers and audio.
Known cold-boot D6 readiness failures may require the previously documented
transient unbind/rebind recovery; no permanent input change is implied.

All new evidence is under `artifacts/input-android-roundtrip-20261018/`, named
with `20261109`. The current restored Linux image has **not yet been verified
or booted** at this checkpoint.


Restore progress update: chunk 146 completed successfully after 1948.132 seconds;
chunks 147 and 148 also completed. Chunk 149 is now pending in the same exec
session 42005 / fastboot PID 3851362. The user confirmed the normal fastboot
screen during the long wait. No flash restart or interruption occurred. Do not
interpret the earlier chunk-33 checkpoint as the current transfer position.


Root flash command completed successfully after 5282.826 seconds; final chunk
149 took 544.777 seconds. The guarded ESP/Mu script is now running in exec
session **86749**, log `linux-esp-mu-restore-20261109.log`. Its first fastboot
metadata query (`getvar product`, PID 3860484) is pending; no ESP/Mu write has
started. Final-root storage work may still be underway despite the earlier
command acknowledgement. Do not issue competing fastboot commands or reboot.
Root readback and Linux boot remain unverified.


Restore progress: the delayed bootloader query returned without intervention.
ESP flash completed in 108.292 seconds and boot_a in 22.782 seconds; both
succeeded. Pinned TWRP was booted in RAM and recovery ADB returned on port 5038.
`sda-post-flash-20261109.sfdisk` matches the saved Linux GPT dump exactly.
All targets were unmounted with exact expected sizes. Full read-only hashing
completed successfully: `linux-post-flash-readback-20261109.sha256` matches
the manifest SHA256 and lengths for root (107845840896 bytes), ESP
(2147483648 bytes), and Project Mu boot_a (134217728 bytes). No flash/hash
process remains active. Recovery reboot was issued to boot Linux; its USB
network interface has not appeared yet. Awaiting screen status from the user
and Linux boot/SSH verification. Do not confuse this with completed boot
validation from the October restore.

User reports over 40 minutes of repeating console output after reboot. Six photos
(20261109_195503 through 195518) show battery/charger firmware telemetry:
`battmngr_tech_aggregator`, `pmic_glink_ulog_process_rx_data`, `Charger Mode is 0`.
These messages also occur in saved Linux kernel logs via
`qcom_pmic_pdcharger_ulog_rpmsg`; they do not establish a pre-Linux firmware
stall or identify the boot blocker. USB ADB/fastboot and USB networking remain
unavailable. User asked to return to fastboot after capturing the screen;
no flash or readback operation is active. Recovery inspection remains pending.

Temporary TWRP boot after the failed startup succeeded; active slot remains a.
Mounted root ext4 read-only with noload and ESP read-only. Pstore is empty.
Pulled active system.journal: its only boot is 6c34993631bb4536b25a07df051d8399
from October 18, so no persistent journal evidence from the failed November boot.
Root composefs objects and expected default loader entry are present.
Prepared a reversible diagnostic entry selecting the same 640fa49c UKI with
its original cmdline plus loglevel=3, systemd.show_status=1 and
rd.systemd.show_status=1. Saved original loader.conf and entry under
failed-boot-20261109/, installed duo2-restore-diagnostic.conf, and temporarily
set loader.conf default to it with timeout 10. Synced and unmounted both
partitions, then issued reboot. Root image and UKI were not modified.
Diagnostic boot outcome pending; restore loader.conf.original afterward.

Diagnostic boot succeeded: pinned installed-system SSH works for felix and
root (felix sudo requires a password). Kernel 7.2.0-rc7-duo2-pb3, expected
640fa49c composefs digest, diagnostic cmdline applied, /boot on sda8.
Startup 61.075 seconds total; graphical.target at 24.430 seconds of userspace.
System state running, zero failed units, GDM active, both DSI connectors
connected, spi0.0 ready. All three IPTSD workers running with zero restarts;
left/right virtual touchscreens and virtual pen present. ALSA M2 card present.
Saved successful-diagnostic-boot.log and successful-diagnostic-summary.txt
under failed-boot-20261109. Battery telemetry continues in the kernel journal
without flooding the screen. This successful attempt does not prove that
console flooding caused the previous stall. Diagnostic entry remains the
default for now; original loader.conf backup retained. Physical touch/pen
confirmation and boot-stall root cause are still open.

User confirms touch recovered a few seconds after the initial nonresponse
report and login succeeded. Read-only libinput capture recorded touches on
both event8 (left) and event9 (right); GNOME opened both devices and the felix
Wayland session became active. No controller reset, worker restart, or input
configuration change was performed during this diagnosis. Kernel logs show
intervening suspend/resume cycles and SPI-HID recovery messages; the precise
cause of the brief delay is not established. Touch/login now physically
confirmed; pen confirmation and initial boot-stall root cause remain open.

User reports the pen feels normal. Linux restoration is complete with full
pre-boot readback verification and physical touch/login/pen confirmation.
The quieter diagnostic boot entry remains selected. Initial boot stall and
brief touch recovery delay remain unresolved; this functional check does not
establish pen precision, Android parity, or deployment of offline pen work.

ARM64 saved-recording validation completed on restored Linux: all seven
eligible captures match complete host JSON outputs exactly, 142327 frames and
199229 processing windows. Evidence: artifacts/touch-re-work/pen-arm64-20261109-01/summary.json.
No live input service changes; post-run workers have zero restarts and controller
is ready. Six cases run slower than recording span. See pen-manager-runtime.md
for timing and remaining performance/live integration limits.

Rust component validation on 2026-11-10: signal/history (39,157 cases) and pressure
(24,300 cases) match the Python oracle exactly on host and Duo ARM64. All seven
full recordings match with Rust model/signal/pressure stages substituted into the Python
replay. A pressure-enabled ARM64 integrated replay also matches the first 1,000
speed/pause frames exactly. These are offline checks; the live input services
still run the existing implementation. See `pen-manager-runtime.md` for evidence
paths and remaining Rust orchestration/live-integration work.

Further Rust integration (2026-11-10): retained speed, pressure-entry history,
section decoding and pressure interpolation/exit are ported. All seven complete
saved-recording outputs match with these Rust stages plus the earlier model,
signal and pressure stages substituted. Differential state tests and the combined
1,000-frame prefix pass on ARM64. Evidence: `pen-rust-reports-bridge-20261110-01/`
and the speed/entry/sections/reports validation directories in `touch-re-work`.

The new read-only Rust HID observer passes an idle Linux preflight: five reports,
28 bytes, no framing errors, no pen frames. The Linux descriptor matches the
saved Android descriptor. Existing input services remain active with zero restarts.
A user-driven 30-second pen hover/stroke capture on both panels is needed next;
no live processing replacement has been deployed. See `pen-manager-runtime.md`
for the staged command and remaining full Rust pipeline work.

Active Rust HID observer capture completed after USB recovery from a user-reported
crash/reboot: 30 seconds, 5,861 reads, 5,794 pen frames across both panels, zero
framing errors, exact Python framing agreement. Live workers stayed active with
zero restarts and the boot ID did not change. Evidence:
`artifacts/touch-re-work/pen-rust-live-20261110-01/verification.json`.
Pstore is empty; a corrupted-or-unclean journal warning is consistent with an unclean shutdown but does
not establish its cause. This validates read-only Rust hardware framing, not
full Rust pen processing or precision. Further offline work can reuse this capture.

User feedback after this capture: hovering and drawing felt normal for Linux,
with shakiness still visible at edges and corners. Record this as the existing
Linux baseline, not a successful jitter fix. The observer did not change pen
processing. Edge/corner stability remains an open input-quality issue; this raw
HID capture has no paired output coordinates or ground-truth path for measuring it.

Offline Linux capture section check (2026-11-10): all 5,794 pen frames and
11,588 process/ready actions match Rust/Python exactly, including every parser
and info byte mutation and protocol update; zero parser errors on both report
families. Evidence: `pen-rust-live-sections-20261110-01/verification.json`.
Reproduce with `tools/duo2-pen-core/validate_live_sections.py`. Each family owns
a separate cold zeroed state, with antenna counts (60, 42) and ready masks from
the private speed-pause fixture. One ready probe per frame is checked; this does
not reproduce manager consumption, complete window draining, calibrated Linux
initialization, position output or jitter. The next native processing work is
position alpha/IIR and filter selection, followed by saved-corpus integration.

## Rust position filtering — 2026-11-10

`position.rs` now owns adaptive alpha guards, IIR state, filter selection and
transition blending. `kalman.rs` owns the finite four-state Kalman filter and
measurement/process noise. Configuration remains explicit caller data; there
are no model weights, calibration blobs, controller writes or uinput output
in these modules.

Host and Duo ARM64 checks match 90,000 alpha/IIR/selector/blend actions and
40,000 Kalman state updates, including the complete covariance matrix and
error-state preservation. Evidence: `pen-rust-position-20261110-01/` and
`pen-rust-kalman-20261110-02/`. The first Kalman attempt (`-01`) found decimal
JSON transport rounding on fractional binary64 coordinates, not a proven
matrix-algorithm mismatch. Its adapter now transports exact integer bit words;
retain the failed attempt as diagnostic evidence. All five Python reference
modules match their copies in the pinned standalone archive.

The fully combined Rust-stage 1,000-frame / 1,400-window replay matches the
existing complete JSON reference on both host and ARM64, with nonzero IIR,
selector, blend and Kalman calls. ARM64 evidence is the `kalman-prefix-1000.*`
and `arm64-prefix-verification.json` files under the passing Kalman directory.
The Duo retained boot ID `f3509085-7222-4b82-a40d-d53435ebd273`; all three input
workers remained active with zero restarts. Twenty-one Rust unit tests, fmt,
Clippy with warnings denied and Python adapter compilation pass.

This is still offline stage substitution with Python manager orchestration.
The Kalman summation contract follows the pinned Python reference, not a new
claim of native Android/Eigen bit equivalence. Existing edge/corner shakiness
remains open; no live input service or filtering configuration was changed.
Next native work includes post-filter offset correction and stationary jitter
restriction (`pen_position_correction.py`), remaining position reconstruction
and tracking/manager state, then explicit initialization/calibration and Linux
event output. The current saved recordings remain sufficient for those offline
ports; another physical recording is not required yet.

The full combined position/Kalman corpus validation subsequently passed all
seven recordings: 142,327 frames and 199,229 processing windows, comparing the
complete JSON result and requiring nonzero calls to each new position stage.
Evidence: `pen-rust-kalman-bridge-20261110-01/verification.json` and `summary.json`.
The earlier position-only run was stopped after five exact cases because this
completed run covers all its stages plus Kalman; its `superseded.json` records
that distinction. Do not report the partial run as seven completed cases.
Source and binary hashes are in `pen-rust-kalman-20261110-02/source-hashes.json`.
No further user input is needed for the remaining offline ports.

## Rust correction and edge geometry — 2026-11-10

`correction.rs` ports owned offset smoothing/deferred resets and stationary
jitter restriction. Host and Duo ARM64 match all 500 sequences / 100,000 actions,
including retained state and error outcomes. Dedicated tests preserve strict
counter activation, uint32 squared-distance overflow and deferred resets while
holding input. Evidence: `pen-rust-correction-20261110-01/`.

`geometry.rs` ports calibrated edge conversion/table selection and coarse/fine
position combination, including swap/flip handling and distinct candidate/output
updates at subtractive borders. Host and ARM64 match 33,072 cases. Evidence:
`pen-rust-geometry-20261110-01/`; source/binary hashes are in its
`source-hashes.json`. All three Python reference modules match the pinned archive.

The correction-enabled 1,000-frame / 1,400-window replay matches the complete
reference result on host and ARM64. The host geometry-enabled prefix also matches,
but only exercises combination (389 calls), not edge mapping/conversion. Leaf
case coverage and full-corpus edge coverage must be distinguished from that
prefix. Twenty-five Rust unit tests, formatting, Clippy and Python compilation
pass. Full-corpus validation is in progress at this checkpoint.

These are offline replacements inside Python orchestration, not a deployed
filter change. Calibration remains caller supplied. Existing edge/corner
shakiness is still an open live issue; these results establish agreement with
the bounded reference, not an improvement in real pen precision or Android
parity. Remaining native work includes angle/report processing, border/tracking
and manager flow, calibrated initialization and Linux event output.

Correction-enabled full replay now passes all seven recordings exactly. The
geometry-enabled speed-pause prefix also matches on ARM64. A separate 1,000-frame
multiedge prefix matches the complete original Python result on host and ARM64,
including 23 edge-mapping and 23 edge-conversion calls. Evidence:
`pen-rust-geometry-20261110-01/prefix-verification.json`, the saved ARM64 prefix
results/call counts, and `multiedge-reference-prefix.json`. All input workers
remain active with zero restarts and the boot ID is unchanged, as recorded in
`post-validation-health.txt`.

Final correction+geometry corpus result: all seven full recordings match exactly,
covering 142,327 frames and 199,229 processing windows. Rust handled 93,891 offset
updates, 93,891 jitter updates, 58,456 coarse/fine combinations and 7,906 edge
mapping/conversion calls. Evidence: `pen-rust-geometry-bridge-20261110-01/` complete
results, per-stage counts, `verification.json` and `summary.json`. The preceding
correction-only run also completed all seven cases successfully. This closes the
offline offset/jitter and edge/coarse-fine port validation, not live integration.
Existing captures suffice for the next angle/report and manager-state work.

## Rust angles and report interpolation — 2026-11-10

`angles.rs` now owns 79-sample circular median/IIR state, invalid-angle hold and
four-sample gap/interpolation behavior. `report_interpolation.rs` implements
finite XY/pressure interpolation and retained interpolation-mode transitions.
Clock access is injected; the offline bridge requests samples only when needed,
including the observed double-read branch. The existing Rust pressure smoother
now participates in full replay through an explicit previous-value snapshot.

Final host and ARM64 stage tests match 126,528 angle/report actions and clock
requests (66,728 JSON queries), plus 300 pressure sequences / 90,000 retained
updates. Evidence: `pen-rust-angles-20261110-02/` and
`pen-rust-pressure-retained-20261110-01/`. The earlier angle run (`-01`) passed
its original cases, but review found missing negative-zero pressure normalization.
The final revision normalizes it and expands the tests. The old corpus run was
stopped and marked superseded; only the `-02` corpus run can certify this revision.

The actual Python-to-Rust clock bridge passes 2,000 additional cases: 1,400 zero-
read paths, 562 one-read paths and 38 two-read paths, with matching state/results
and exactly 638 fixture-clock calls. Evidence: `pen-rust-angle-clock-bridge-20261110-01/`.
Clock-provider failure remains outside that offline bridge's tested contract.

The combined speed-pause prefix matches the entire original JSON result on
ARM64 (1,000 frames / 1,400 windows), with new stage call coverage but no clock
reads in that prefix. Final full-corpus validation is in progress. Twenty-nine
Rust unit tests, fmt, Clippy with warnings denied and Python compilation pass.
Pinned source verification and binary/source hashes are recorded alongside tests.

This is offline reconstruction equivalence. It does not deploy a Linux pen
filter, resolve existing edge/corner shakiness, or establish Android precision
parity. Remaining native work includes report/history scheduling, triangle and
border/tracking state, manager orchestration, calibration initialization and
Linux event output. Existing recordings remain usable; no new recording is needed
for these offline stages.

The final angle/report-enabled ARM64 multiedge prefix also matches the complete
original Python result (1,000 frames / 1,400 windows). It exercises 335 clock
reads, 412 XY/pressure interpolation calls, 1,536 angle smoothing calls and 746
angle interpolation calls, as recorded in
`pen-rust-angles-20261110-02/arm64-multiedge-verification.json`. Thus clock IPC
has both targeted branch tests and saved-recording integration coverage. The Duo
kept its boot ID and all three input workers remained active with zero restarts;
see `post-validation-health.txt`. No live daemon/configuration was replaced.

Final angle/report corpus validation passes all seven complete recordings:
142,327 frames and 199,229 processing windows. Rust handles
187,782 angle smoothing calls, 131,288 angle interpolation calls,
48,284 XY/pressure interpolations, 48,634 mode updates,
12,106 fixture-clock reads and 93,891 pressure-smoothing calls.
Evidence: `pen-rust-angles-bridge-20261110-02/verification.json`, `summary.json`,
complete results and per-recording call counts. The superseded `-01` run is not
reported as a complete corpus pass. This completes the current angle/report leaf
and pressure-smoothing integration stage; full native pipeline scheduling and
live Linux deployment remain pending. No additional recording was required.

### Native method-transition corrections — 2026-11-10

`transition_correction.rs` now owns triangle method selection, transition
statistics, retained triangle delta and interpolation-correction state. The
caller still supplies candidate tables, report state, mode, geometry and weight.
The implementation preserves signed32 geometry wrapping, binary32 distances,
unordered comparisons, strict 5/300 distance boundaries and ties-away rounding.
It also preserves raw byte flags, disabled-state retention, first-match counter
priority and partial state changes before invalid-weight errors.

Host and Duo ARM64 results match for 20,000 leaf cases and 80,000 stateful
actions (20,800 queries). Of the leaf cases, 2,522 produce a correction, 10,178
suppress it and 7,300 reject invalid weights. Stateful cases include 50,796
successful updates/selections and 29,204 errors with state snapshots checked.
The pure source modules match their pinned archive versions. Evidence lives in
`artifacts/touch-re-work/pen-rust-transitions-20261110-01/`, including query/result
streams, coverage, ARM64 comparison and source/binary hashes. Typed adapter
bounds are described in the crate README; this is not arbitrary-Python-input
compatibility. Thirty-two Rust unit tests, fmt, Clippy with warnings denied and
Python syntax compilation pass.

The all-stage host speed-pause prefix matches the entire original result for
1,000 frames / 1,400 windows, including 400 triangle updates and 792 retained
corrections. The ARM64 multiedge prefix also matches the complete original result (1,000
frames / 1,400 windows), with 363 triangle calls, 775 retained corrections,
335 clock reads and 23 edge conversions. The Duo kept its boot ID and all three
input services stayed active with zero restarts. Full corpus results follow below. No live input daemon has been replaced.

Final transition-enabled corpus validation matches all seven complete recordings:
142,327 frames / 199,229 processing windows, including 46,085
triangle calls and 94,369 retained-correction calls. Evidence:
`pen-rust-transitions-bridge-20261110-01/verification.json`, `summary.json`,
complete results and per-recording call counts. This completes the native
method-transition correction stage. Report/history scheduling, border/tracking
and manager orchestration, initialization/calibration and Linux event output
remain pending. The existing edge/corner shakiness has not been changed or
re-tested by these offline checks. No new recording was required.
