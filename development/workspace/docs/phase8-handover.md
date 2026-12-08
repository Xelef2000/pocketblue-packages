# Surface Duo 2 postmarketOS display handover

## Current state

The target is a Microsoft Surface Duo 2 (SM8350). The bootloader is unlocked
and must remain Fastboot recoverable. Do not rely on Qualcomm firehose, because
the Microsoft-signed programmer is unavailable.

**Current device state (2026-08-16):** Project Mu is restored in `boot_a` and
pmOS boots from the on-device ESP/root partitions. USB NCM SSH is working.
The current known-good EFI artifacts are `vmlinuz`
`d73355ecd0318d88ddd29cf7bd02567e7fbbf7f25ecabfff49531bf435b83451`
and DTB `815c80ef2bfada64279f3d41c1cf6a1b9866e9a0cd41e81763caef1667905282`.

Mainline Linux boots, mounts the postmarketOS rootfs, and USB NCM SSH works.
The left internal OLED produces stable native 1344x1892@60 Linux console
scanout and reaches the login prompt without frame-done timeouts.
The right panel is deliberately disabled until the left command-mode path is
working.

**Latest investigation (2026-08-16):** DSI host power-on now succeeds with
the realizable 46.666661 MHz internal pixel-clock request; the 700 MHz lane
clock is live and stock panel commands complete without transfer timeouts.
The interface-frame count advances and the user has observed brief
white/purple line corruption after boot, which is the first evidence of actual
pixel reception.  The deployed test kernel adds required
two-slices-per-DSI-packet support (`slice_per_pkt = 2`): DSI now reports the
expected single 1345-byte packet per line (two 672-byte slices plus the DCS
command).  The DPU ping-pong write pointer still remains at zero, so this
corrects transport framing but does not yet complete scanout; the user saw no
image in this test.

SSH when pmOS is booted:

```sh
sshpass -p pmos ssh -o PreferredAuthentications=password -o PubkeyAuthentication=no \
  -o ConnectTimeout=5 -o StrictHostKeyChecking=accept-new \
  -o UserKnownHostsFile="$PWD/artifacts/duo2-ssh-known_hosts" felix@172.16.42.1
```

The user is `felix`; the sudo password is `pmos`.

## Boot artifacts and recovery

The EFI System Partition is `/dev/sda8`, label `PMOS_EFI`, mounted at `/efi`.
The actual UEFI boot artifacts are `/efi/vmlinuz`, `/efi/initramfs`, and
`/efi/sm8350-microsoft-surface-duo2.dtb`. `/boot` is only rootfs storage.

Every test backs up the ESP artifact before replacing it. The deployed DTB
contains the working GPIO82 -> `mdp_vsync` pinctrl route; it is the known-good
post-TE-fix artifact named above.

For an unbootable EFI experiment with Project Mu installed, `fastboot boot`
cannot authenticate the Android-format TWRP image. Flash TWRP temporarily to
`boot_a`, use ADB to restore the EFI files, then restore the exact Project Mu
backup `/tmp/duo2-project-mu.img` (SHA-256
`2350861e7caa7de6497facfd584352ad59bff0a20acadd2156da559d5da31c24`):

```sh
fastboot set_active a
fastboot flash boot_a surfaceduo2-twrp.img
fastboot reboot
```

`set_active a` is needed if Fastboot has exhausted A's retry count; it changes
slot metadata only. TWRP touch does not work but ADB recovery does:

```sh
adb shell 'mkdir -p /mnt/pmos-esp && mount -t vfat /dev/block/sda8 /mnt/pmos-esp'
adb shell 'cp /mnt/pmos-esp/vmlinuz.pre-<test> /mnt/pmos-esp/vmlinuz && cp /mnt/pmos-esp/sm8350-microsoft-surface-duo2.dtb.pre-<test> /mnt/pmos-esp/sm8350-microsoft-surface-duo2.dtb && sync && umount /mnt/pmos-esp'
adb reboot bootloader
fastboot flash boot_a /tmp/duo2-project-mu.img
fastboot reboot
```

Wait for `adb devices` to show `recovery`; `adb wait-for-device` is unsuitable.

## Source and build

Kernel source is `linux-mainline-clean`, base commit
`2f1baf1fc8929e6c48370be543ad028ac7ad4131`; output is
`out/linux-mainline-duo2`.

```sh
make -C linux-mainline-clean O="$PWD/out/linux-mainline-duo2" ARCH=arm64 -j"$(nproc)" \
  CC=/nix/store/c491n6fvrc1lnc0ji5jqbrxz05xfx3cw-clang-21.1.8/bin/clang \
  LD=/opt/st/stm32cubeclt_1.19.0/st-arm-clang/bin/ld.lld \
  AR=llvm-ar NM=llvm-nm OBJCOPY=llvm-objcopy OBJDUMP=llvm-objdump STRIP=llvm-strip \
  Image qcom/sm8350-microsoft-surface-duo2.dtb
```

Key files:

- `drivers/gpu/drm/panel/panel-microsoft-elgin.c`
- `drivers/gpu/drm/msm/dsi/dsi_host.c`
- `drivers/gpu/drm/msm/dsi/phy/dsi_phy_7nm.c`
- `drivers/gpu/drm/msm/disp/dpu1/dpu_encoder_phys_cmd.c`
- `arch/arm64/boot/dts/qcom/sm8350-microsoft-surface-duo2.dts`

The downstream Microsoft reference is
`/home/felix/Documents/Projects/ubtouch/ubuntu-touch-kernel-duo2`.

## Android debugfs reference attempt (2026-08-15)

The purpose of this attempt was to enable the downstream DPU DRM debugfs
readers and compare a working Android DPU/DSI state against mainline. The
stock production Android kernel has neither `CONFIG_DEBUG_FS` nor `/dev/mem`,
so Magisk alone could not provide those registers.

### What was built

In the downstream kernel tree, `CONFIG_DEBUG_FS=y` was enabled in
`duo2_qgki_debug_defconfig`. The standalone `build-kernel.sh` was made usable
on this Fedora host with the repository's archived Android Clang 12 prebuilts:

- restore ignored `prebuilts/` from the parent revision (about 7.1 GiB);
- run with a clean environment, the Clang runtime library path, and
  `LOCALVERSION=`;
- use host `nproc` because the archived Android toybox lacks host libraries;
- add OpenSSL-3 compatibility guards to `scripts/sign-file.c` and
  `scripts/extract-cert.c` for the unused PKCS#11 ENGINE path.

The successful build has `CONFIG_DEBUG_FS=y` and exactly this kernel release:

```
5.4.233-qgki-c1-p-2023_501_24
```

The test boot image was constructed as Android boot-image v3 with the stock
12,528,706-byte ramdisk unchanged. The corrected test artifact is
`artifacts/android-debug/boot-debugfs-stock-release.img` (SHA-256
`db47b6d2c39d90f946abf685b520960749926d089a1b00c2f045f100a3fd4999`).

### Result and rollback

Two debug-kernel-only `boot_a` tests were made. The first had a debug
localversion and the second used the exact stock release above. In both cases
Android showed the power menu (so the Android display stack was alive) but
touch did not work; after a reboot the normal screen could remain black. Stock
`boot_a` was flashed back after each failure. No Qualcomm firmware partition,
`vendor_boot`, `dtbo`, `vbmeta`, or logical vendor partition was modified by
these tests.

The precise reason cannot be claimed solely from the release string: the
standalone output contains only 77 modules and does not supply the complete
module set from stock `vendor.img`. Stock `vendor.img` contains, among many
others, `msm_drm.ko` and `spi-hid.ko`; the latter is relevant to input. The
rebuilt kernel also has a different module-signing key unless the complete
matching Android packaging pipeline provides the signed module set. Therefore
**do not flash another kernel-only diagnostic image.**

### Current blocker and next valid route

The local `duo2_kernel_source` checkout is a Qualcomm kernel-only manifest. It
has `kernel/`, `device/`, `vendor/`, and prebuilts, but lacks the Android
product `build/` environment that assembles the full compatible module image.
The OTA payload contains no separate `vendor_dlkm` partition; its full vendor
module set is in `vendor.img`.

Before retrying debugfs, obtain/sync the matching Microsoft Android product
build environment, or otherwise establish a verified process that rebuilds and
packages the complete stock-vendor module set together with the kernel. The
result must be tested as one coherent Android image set. Do not modify
`vendor.img`, `super`, or logical partitions by hand without a byte-for-byte
rollback image and a verified pack/unpack process.

## Confirmed left-panel configuration

The left panel is Elgin C3 MP on DSI0/PHY0: command-mode OLED, 1344x1892 at
60 Hz, DSC 1.1, two horizontal 672x946 slices, 8 bpc/8 bpp, and 700 MHz lanes.
Its rails are L13C 3.0 V, L12C 1.8 V, L2B 3.07 V; the DSI controller uses L6B
1.2 V and PHY uses L5B 0.88 V. Reset is GPIO50, TE is GPIO82; stock clock-route
GPIO166 is high and GPIO167 is low.

The PHY requires an SM8350 v4.2 power sequencing guard before orphan PLL
preparation. With it, PHY0 locks at about 700 MHz and DCS commands work. The
panel driver uses the recovered MP command order: LP access/setup, DSC enable
and PPS, `0x74 05 00 34` QSYNC/external-trigger setup, TE enable, sleep-out
delay, then HS Display On.

This eliminated persistent framebuffer noise. The remaining visible symptom is
a brief flash followed by black; that must not be treated as first pixels.

## Current failure and evidence

DRM binds `DSI-1` to CRTC0 and accepts a 1344x1892 DSC fbcon framebuffer.
Every console damage commit then reports:

```text
vblank wait timed out on crtc 0
dpu_encoder_frame_done_timeout ... enc35 frame done timeout
_dpu_encoder_phys_cmd_wait_for_idle ... ret:-110
```

Diagnostic instrumentation reports:

```text
te state: rd_init:1892 rd_frame:7 rd_line:16918 wr_line:0 intf_frame:5
te state: rd_init:1892 rd_frame:0 rd_line:46586 wr_line:0 intf_frame:12
te state: rd_init:1892 rd_frame:0 rd_line:21806 wr_line:0 intf_frame:24
```

The interface frame count increases, so the DPU starts command frames. The
ping-pong write pointer stays at line 0 and no ping-pong completion interrupt
arrives.

`PP_DSC_MODE` is not an omitted SM8350 configuration step. Although the shared
PP code defines that legacy register, it assigns the PP DSC operations only on
DPU cores below 7; SM8350 is explicitly DPU 7.0. The downstream
Microsoft-derived SDE driver has the same below-7.0 feature gate. On SM8350,
the dedicated DCE/DSC blocks carry DSC enable and PP binding, and the live
capture has already verified their `DSC_CFG` and `DSC_CTL` programming.

Update (2026-08-15, kernel Image 1e0aa339): a read-only register capture on
hardware now **confirms the entire command-transfer datapath binding is
correct** and rules out the DSI stream config. Verified good on-device: DSI DSC
stream (widebus=1, WC=673, STREAM0_TOTAL 224x1892, slice 672), INTF_CONFIG2
compression, CTL bindings (INTF_1 + DSC_0/DSC_1 merge; no merge_3d is correct
for DSC merge), and the full source pipe SSPP_8 -> 2 mixers(672) -> 2 PP ->
2 DSC -> INTF_1. Crucially `underrun=0` with `wr_line=0`: the DPU never emits
**line 0**, so the break is at the *start* of the pixel-fetch / DSC-emit
handshake, not the datapath wiring, PHY, rails, or panel DCS init. See
`docs/phase8-display-analysis.md` "Live hardware capture" for the decoded dump
and the remaining DSC-block / DSI-FIFO / SSPP-fetch suspects.

## Already tested

- Pixel-clock and DSI-rate variations: no visual change.
- Interface TE, legacy ping-pong tearcheck, and primary/external/internal DPU
  VSYNC selectors: same completion timeout.
- Downstream-style tearcheck (`hw_vsync_mode = 0`, timeout height `0xfff0`):
  boots but does not resolve timeouts.
- GPIO82 muxed as `mdp_vsync`: confirmed at runtime, but a static DTB route
  combined with the timing test prevented pmOS USB startup. Restored via TWRP.
- Downstream `RPMH_LN_BB_CLK3` external-trigger-clock vote: also prevented USB
  startup. Restored via TWRP.
- Failed clock/DTB boots left no pstore record.

The unsafe GPIO82 and external-clock patches were removed from source. The
tearcheck experiment and live-counter diagnostic remain. The detailed running
record is `docs/phase8-display-analysis.md`.

## Recommended next work

A full on-device DPU register snapshot (2026-08-15) has proven the entire
pipeline is configured byte-for-byte like downstream and all clocks run, yet the
DSC yields no output. **Register configuration is no longer the suspect.** Focus
on non-config causes (see `docs/phase8-display-analysis.md`, "Full DPU register
snapshot"):

1. ~~MDP core-clock vote.~~ **Tested and rejected 2026-08-15:** forcing the MDP
   clock to its 460 MHz max via core_perf debugfs did not help (`wr_line:0`,
   timeouts continue). Not a clock/bandwidth shortfall.
2. ~~Enable/flush/trigger sequencing.~~ **Tested and rejected 2026-08-15:**
   live CTL tracing proves each failed commit executes PREPARE, the two-level
   INTF/DSC flush (`INTF_1=0x2`, `DSC_0+DSC_1=0x3` on modeset), then START.
   Details are in `phase8-display-analysis.md`.
3. ~~DSC/fetch/blend/tearcheck register config.~~ **All verified correct from
   the snapshot 2026-08-15** and byte-identical to downstream: CTL_LAYER blend
   (SSPP_DMA0 @ stage 1), CTL_FETCH_PIPE_ACTIVE (SSPP_DMA0 in fetch set), and
   INTF tearcheck/external-TE (`SYNC_CONFIG_VSYNC`, `vsync_count=162`,
   `MDP_VSYNC_SEL=GPIO_0`). Source-level register analysis is now exhausted -
   nothing in mainline's DPU/DSI programming diverges from downstream.

**ROOT CAUSE FOUND (2026-08-16): panel TE (GPIO82) was never routed to the MDP.**
Live check showed `pin 82 (GPIO_82): UNCLAIMED` - the DTS had no TE pinctrl at
all. Fix: added an `mdp_vsync` pinctrl state (GPIO82 -> function `mdp_vsync`)
referenced from the panel node `pinctrl-0`, matching mainline `eliza-mtp.dts`.
DTB `baf387f1` deployed (backup `...dtb.pre-te-mdpvsync` = `194e870a`); kernel
unchanged. USB survived; GPIO82 now claimed by `ae94000.dsi.0` as `mdp_vsync`.

**Result:** the pixel datapath now moves - `wr_line` 0->12, DSC
`ENC_OUT_STATUS` 0x0->0x3 (producing output), `dsi_isr` 21236->0 (no more error
churn). See `docs/phase8-display-analysis.md` "ROOT CAUSE FOUND".

**Remaining:** mid-frame stall at ~line 12 (frame-done still times out, no DSI
errors) = DSI->panel backpressure. Next: probe DSI controller state at the
line-12 stall; revisit DSI HS/pixel rate and panel DSC PPS now that TE works
(the old "DSI-rate: no change" tests predate this fix). Keep the right panel off.

Useful capture with no rebuild: stock frame-done timeout calls
`msm_disp_snapshot_state()` on first timeout; read
`/sys/class/devcoredump/devcd*/data` within ~5 min. Copies:
`artifacts/phase8-dpu-snapshot/devcd1.txt` (pre-fix),
`.../devcd-te.txt` (post-fix).

The deployed kernel is Image `1e0aa339` (read-only diagnostics; boots pmOS/USB
normally). Baseline backup on the ESP is `vmlinuz.pre-duo2diag` (`637da248...`).
Always deploy through `/efi`, save a uniquely named backup first, and keep the
right panel off until stable pixels exist on the left.

## Latest result (2026-08-16)

The deployed kernel is the stock-D-PHY / exact-C3-init / **vendor-PPS** build
(`3b7b0a3a...`; backup from the failed alternative is
`/efi/vmlinuz.failed-matching-pps`).  It can briefly draw a white/red grid
after the framebuffer hand-off but then goes black.  Sending mainline's
generated PPS (`58ccfef9...`) removed even that brief grid, so it was rejected
and reverted.  Keep the vendor PPS as the baseline and reconcile mainline's
DPU DSC parameters to it in the next experiment.

## Resolution — stable display (2026-08-16; supersedes older blocker notes)

Stable scanout was achieved by changing the DSI pixel clock from 46,666,666 Hz
to **116,666,667 Hz**, while retaining the 700 MHz lane rate, exact Microsoft
D-PHY timing, vendor PPS, one DSC encoder/two soft slices, GPIO82 TE routing,
timer0 tearcheck trigger, and post-reset null insertion. This matches the
downstream clock calculation `lane_rate * lane_count / uncompressed_bpp`.

Live evidence after boot:

```
DSI configured HS rate 700000000, pixel rate 116666667
final DSI6G minor=0x20050000 MDP_CTRL2=0x110006
CMD_CMP=0x39003901 CMD_CMP2=0x2a0 NULL=0x1
GPIO82 TE transitions in 250ms: 12
delayed panel status ret=0 power=0x9c
```

The device displayed the complete Linux boot log and stable login screen; no
frame-done or kickoff timeout appeared. EFI recovery copies are
`/efi/vmlinuz.known-good-display` and
`/efi/sm8350-microsoft-surface-duo2.dtb.known-good-display`, with hashes listed
in `docs/phase8-display-analysis.md`. DCS brightness is also confirmed through
the standard backlight class over the stock 0-2047 range: a live
589 -> 256 -> 589 test visibly changed brightness without disturbing scanout
or panel power mode `0x9c`. The brightness-test kernel is SHA-256
`8817a777c9987c9bad962c1f1bb810f1e6b5502a8818b4e58a803f40d612fb36`.
This result moved the work beyond first-pixel debugging; the later completion
section records blank/unblank, runtime power-down, 90 Hz, and suspend/resume.

Blank/unblank is now clean. The deployed DTB selects physical GPIO82 TE via
`mdp_vsync_p` instead of the temporary free-running `timer0`; this eliminated
recurring rectangular DSC corruption after resume. The panel driver also
holds DCS brightness at zero until the first valid frame, eliminating the
single full-screen uninitialised-GRAM flash. Two five-second fbdev power-down
cycles returned cleanly with power mode `0x9c` and no underruns/timeouts.
Current kernel/DTB SHA-256 values are respectively
`e6340b1e5d02fe0fe6b03dc06705c3baabe5f8457f21ca9b10cb74f6eb5d569f` and
`bfe62d90bd0c55840de6b9070bb3593d7f4d4fd324bd363f847aa4686f468404`.

Runtime power-down is verified as well: all DSI link clocks gate to zero,
exclusive panel regulator votes drop to zero, shared rails release one display
vote, and all votes restore on a clean unblank. A nonfatal CTL_START
`encoder is disabled` shutdown message remains for cleanup, but underrun and
frame-timeout counters stay at zero.

## Phase 8 completion: 90 Hz and suspend/resume (2026-08-16)

The left panel now boots cleanly at the stock MP 90 Hz timing: DCS `0x76=1`,
760 MHz lanes, 126,666,667 Hz DSI pixel clock, and unchanged DSC/PPS/D-PHY
values. DRM's active state reports 1344x1892 at 90 Hz and the panel remains in
power mode `0x9c` without display errors. This is a controlled 90 Hz boot;
runtime 60/90 mode switching is not yet exposed.

Suspend initially had no usable wake source. The fix was to enable
`pon_pwrkey` and `pmk8350_rtc` in the Duo 2 DTS and build
`CONFIG_POWER_RESET_QCOM_PON` plus `CONFIG_RTC_DRV_PM8XXX` into the kernel.
Linux now exposes `pmic_pwrkey` and a working PMIC `/dev/rtc1`. Timed s2idle
and deep-suspend cycles both resumed, restored the 90 Hz panel and brightness,
kept USB SSH manageable, and logged no DSI/DPU timeout or underrun.

Deployed build 105 hashes are kernel
`e7de17939d70a9d7c1f1c41d2ea81610b7a52024a5ca3580e6ae4a486652eef8`
and DTB
`39d7e20c10596ce2a2dfa00928de769668a8c76b7532733451ae6a3142f0f944`.
The exact stable 60 Hz build 103 pair is saved in `artifacts/` for rollback.

## GDM-to-user-session handover and Plymouth (2026-08-24)

A later regression left the display on GDM's gray framebuffer after login.
Mutter logged repeated `drmModeAtomicCommit: Invalid argument`. DRM atomic
tracing identified the exact rejection: `plane-1` (and subsequently
`plane-0`) was `switching CRTC directly`, which DRM core rejects with
`-EINVAL`. The saved user `monitors.xml` listed `DSI-2` before `DSI-1`, the
opposite of GDM's hardware enumeration, so the new compositor tried to swap
the two already-active primary planes between CRTCs. Reordering the saved
configuration to `DSI-1`, then `DSI-2`, preserved the same left/right layout
and eliminated the rejected commits. A cold-boot login completed with zero
page-flip, direct-switch, or atomic-check failures.

Tests with XR30 versus XR24 and Qualcomm UBWC versus linear buffers did not
change the failure and were discarded. No format-specific Mutter workaround
is required.

Plymouth was installed and starting successfully, but the device command line
explicitly requested framebuffer diagnostics with `console=tty0`, `rd.info`,
and `loglevel=7`, while removing `quiet` and `splash`. The live system and
device package now use `quiet splash loglevel=3 rd.systemd.show_status=auto`,
retain only the `ttyMSM0` serial console, and display the Plymouth animation
during boot.
