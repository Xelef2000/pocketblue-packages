# Phase 11 — Hinge and posture sensors

## Stock architecture

Surface Duo 2 does not expose a discrete AP-connected hinge-angle IC. The
stock Qualcomm Sensor Subsystem running on SLPI publishes a virtual
`hinge_angle` sensor and derives posture from sensors on both rigid halves.

Android evidence from the 2023.501.541 image and Phase 0 log capture:

* Sensor HAL exposes `Surface Hinge Angle Non-wakeup` and
  `Surface Hinge Angle Wakeup` as Android sensor type 36, handles 363 and 364.
* A captured event reported 175 degrees; the touch service forwarded subsequent
  angles to both D6 digitizers.
* `sns_hinge_angle.proto` defines a 0--360 degree virtual sensor configured
  with two rigid-body IDs. Zero is closed with like surfaces touching, 180 is
  flat, and 360 is folded fully back.
* `sns_fold` and `sns_posture` run inside Qualcomm SEE/SLPI. Posture consumes
  fold, gravity, and gyro streams at a default 10 Hz and applies a 300 ms report
  delay plus a two-degree hinge-angle change threshold.

The relevant physical SLPI sensors are:

| Device | Stock attachment | Role |
| --- | --- | --- |
| `ak0991x_0` | I3C instance 2, dynamic address 30, SLPI IRQ 119 | magnetometer on rigid body 0 (display) |
| `ak0991x_1` | I3C instance 1, dynamic address 40, SLPI IRQ 187 | magnetometer on rigid body 1 (keyboard/second half) |
| `bu52053nvx_0` | SLPI GPIO/IRQ 38 | Hall near/far endpoint input, hardware ID 0 |
| `bu52053nvx_1` | SLPI GPIO/IRQ 80 | Hall near/far endpoint input, hardware ID 1 |

The Hall IRQ numbers belong to the Sensor Low-Power Island and are not AP TLMM
GPIO numbers. The two AK0991x rigid-body assignments and the `sns_fold` /
`sns_posture` registry groups show that hinge angle is a fused SLPI result,
not a raw Hall measurement.

Later two-SUID validation maps the endpoints physically: SUID
`003335303235204c:4c4148204d484f52` is the fully-closed endpoint, and SUID
`003335303235204c:4c4148204d484f53` is the fully-folded-back endpoint. Each
reported both its near transition and its return to far while the other SUID
remained unchanged.

Stock posture ranges intentionally overlap to provide hysteresis:

| Range | Degrees |
| --- | ---: |
| closed | 0--1 |
| peek | 1--35 |
| concave/book | 30--145 |
| flat | 135--225 |
| convex | 215--339 |
| fully folded back | 320--360 |

Higher-level Android posture policy additionally distinguishes read, compose,
tent, brochure, and left/right variants using gravity and gyro data. Linux
should expose measurements and stable low-level states while keeping UI and
workspace policy in userspace.

## Mainline blocker

The SM8350 mainline DTS contains the standard SLPI PAS remote processor, GLINK,
QRTR, FastRPC, and matching 21 MiB reserved-memory region at `0x88200000`.
The Duo 2 board DTS deliberately leaves it disabled because the first firmware
start caused an immediate device reset. The stock and mainline reserved-memory
base and size match, so the remaining blocker is SLPI firmware/PAS/service
bring-up rather than identifying the sensor hardware.

The locally assembled, proprietary `slpi.mbn` has SHA-256
`ccf18f4d1aa27b17c64eca12a913897be4a150c313c1ed2e83ce8a5995e25cde`.
Review found that the Phase 6 extraction had omitted `slpius.jsn`, even though
it is present in the backed-up stock `modem_a` image and Android's PD mapper
loads it. It is now recovered with SHA-256
`6a268046f75e29fa5e6723c5d8b1eafc4d2b4254b37f38677f17031fe97f1f72`.
It describes `msm/slpi/sensor_pd`, instance 90; mainline's in-kernel PD mapper
also already knows both `msm/slpi/root_pd` and `msm/slpi/sensor_pd`.

The matching stock `dsp_a` filesystem has now been recovered under
`artifacts/phase6-recovery-2023.501.541/hexagonfs/sdsp/`. It contains
`fastrpc_shell_2`, the four sysmon/stability skeleton libraries, and the two
stock map files required by the SLPI sensor protection domain. The complete
stock `/vendor/etc/sensors` reference set (149 files) is preserved locally at
`artifacts/phase6-recovery-2023.501.541/sensor-reference/sensors/`; these are
proprietary reference artifacts and must not be committed to pmaports.

The recovered protocol provided the initial client shape, but the live firmware
uses a different request ABI than the shipped hinge proto suggests:

* discover SEE datatype `hinge_angle`;
* the shipped proto suggests message ID 512 with
  `sns_hinge_angle_config.rigid_body = [0, 1]`;
* the running Duo 2 firmware rejects that request with
  `SNS_STD_ERROR_NOT_SUPPORTED` and instead accepts the standard on-change
  request, message ID 514;
* decode message ID 1025 as `sns_std_sensor_event`, whose first float is the
  angle in degrees and whose status is the sample accuracy.

`libssc` 0.4.4 already supplies the QMI SSC transport, SUID discovery,
attribute discovery, and standard event decoder shape. It does not expose the
Microsoft hinge sensor, so a small hinge sensor class is still needed. Runtime
testing established that its request must use the standard on-change message
514 rather than the hinge-specific message 512 described by the recovered
proto.

That class is now implemented as the local pmaports patch
`temp/libssc/0002-add-hinge-angle-sensor.patch`. It adds
`SSCSensorHinge`, sends the message-514 on-change request, decodes message 1025
into angle plus accuracy, and exposes it through
`ssccli --sensor hinge`. The modified library and CLI compile and link cleanly
in the Ubuntu `db_mu` environment. The upstream no-service test passes; mock
service tests cannot create their QRTR socket inside that container. The
validated aarch64 Alpine package is `libssc-0.4.4-r55.apk`; it is installed on
the Duo 2 and produces live hinge-angle events.

## Controlled SLPI diagnostic

Review of the earlier Phase 6 diagnostic found that its auto-boot suppression
was added to `qcom_q6v5_adsp.c`. SM8350 SLPI is handled by
`qcom_q6v5_pas.c`, so that change never suppressed SLPI auto-boot. This
explains why merely enabling the node could still reset the device before
userspace.

The current local diagnostic instead adds an explicitly temporary
`qcom,no-auto-boot` property to the PAS driver and enables it only on the Duo 2
SLPI node. The node should therefore register in `/sys/class/remoteproc` while
remaining offline until an explicit sysfs `start`. FastRPC and the Qualcomm PD
mapper are also built in. This property is a bring-up aid, not yet an accepted
upstream binding, and should be removed once SLPI is safe to auto-start.

The diagnostic build completed with:

* Image SHA-256 `0fbee5895c274f55a84ffe32ac8114b2c4b151dd9b9f851f0cf161639482ea39`
* DTB SHA-256 `9becd6b8215d583212e861bcc089b6c319a3eb0a85c541fbaddc6f75cf1351d2`

This pair is deployed. Linux reached userspace normally, `remoteproc0` appeared
as `slpi`, and it remained `offline` as intended. The pre-start boot log is
saved as `artifacts/phase11-slpi-gated-baseline-dmesg.txt`. A manual start then
loaded the matching 7,327,826-byte `slpi.mbn`; SLPI remained `running`, the
phone did not reset, `/dev/fastrpc-sdsp` appeared, and QRTR published the
Snapdragon Sensor Core as service 400 on node 9. This resolves the previous
remoteproc-reset blocker.

The hinge-enabled CLI reaches that SSC endpoint and receives successful QMI
control replies, but currently times out while polling the `registry` sensor.
A temporary stock `hexagonrpcd 0.4.0-r3` run showed why: SLPI requests
`/vendor/etc/sensors/sns_reg_config`, `sns_reg_version`, and directory
enumeration through reverse FastRPC. The recovered files are now installed in
the documented HexagonFS layout at
`/usr/share/qcom/sm8350/Microsoft/surface-duo2/` (`dsp/sdsp`,
`sensors/config`, `sensors/registry`, and `sensors/sns_reg.conf`). The stock
daemon still reports `Function not implemented` for directory operations.
The deployed local `temp/hexagonrpcd` build tracks PR #21 and carries the
required `apps_std` directory operations, `sns_reg_version` path correction,
stock `sns_registry` property interface, and persisted-registry write path.

### Registry and AK0991x DIAG bring-up

The PR #21-based daemon, with the local sensor-registry read/write patches,
now completes the stock registry generation flow. It must start immediately
after `/dev/fastrpc-sdsp` appears; delaying it until after SLPI sensor-PD
startup causes physical drivers to miss their initial registry SUID. The
working diagnostic order is:

1. start the DIAG router and install the message masks;
2. start SLPI;
3. poll for `/dev/fastrpc-sdsp` (normally two 10 ms iterations);
4. start `hexagonrpcd` immediately.

The generated files under
`/usr/share/qcom/sm8350/Microsoft/surface-duo2/sensors/registry/` include both
AK0991x instances. Representative parent, platform, placement, orientation,
magnetometer, and platform-config files are byte-for-byte identical to the
matching stock Android persist registry. This completes the registry
population item. A later full comparison also confirmed that the generated
`display_state`, `proc_state`, `sns_alpha`, `sns_fold`, and `sns_posture`
groups are byte-for-byte identical to stock.

The upstream DIAG router's first SSID range stopped at 120, while the Duo 2
AK0991x and TXC drivers use SSID 125. The local router accepts a small runtime
extension through SSID 125. Its GET implementation still normalizes readback
to the compiled 0--120 table, so successful SSID-125 message capture—not the
legacy readback packet—is the verification. Limiting capture to SSID 125
avoids losing the probe behind the registry boot flood. The resulting trace decoded the AK1 configuration as
I3C bus instance 1, dynamic address `0x28`, 400--12500 kHz, one power rail,
and rail-on state 2. The driver has not yet reached its WHO-AM-I result.

The running DTB (`a888bafd7cd091186fdef7e232457507c18319f961757563fdb48f5a95807dd4`)
loads I3C firmware only for SE8 (`a80000`); SE9 (`a84000`) is disabled. A
separate DTB tested whether Linux could load SE9 the same way without exposing
an AP I2C adapter:

* DTB: `/efi/sm8350-microsoft-surface-duo2-se9-test.dtb`
* SHA-256: `4ad3c3609ffb20de20d543d5cd62c6d8c4b20fa171896e3a2b9cdc34c75e5d85`
* BLS entry: `pmos-se9-test.conf`, title `SE9 I3C firmware test`

Project Mu's bundled systemd-boot ignored both `LoaderEntryOneShot` and the
default-entry EFI variable. Temporarily changing the on-disk `loader.conf`
default selected the test entry; the file was restored to `pmos-duo2.conf`
immediately after the result was collected.

The SE9 test failed deterministically. Wrapper accesses and resource setup
succeeded, but the first write to the SE register window, `GENI_OUTPUT_CTRL`
in `geni_load_se_fw()`, raised a synchronous external abort. The full trace is
saved as `artifacts/phase11/se9-external-abort-dmesg.txt`. The stock Android
DTB disables both AP I3C masters at `a80000` and `a84000`, which is consistent
with the signed Qualcomm QUP firmware stage and SLPI retaining ownership.
Linux must therefore not expose or reprogram SE9. The remaining sensor probe
work should observe SLPI using the firmware-established bus directly.

### Missing SLPI sleep-state channel

The physical sensor buses and registry were not the final cause of the missing
hinge chain. The stock Android DT has two children under the AP-to-SLPI SMP2P
edge that mainline SM8350 omitted:

* outbound `sleepstate`, and
* inbound `sleepstate_see`.

Without those entries, SEE did not publish `remote_proc_state` / `device_state`.
That blocked `alpha`, `fold`, and `posture`; the AK0991x driver remained waiting
for the posture SUID and therefore never published either magnetometer. Both
Hall SUIDs and both accel/gyro pairs were already present, which isolated the
failure to this virtual-sensor dependency chain.

Adding the two stock-compatible SMP2P children to `sm8350.dtsi` resolved the
chain. The validated DTB has SHA-256
`63f06d2e5f9f44a462b904c0db7c22e5acb302ca81b41cd38041790233338dec`.
It booted normally, was first deployed as the isolated
`pmos-slpi-sleepstate-test.conf` entry, and is now installed as the normal DTB;
the previous DTB is preserved on the ESP as
`sm8350-microsoft-surface-duo2.dtb.phase11-pre-sleepstate` with SHA-256
`a888bafd7cd091186fdef7e232457507c18319f961757563fdb48f5a95807dd4`.
The loader default is back to `pmos-duo2.conf`.

After a clean SLPI start, the firmware publishes the Microsoft `hinge_angle`
SUID and the AK0991x magnetometer SUID. Raw magnetometer streaming is proven:
`ssccli` receives continuous message-1025 samples with changing X/Y/Z values.
This confirms that the firmware-owned I3C path, sensor power, and physical
AK0991x probe are working.

The hinge request ABI is now resolved. The shipped proto documents message 512
with rigid bodies `[0, 1]`, and the first local client sent the matching wire
payload `08 00 08 01`. The live sensor immediately answered with standard error
event 130, `SNS_STD_ERROR_NOT_SUPPORTED` (2), rather than an angle event. A
repeated mixed-client test also triggered a recoverable proprietary
sensor-PD assertion at `sns_stream_service.c:436:req_found`; the trace is saved
as `artifacts/phase11/slpi-hinge-request-crash-dmesg.txt`. A single request on a
clean SLPI start exited without crashing but still received no angle.

The controlled `libssc-0.4.4-r55` test instead sent the standard on-change
message ID 514 to the same SUID. It received message-1025 events containing
live angles of 169.73, 166.69, and 169.78 degrees with accuracy 2 while the
hinge moved. The client exited normally, SLPI remained running, and
`hexagonrpcd` remained active. This proves the full hinge measurement path and
documents the empirical ABI discrepancy: message 514 is correct for this
firmware despite the recovered proto's message-512 definition.

### Transitional IIO publication

The SSC transport is currently implemented by `libssc` in userspace, while
IIO devices can only be registered by the kernel. A deliberately transitional
bridge therefore separates the two responsibilities:

* `qcom-ssc-hinge-iio.ko` registers `qcom-ssc-hinge` as an `IIO_ANGL` input,
  exposes `in_angl_raw` in millidegrees, and reports
  `in_angl_scale = 0.000017453` radians per millidegree;
* the bridge accepts samples only through the root-write-only
  `inject_angle_mdeg` attribute and emits IIO change events;
* the packaged `ssc-hinge-iio` daemon consumes message-1025 events through
  `libssc` and feeds that attribute.

The end-to-end test kept the feeder, SLPI, and `hexagonrpcd` active while
`in_angl_raw` changed from 167538 to 164471 as the hinge moved. The injection
bridge is a porting mechanism, not the intended upstream architecture; a
future in-kernel SSC transport should publish the same standard IIO ABI
directly.

A full physical sweep then produced continuous values in both directions and
hit all three reference stops exactly: 0.000 degrees closed, 180.000 degrees
flat, and 360.000 degrees folded fully back. No additional range scaling or
endpoint correction is required.

The r1 feeder implements the stock overlapping angle bands as a stateful
hysteresis machine and atomically publishes its current state at
`/run/ssc-hinge-iio/posture`. A complete bidirectional sweep validated this
sequence:

`flat -> book -> peek -> closed -> book -> flat -> convex -> folded-back ->
convex -> flat -> book -> peek -> closed`

Representative transition samples were 0.000 degrees for closed, 149.627 for
flat, 229.550 for convex, and 341.575 for folded-back. The implementation keeps
the previous state while the angle remains inside an overlap: closed exits at
3 degrees, peek/book use 30--35 degrees, book/flat use 135--145 degrees,
flat/convex use 215--225 degrees, and convex/folded-back use 320--339 degrees.
Tent is intentionally not guessed from the angle; it needs gravity or the
firmware posture stream to distinguish device orientation.

The Microsoft `posture` SUID is
`f3e3f77b50499651:a7167527f835f4dd`. As with hinge angle, the live firmware
ABI differs from the recovered proto: the documented custom event ID 7788 is
not emitted. The sensor accepts standard on-change request 514 and returns a
standard message-1025 sensor event whose first float contains the posture enum.
`libssc-0.4.4-r58` implements this runtime format, and feeder r2 publishes the
decoded state at `/run/ssc-hinge-iio/firmware-posture`.

The firmware initially reported `open-dpm` at approximately 184 degrees. A
controlled inverted-V and rotation test then produced:

`open-dpm -> brochure-left -> tent-left -> ramp-left -> tent-left -> open-dlm`

The corresponding observed angles ranged from approximately 199 to 324
degrees. This proves that the SLPI posture implementation is successfully
combining hinge angle, gravity, gyro, and device orientation; tent no longer
needs to be approximated in Linux userspace.

### Reboot persistence

The complete path was also validated from a full Linux reboot, without a
manual remoteproc start, module insertion, or feeder launch. The current
porting installation uses:

* `surface-duo2-slpi.service` to pre-arm the retry-capable `hexagonrpcd`, then
  start `remoteproc0` in the race-safe order established during bring-up;
* `/etc/modules-load.d/qcom-ssc-hinge-iio.conf` to load the transitional
  external `qcom_ssc_hinge_iio` module; and
* a drop-in for `ssc-hinge-iio.service` that orders it after and requires the
  SLPI service.

After reboot, both services were active, `remoteproc0` reported `running`, the
module was loaded, and `iio:device0` appeared as `qcom-ssc-hinge`. Its live
reading was 176976 millidegrees with scale `0.000017453`; the angle-derived
and firmware-derived states were `flat` and `open-dpm`, respectively. No
kernel crash occurred.

This is a validated porting-state installation, not the final packaging. It
still depends on `/usr/local/bin/hexagonrpcd-prearmed-retry2`, a manually
installed out-of-tree module under `/lib/modules`, and local `/etc` systemd
units. The retry behavior, service ordering, and module source/configuration
must move into their proper pmaports and kernel packages before submission.

## Linux implementation path

1. Keep SE8 and SE9 disabled in the Linux DT and preserve the working
   firmware/SLPI-owned buses.
2. Retain the validated message-514 request and upstream the `libssc` hinge
   sensor support with the firmware ABI discrepancy documented.
3. Package the validated race-safe SLPI startup and feeder ordering in
   pmaports, remove the `/usr/local` helper, and reduce the services to the
   least privileges needed.
4. Replace the validated transitional IIO injection bridge with a direct
   kernel SSC transport when that infrastructure is available; publish raw
   Hall state separately where useful.
5. Implement the documented overlapping thresholds and hysteresis, and expose
   posture events to a userspace daemon. Tent detection must also consume
   gravity/orientation data and cannot be inferred from hinge angle alone.
6. Keep display switching, workspace movement, and application layout policy
   out of the kernel.
