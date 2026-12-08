# Phase 10 — Touchscreens

## Hardware inventory

Stock DTBO overlay 11 describes one Microsoft D6 controller serving the
digitizer assembly for both displays:

| Item | Stock description | Mainline mapping |
| --- | --- | --- |
| Transport | `compatible = "hid-over-spi"` | Microsoft HID-over-SPI protocol |
| Bus | `qupv3_se4_spi` | `&spi4`, QUPv3 SE4 at `0x990000` |
| Chip select | 0 | `reg = <0>` |
| Bus rate | 32 MHz | `spi-max-frequency = <32000000>` |
| Interrupt | TLMM GPIO84, falling edge | `IRQ_TYPE_EDGE_FALLING` |
| Reset | TLMM GPIO8 | asserted low, deasserted high |
| Supply | PM8350C L3 | `&vreg_l3c_3p0` in the current device DTS |
| HID descriptor address | 1 | `hid-descr-addr = <1>` |
| SPI pins | GPIO20–23, function `qup4` | GPIO20–23, function `qup4` |

The single HID transport may expose multiple HID collections or report IDs
for the two panels. The recovered Microsoft transport header explicitly names
separate right- and left-screen heat-map report IDs, which further supports a
single controller rather than two SPI devices. The actual input collections,
ranges, and transforms must be read from the live HID report descriptor after
enumeration.

## Driver gap

The current mainline tree contains the protocol definitions used by Intel THC
HID-over-SPI hardware, but no generic SPI-controller transport driver that can
bind to a DT node with `compatible = "hid-over-spi"`. The older Duo 2 kernel
at `ubtouch/ubuntu-touch-kernel-duo2` contains Microsoft's GPLv2 generic
`drivers/hid/spi-hid` implementation (about 2,200 lines). It is the practical
bring-up base, but needs forward-porting to current HID, SPI, PM, and tracing
APIs before it can be proposed upstream.

## Current bring-up status

The recovered transport is now built into the mainline test kernel together
with `CONFIG_SPI_QCOM_GENI` and `CONFIG_HID_MULTITOUCH`.  Its asynchronous
hard-IRQ input path has been converted to a synchronous threaded IRQ path so
that it is compatible with current SPI-controller locking and sleep rules.
The legacy protocol revision remains in use: this device implements the
pre-release (~0.99) format rather than the completed HID-over-SPI v1 packet
format.

The transport blocker was resolved on 2026-08-17. A Project Mu MMIO snapshot
and a second review of the stock overlay showed that QUPv3 SE4 uses
**GPIO20--23 / `qup4`**, not GPIO16--19. GPIO23 is the fourth SPI pin and is
not a separate touch sleep/enable signal. After correcting the device tree:

* QUPv3 SE4 at `0x990000` accepts the SPI protocol and generates controller
  interrupts.
* The D6 enumerates as HID `045e:0c1d`, supplies its complete report
  descriptor, and continuously sends heartbeats from internal devices 1 and
  2. The zero-filled SPI-header blocker is closed.
* GPIO84 produces falling-edge interrupts and PM8350C L3 is enabled at
  3.008 V during probing.
* The compound descriptor is classified by HID core as `HID_GROUP_GENERIC`.
  An exact SPI `045e:0c1d` match was therefore added to `hid-multitouch`.
  It now binds and exposes a stylus plus two independent touch collections
  (`event2` and `event3`).

Contact scanning was activated on 2026-08-17, and an open userspace decoder
now converts the raw heat maps into standard Linux uinput touchscreen events.
Diagnostic logging
normally sees vendor reports `0x2e`, startup reports `0x31`, and heartbeats
`0xfe`. In scan mode, touching the displays additionally produces the expected
right `0x0a` and left `0x3c` heat maps. The descriptor's simple direct-pointer
reports `0x40` and `0x42` have not been observed.

The live 1,651-byte report descriptor is archived at
`artifacts/phase10-touchdiag/d6-report-descriptor.bin` (SHA-256
`b81204e1d385f647188246757365dbca908f204d517826db1f77053ad47a2ae8`).
It describes both direct contact inputs (`0x40`, `0x42`) and the right/left
raw-heat families (including `0x0a`, `0x3c`). Vendor features `0x05` and
`0x41` control the right and left report modes. The earlier conclusion that a
normal two-byte value `2` was the usable scan mode was incomplete: it produces
only 434-byte status frames. Reverse engineering
`libsurfacetouch_c1.so` showed that stock attach sends value `1` in a fixed
**186-byte** feature buffer (`05 01` or `41 01`, then zero padding). Starting a
collector first, setting value `2` with the normal two-byte report, and then
sending those stock-sized value-1 reports starts the real 776-byte heat stream.
The asymmetric `2 -> 1` transition is required to re-arm streaming without a
controller reboot.

A 20-frame-per-panel mode-2 capture is archived under
`artifacts/phase10-touchdiag/d6-heat-capture-2`. The 1,000-byte HID frame is:

* one-byte report ID and two-byte scan counter;
* a 776-byte declared outer payload;
* a 646-byte heat record containing a 16-byte header and 630 one-byte samples;
* a 123-byte auxiliary/metadata record; and
* unspecified padding after the declared outer payload, which must be ignored
  (it can contain stale controller data).

The metadata declares a **21 x 30** sensor matrix. Samples are x-major: 21
columns of 30 y samples. Idle values are approximately 180--181 and a finger
creates a connected downward blob. A 240-frame transform dataset is archived
under `artifacts/phase10-touchdiag/d6-heat-transform-10`. It proves that both
panels use the same native transform: physical top-left is low X/low Y and
physical bottom-right is high X/high Y, with no swap or inversion.

`scripts/d6-touch-uinput.py` is a dependency-free prototype that performs the
proven feature transition, segments connected heat blobs, tracks slots between
frames, and creates separate 1344x1892 left/right direct-touch uinput devices.
A live test exposed them as `event4` and `event5`; udev set
`ID_INPUT_TOUCHSCREEN=1` for both and, with 16 px/mm axis resolution, derived
physical sizes of 83x118 mm. Preserved journal output recorded smooth
drags across each panel and clean contact releases. Two stable simultaneous
contacts were validated independently on both panels. Corner testing reached
approximately X=0.025--0.975 and Y=0.017--0.983 on each panel.

After the two DRM connectors were grouped as one `2x1` tiled monitor,
`90-surface-duo2-touch-output.rules` was updated to keep the physical heat-map
topology out of the compositor. Both virtual touchscreens use the standard udev
`WL_OUTPUT=DSI-1`, which is Mutter's representative connector for the combined
monitor. Standard `LIBINPUT_CALIBRATION_MATRIX` values map the left source into
normalized X `0..0.5` and the right source into `0.5..1`. The live udev
properties and touch placement/direction were verified on both panels; the
single combined pen required no mapping change.

The first deep-suspend test entered suspend successfully after scheduling it
outside the blocking SSH PAM session. Repeated short power presses did not
restore USB/SSH, so touch-after-resume is not yet validated. Resume reliability
and the production-quality D6 driver are tracked in Phase 30.

The current deployed Image is
`c72820627c5f40c6cb1383bb4a9ad3a4d6bf48407ed6f15960b72a125b346dab`.
The corrected DTB is
`b082cfded128a1add842160dd72c989ad1d5a5e2356f80254199b53d5c52ed67`.
This Image includes `CONFIG_INPUT_UINPUT=y`, built-in backlight/panel support,
and the SPI-HID output-length fix. Pinning `CONFIG_BACKLIGHT_CLASS_DEVICE=y`
is required: leaving it modular silently forces the Elgin panel driver to a
module, while this EFI deployment installs only the kernel Image.
The previous Image is archived at
`artifacts/phase10-touchdiag/kernel-rollbacks/vmlinuz.pre-spihid-output-fix-32de3434`.

### Negative-test matrix

The following hypotheses were tested during transport and contact bring-up:

| Test | Result |
| --- | --- |
| QUPv3 SE4/SPI4 versus SE3 | SPI4 transfers; SE3 reports `Invalid proto 2`, as expected for its UART firmware |
| 32 MHz versus 1 MHz | No change; baseline restored to the stock 32 MHz |
| Mainline CS toggle bit versus the old vendor bit position | No change; baseline restored to current-mainline semantics |
| Per-transfer SE-DMA versus forced FIFO | No change; forced-FIFO diagnostic removed |
| Normal Linux D3-to-D0 initialization versus preserving firmware state | No change; handoff diagnostic removed |
| GPIO16--19 / `qup3` versus stock GPIO20--23 / `qup4` | GPIO20--23 fixed the zero response and enabled full HID enumeration |
| `hid-generic` versus an exact `hid-multitouch` match | Two panel collections now bind correctly, but the controller still emits no contacts |
| Normal reset versus preserving Project Mu state | Identical descriptor, heartbeat, and management traffic; no contacts |
| Reset during early probe versus late unbind/rebind after both panels are initialized | Identical traffic; probe ordering is not the blocker |
| Root evdev reads of both panel nodes | Aligned 24-byte reads block normally but receive no events |
| HIDRAW GET of feature `0x05`/`0x41` | Exposed and fixed a transport `raw_request()` bug: SPI-HID carries the ID separately, so the driver must prepend it to the returned HID report |
| Feature mode `0` | Default after reset; management traffic and heartbeats continue, but touches emit no contact data |
| Two-byte feature mode `1` | Latches but emits no direct or heat contacts; this was not equivalent to stock's padded attach command |
| Two-byte feature mode `2` | Latches and emits 434-byte status frames; it prepares the proven transition but is not itself the heat stream |
| Two-byte mode `2`, then stock 186-byte mode `1` | Proven attach sequence; emits true 776-byte heat records inside the 999-byte HID reports |
| Open uinput bridge | Both panels enumerate as independent Linux touchscreens and emit smooth single-contact motion and release events |

The synchronous read itself matches Microsoft's 2022 HID-over-SPI proposal:
a five-byte read-approval transfer followed by a four-byte receive transfer,
with chip select held between them.  This makes report parsing, coordinate
mapping, and the HID descriptor irrelevant until the electrical/controller
response is nonzero.

### Project Mu control test

Project Mu ships `SurfaceTouchHidDxeV2` and `TouchControllerInitDxe`.  Binary
strings show explicit controller reset/power-up, unlock, flush, read-approval,
and input-response paths, including a reset timeout longer than 400 ms.
Project Mu has no convenient built-in touch UI, so a standalone ARM64 UEFI
application was added at
`Platforms/SurfaceDuo2Pkg/Application/TouchDiag`.  It enumerates
`EFI_ABSOLUTE_POINTER_PROTOCOL`, polls every handle, gives a direct GOP color
indication, and writes a fixed result record to the ESP.

The control test passed on 2026-08-17:

* Project Mu exposed **three** absolute-pointer handles (probably the two touch
  collections plus ConSplitter's aggregate handle).
* Touching the displays changed the GOP between blue and magenta and produced
  **134 successful pointer events** during the 30-second sample.
* The last recorded position was X=538, Y=798; the final poll returned
  `EFI_NOT_READY`, which only means the queue was empty at that instant.
* The application result is `/efi/touchdiag-result.bin`; its tested EFI binary
  SHA-256 is `240acf66dff8044a41a1a29be706bc029096980ca608db1090cc461f56c23819`.

This proves the controller, physical SPI bus, interrupt, power/reset wiring,
and Project Mu's touch firmware path are functional. Linux now matches the
transport framing as well. It does not prove that Mu and stock Android select
the same D6 reporting mode.

### Stock Android control path

The 2023.501.541 OTA vendor image was extracted locally under
`artifacts/android-stock-2023.501.541/vendor-root`. It establishes an important
distinction: touch works with the stock Android kernel, while the earlier
no-touch Android test used our custom kernel.

Stock Android contains:

* `bin/hw/vendor.surface.touchpen@1.3-service`, which opens the HIDRAW device
  and SPI-HID sysfs controls;
* `lib64/c1/libsurfacetouch_c1.so`, proprietary C1 touch middleware;
* `lib/modules/5.4-gki/spi-hid.ko`, built for the exact stock kernel; and
* controller-update firmware under `firmware/cfu/hid/touch/0C1D`.

Debug symbols and service behavior show that the daemon receives raw heat-map
reports, loads `libsurfacetouch_c1.so` for PID `0x0c1d`, and creates a synthetic
`surface_touchscreen` through Linux `uinput`. In other words, direct contact
reports `0x40`/`0x42` are not necessarily stock Android's normal data path.
Linux has two viable approaches:

1. Prefer a D6 feature/report-mode command that enables its descriptor-defined
   direct multitouch reports, allowing normal `hid-multitouch` operation.
2. If the firmware only provides usable heat maps, implement an open Linux
   decoder or, as a local research fallback, run the proprietary Android
   middleware in a Bionic/HIDL compatibility environment.

Copying `libsurfacetouch_c1.so` alone into postmarketOS will not work: it is an
Android/Bionic library with Binder/HIDL dependencies and it still requires the
daemon, HIDRAW control path, and incoming heat frames. Its redistribution
rights are also unknown, so it must not be added to pmaports without explicit
permission.

The generic upstream proposal uses
`"microsoft,g6-touch-digitizer", "hid-over-spi"`; the device tree uses that
specific compatible while retaining the generic fallback for the recovered
driver.

## Bring-up sequence

1. Forward-port the recovered generic transport and enable it built-in. (Done.)
2. Add SPI4, pinctrl, reset/IRQ, regulator, and child-device DT nodes. (Done.)
3. Verify touch through Project Mu as a hardware/firmware control. (Done.)
4. Reverse-engineer the Project Mu controller initialization/unlock/flush
   sequence and resolve the all-zero SPI response. (Transport resolved.)
5. Boot with diagnostic logging and verify descriptor enumeration without
   touching input-policy transforms. (Done.)
6. Enable HIDRAW, repair GET_REPORT reconstruction and output-length handling
   in SPI-HID, and reproduce the stock-sized `0x05`/`0x41` attach command.
   (Done.)
7. Capture complete right `0x0a` and left `0x3c` heat frames and determine
   dimensions, sample format, frame metadata, and coordinate transforms.
8. Implement an open heat-map-to-multitouch decoder and feed its contacts
   through a normal Linux input device; keep the proprietary C1 middleware as
   a local research reference only. (Prototype done.)
9. Capture `hid-recorder`/`evtest` data for both physical panels and derive
   per-collection output mappings.
10. Validate multitouch, edge coordinates, suspend, and resume.
