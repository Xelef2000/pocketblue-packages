# Surface Duo 2 Android touchscreen component map

Inspected 2026-09-30. Reference: locally extracted stock Android OTA
**2023.501.541**, under `artifacts/android-stock-2023.501.541/vendor-root`.
Paths below beginning `/vendor` are Android paths relative to that extraction.

The heatmap interpreter is **`/vendor/lib64/c1/libsurfacetouch_c1.so`**.
Its host is **`/vendor/bin/hw/vendor.surface.touchpen@1.3-service`**.
This identification is supported by the service's library-path and factory
strings, the library's exported factory and processing functions, and the
earlier service disassembly documented in [phase10-touch.md](phase10-touch.md).

## Data path

```text
D6 digitizer, HID 045e:0c1d, both panels
  -> Qualcomm GENI SPI at 0x990000
  -> spi-hid.ko -> Linux HID core -> /dev/hidraw*
  -> vendor.surface.touchpen@1.3-service
  -> libsurfacetouch_c1.so, factory CreateHeatProcessorInstance
     report parsing / heatmap processing / detection / classification
     tracking / smoothing / geometry / border compensation
  -> service's /dev/uinput output, device name surface_touchscreen
  -> Linux input events -> Android input framework -> applications
```

The processing stages above are a functional map. The call-chain reconstruction
and executable offline replay below validate a separate-panel touch path;
other runtime gates and stitching remain only partially traced.

## Component inventory

| Component | Stock path or interface | Role and evidence |
| --- | --- | --- |
| D6/G6 digitizer | HID `045e:0c1d`; one SPI transport for both panels | Existing DTBO and device captures establish the hardware path. D6 is the project/device terminology; firmware filenames use G6. |
| SPI transport | `/vendor/lib/modules/spi-hid.ko`, also `lib/modules/5.4-gki/spi-hid.ko` | Moves HID reports and exposes reset, readiness, power and performance controls. `etc/init/hw/init.target.rc` loads `spi-hid`. These two module artifacts should not be assumed interchangeable. |
| Touch/pen daemon | `bin/hw/vendor.surface.touchpen@1.3-service` | HIDRAW acquisition, middleware host, uinput output, display/hinge state and device lifecycle. |
| Heatmap engine | `lib64/c1/libsurfacetouch_c1.so` | ARM64 Android shared library containing touch and pen processing, project tuning and reporting logic. |
| HAL interface libraries | `lib64/vendor.surface.touchpen@1.0.so` through `@1.3.so` | Direct service dependencies; Binder/HIDL interfaces, distinct from the heatmap engine. |
| Logger | `lib64/libsurfacetouchlogger.so` | Direct service dependency for touch logging. |
| Service startup | `etc/init/vendor.surface.touchpen@1.3-service.rc` | Registers interface versions 1.0–1.3, runs as system, sets priority -10, creates data directories and grants selected sysfs ownership. |
| HAL declarations | `etc/vintf/manifest_lahaina.xml`, `etc/vintf/compatibility_matrix.xml` | Declare the touchpen HAL; manifest exposes `@1.3::ITouchPen/default`. |
| Android input configuration | `usr/idc/surface_touchscreen.idc` | Sets `device.internal = 1` and `touch.deviceType = touchScreen`; contains no heatmap reconstruction algorithm. |
| Panel alignment preload | `bin/init.surface.touch.preloads.sh`, service `copy-TwoPanelAlignment` | References `/vendor/sfpd/display/PixelAlignmentData.bin` and `/data/vendor/vendor.touchpen_hal/TwoPanelAlignment.bin`. The extracted script has unusual whitespace; successful execution and actual calibration contents are not established. |
| Runtime storage | `/data/vendor/vendor.touchpen_hal`, `/data/vendor/touchfwdata`, `/data/vendor/touchmwrecdata` | Created by init; service also names performance and latency files. Runtime data is not supplied by the vendor image. |
| Controller firmware | `firmware/cfu/hid/touch/0C1D/G6_FW_PKG_Zeta.cfu` and `.offer.bin` | Zeta touch-controller update package. Separate from the host heatmap algorithm. |
| Firmware updater | `bin/cfud`, `bin/cfutool`, `etc/init/cfud.rc` | Init launches cfud against `/vendor/firmware/cfu`. |
| Firmware data utility | `bin/touchfwdatatool` | Present; precise diagnostic behavior not traced in this inventory. |
| Display topology interfaces | `lib{,64}/vendor.surface.displaytopology@1.{0,1,2}.so` | Related control plane. Middleware exports rotation, display, hinge and stitching handlers. These libraries are not direct DT_NEEDED dependencies of the touch service; do not infer a direct linkage. |
| Sensor integration | `lib64/libssc.so` | Direct service dependency; service strings show hinge-angle handling. Full sensor callback path remains untraced. |
| Pen accessories | `lib/modules/5.4-gki/pen_charger.ko`, `firmware/cfu/hid/pen/0C0F/*` | Adjacent pen charging/update components, separate from finger heatmap reconstruction. |
| Qualcomm trusted input | `lib{,64}/libTouchInputVM.so`, trustedui HAL/service | Symbols identify `vendor::qti::hardware::trustedui` input handling. Not a direct dependency of this heatmap engine or its host. Presence alone does not prove use on this device. |

The filename-selected inventory contains 38 files with sizes, SHA-256 hashes
and ELF direct dependencies:
[components.json](../artifacts/android-touch-inventory-20260930/components.json).
It is an inventory of relevant vendor artifacts, not a claim that every file
is active or that all framework and transitive dependencies were enumerated.

## Heatmap library: analysis entry points

The extracted and pristine copies have matching SHA-256:
`bd74deec006f9e20104585ebf5a44228c924593f38218c3e8718001ef4f3ad17`.
ELF is little-endian AArch64. Addresses below are ELF virtual addresses for
this exact build, not runtime addresses or file offsets.

| Address | Symbol | Investigation purpose |
| --- | --- | --- |
| `0x2e2248` | `CreateHeatProcessorInstance` | Factory looked up by the host. |
| `0x2e2b68` | `SurfaceHeatProcessorEos::InitPenTouchMw` | Middleware initialization and service/adaptor boundary. |
| `0x2e64ac` | `SurfaceHeatProcessorEos::ProcessIncomingReport` | Incoming HID report dispatch. |
| `0x2e4864` | `SurfaceHeatProcessorEos::ProcessIncomingReportHeat` | Heat-report-specific entry. |
| `0x337d0c` | `SurfaceHeatProcessorLogic::ParseFullFrame` | Full-frame parsing. |
| `0x335608` | `SurfaceHeatProcessorLogic::ProcessHeatFrame` | Central heat-frame processing lead. |
| `0x332e24` | `SurfaceHeatProcessorLogic::PrepareTouchInputStructure` | Project geometry and initialization. |
| `0x5d982c` | `TouchDetection::ProcessTouch` | Detection entry. |
| `0x5da0a0` | `TouchDetection::FeatureExtraction` | Blob feature extraction. |
| `0x5da890` | `TouchDetection::Classification` | Classification entry. |
| `0x5dbca4` | `TouchDetection::SetBlobRadius` | Blob size estimation. |
| `0x5e7cf8` | `TouchDetection::SetTrackRadius` | Track radius and temporal state. |
| `0x5e28c0` | `TouchDetection::RecalculateComWithPadding` | Boundary-aware center-of-mass investigation. |
| `0x5ba000` | `DetectedArray::ConvertPositionFromAntennaToMmAndFlip` | Sensor coordinates to physical coordinates. |
| `0x5b9af8` | `DetectedArray::PerformStretchingForAllBlobs` | Border-compensation stage. |
| `0x5c9534` | `TrackedFinger::KalmanUpdate` | Tracking filter. |
| `0x5c90c0` | `TrackedFinger::JitterRestrictor` | Jitter handling. |
| `0x5c5a0c` | `TracksArray::FillOsReport` | Output report construction. |

Additional exported functions cover connected-component labeling, peak
separation, blob matching, grip rejection, pen-driven palm rejection,
prediction, posture and panel stitching. Export presence shows available
code, not whether every branch is enabled for Zeta.

Full demangled symbol list:
[middleware-symbols.txt](../artifacts/android-touch-inventory-20260930/middleware-symbols.txt).
The same directory preserves read-only `readelf -d` and `strings` output for
the service and middleware, plus the geometry inspector output.

The engine directly needs `libutils`, `liblog`, `libcutils`,
`libprotobuf-cpp-lite-3.9.1`, `android.frameworks.stats@1.0`, `libbinder`,
`libbase`, `libhidlbase`, `libc++`, `libc`, `libm` and `libdl` (all `.so`).
The host additionally needs the touchpen interfaces, logger, full protobuf,
`libssc` and `libcrypto`. The engine is loaded dynamically, so its absence
from the service's DT_NEEDED list is expected. Reusing it requires recovering
its C++ object/adaptor ABI and Android runtime dependencies; the factory
alone is not a documented flat heatmap-to-contact API.

## Device-specific configuration and existing reconstruction

Re-running `scripts/inspect-stock-touch-geometry.py` confirms
`PS_CFG_DATA_Zeta` at `0xc59d94`, project ID 3101 (`0x0c1d`), and
21 × 30 sensors for each of topologies 0 and 1. Topology 2 stores 42 × 30.
This is a strong static product match; runtime selection/overrides were not
observed during this investigation.

The stored record enables border stretching, with radius smoothing near 0.1
and radius gain near 0.85. The separate edge-pitch branch has zero configured
edge counts. These are distinct mechanisms: zero edge-pitch counts do not
mean border compensation is disabled. Existing disassembly work identifies
contact-size-dependent border correction, history-dependent track radius,
and axis swapping in initialization. See the September 21–22 sections of
[phase30-input-edge-precision.md](phase30-input-edge-precision.md).

Existing physical captures identify right report `0x0a`, left report `0x3c`,
and 630 one-byte samples in a 21 × 30 matrix. Those observations and framing
details are in [phase10-touch.md](phase10-touch.md). Descriptor-defined direct
coordinate reports `0x40`/`0x42` have not been observed in the normal captured
heatmap mode; their existence does not remove the middleware requirement.

The repository already has `scripts/d6-stock-radius-oracle.py`, which runs
selected stock routines under ARM64 emulation. It is a partial oracle, not
the Android processing pipeline: tracking history, full classification,
palm rejection and runtime topology state remain missing. Earlier held-out
replays did not validate a replacement. The later replay described below extends that work through the stock tracker
and output adaptor. No device modification was performed.

## Remaining boundaries

The replacement roadmap is in [open-pen-touch-replacement.md](open-pen-touch-replacement.md).
User priority is the pen implementation first, then touch; the existing vendor
binary combines both. A pen prototype alone is not a full drop-in replacement.

### Pen framing and output ABI (2026-10-23)

The live descriptor (1651 bytes; SHA256
`b81204bb34d6b66d8ba0158a45c39e8106d09c02e4ea743d81d96acdc3691970`)
and stock service `inputReport` confirm that HID reads may bundle multiple
descriptor-sized reports. The new framing tool splits all four completed
reference captures without errors. For example, a 1557-byte read is a
1540-byte report0x0b followed by a 17-byte report0x22, not one longer DFT report.
Normalized results are private `*-framing-v2.json` files in the roundtrip folder.
They retain distinct collection occurrence IDs even when usage values match.

Both controlled pen panel captures use descriptor collection2's full pen family;
the right/left heat report families belong to distinct collections2/3. Outer
pen report ID therefore does not by itself recover physical side in stock mode.
Report0x22 belongs to collection4. Service `processPenId` (0x1efe4) extracts a
pen-type selector from byte4 shifted right by one, maps it to a name and reports
the first identified pen type. That proves identification handling in the host,
not the complete semantics of its remaining bytes or middleware dependencies.

Service `InputEvdev::PenReports` (0x25308) consumes packed 31-byte records.
Offsets/stride were checked against ARM64 assembly as well as decompilation:

| Offset | Consumer interpretation |
| --- | --- |
| 0–1 | Unresolved |
| 2 | State flags |
| 3,7 | Signed 32-bit X,Y |
| 11 | Unsigned 16-bit pressure |
| 13,15 | Signed tilt components in hundredths of a degree |
| 17,21 | Copied 32-bit/16-bit fields, semantics unresolved |
| 23–30 | First eight bytes of EosHeatDevice supplied to producer |

Presence test is `(flags & 6) == 4`. Ignoring side-button bit5, state4 is pen
hover, state5 pen contact, state12 eraser hover and state28 eraser contact in
this consumer. Pen emits MT tool1; eraser emits tool15 and BTN_TOOL_RUBBER.
Bit5 feeds BTN_STYLUS. Pressure becomes zero for hover transitions and comes
from the record for contact. Tilt is converted into MT orientation, rather
than exposed as ABS_TILT_X/Y. Output uses the shared touchscreen and a reserved
pen slot. This explains initial slot state retaining tool1 without a new type
transition during a capture. Unknown fields and less common flag combinations
must remain unresolved until producer/replay validation.

Research layout is in `tools/touch-re/recovered-abi.h`, with successful C11
size/offset checks. Private service exports: `artifacts/touch-re-work/pen-service-20261023`.
Producer `HeatAdaptorEos::SendPenReports` (0x2d6e9c) initially hit the decompiler
timeout, then exported successfully with a 120-second budget. Private result:
`pen-adaptor-20261023-retry`. Assembly confirms it walks 40-byte intermediate
records and emits 31-byte callback records. It copies state at input8 to output2,
XY at input12/16 to output3/7, pressure20 to11, tilt22/24 to13/15, unresolved
fields28/32 to17/21, and first eight EosHeatDevice bytes to23. There is no
coordinate/pressure scaling in these copy operations; look earlier in the pen
pipeline for reconstruction/compensation. Callback uses host vptr offset0x20.
The routine accepts counts below10; at/above10 takes an error/logging path,
not that output loop. Leading intermediate bytes and remaining padding/fields
are unresolved. No proprietary decompiler output is copied into an implementation.

### Executable pen output-boundary probe

`tools/touch-re/probe-pen-adaptor.py` executes stock address 0x2d6e9c under the
existing hash-checked ARM64 emulator with synthetic intermediate records and
a controlled callback. Batches of 0/1/2/9 reports pass byte comparisons for all
recovered fields, including signed coordinates/tilt, pressure, flags, copied
unknown-value sentinels and device identity. Bytes 0–1 remain explicitly
excluded. Output: private `artifacts/touch-re-work/pen-adaptor-oracle-20261023.json`.
This validates the adaptor ABI dynamically, NOT the DFT/position algorithm,
Android initialization, pen state logic or a complete pen replay. Optional
diagnostic forwarding is disabled in the emulator only; no phone state changes.

The expanded probe also executes Reporter::FillPenReport (0x393010) for all
256 source flag bytes. All pass the independently expressed bit mapping:
source bit0 -> output bit2 (presence), bit1 -> bit0 (contact), bit2 -> bit5
(side button), bits3/4 retained, bits5/6/7 omitted. Coordinates, pressure and
tilt are copied unchanged in the tested no-logging path. Source uint16 at +18
is zero-extended into the intermediate's first eight bytes; its full semantic
name is not yet established. Source +24/+28 copy to intermediate +28/+32.
Result: private `pen-output-oracle-20261023-v2.json`. This was verified by
ARM64 execution and assembly; decompilation of FillPenReport timed out at both
60 and120 seconds. Do not attribute a successful pseudocode export to it.

### Upstream reporter/state dependencies

Further static exports are in private `pen-reporter-20261023`. Reporter
SendPenReports (0x398820) consumes a container with a count byte and 32-byte
PenHidReportStruct records beginning at +4. A region byte at record +21 selects
the per-region output slot, screen-enabled check and PostureManager device
identity before calling the adaptor. The output region is therefore explicit
upstream state, not merely an outer HID report family.

PenProcessingManager ProcessFrame (0x3666b8) invokes
UpdatePenTargetRegionAndPostion (0x3652d4) on generated records. Its parser-input
branch also accepts PenReportV2-like records; do not assume every ProcessFrame
call directly runs DFT reconstruction. InitPenProcessing (0x35f910) reads
stored project configuration and manager topology fields and calls
InitPenPressureCurve. These prerequisites must be reconstructed rather than
zero-filled and mistaken for an Android-equivalent initialized pipeline.
Function names are leads, not proof that all their branches run for this pen.

### Pen reference leads for the Oct18 Android round trip

The same hashed library's existing demangled symbol inventory exposes the
following useful leads (ELF virtual addresses, **not a validated call graph**):

| Address | Entry point | Question for paired stock captures |
| --- | --- | --- |
| `0x680d2c` | `PenProcessing::ProcessPenData` | Which incoming pen reports and initialized state feed processing? |
| `0x681f50` | `RunHoverInkIndicationProcessing` | How are hover/contact transitions qualified? |
| `0x682520` | `PenProcessing::PressureProcessing` | Which pressure/DFT inputs distinguish contact from hover? |
| `0x685e50` | `CombineAnalogAndDigitalProcessPressure` | How are analog and digital pressure evidence combined? |
| `0x67e664`, `0x67e6b8` | `PenPosition::CalcPolynomialCoMOnEdges` overloads | Is polynomial boundary compensation active for this pen/device? |
| `0x6724e0` | `PenPosition::DetermineEdgeComMethod` | Which edge method is selected at runtime? |
| `0x5ef868` | `HastaPostProcessing::RunPenPostProcessing` | What smoothing/classification occurs after position recovery? |
| `0x2d6e9c` | `HeatAdaptorEos::SendPenReports` | What is the exact middleware-to-service output layout? |
| `0x5ded24` | `TouchDetection::RunPenDrivenPalmRejection` | How does pen presence affect finger reporting? |

Symbols also mention XGBoost edge models, pen vendor selection, zero-force
inking and jitter restriction. Their presence does **not** establish that
Zeta enables them, or that copying a static coefficient table would reproduce
Android behavior. First obtain the actual pen identity, runtime configuration,
raw reports and resulting Android events, including tilt-induced false button
cases, eraser, panel crossing and palm placement. Trace reachable branches
before choosing what to reimplement. The current touch replay supplies zero
pen inputs and therefore cannot validate any of these pen paths.

### Touch replay boundaries

The heat-frame boundary and output callbacks have now been reconstructed
far enough to run an offline separate-panel replay. The remaining validation
target is the live Android lifecycle, especially stitching, calibration and
configuration changes. Offline execution does not establish device equivalence.

Still unverified: live factory/adaptor ABI, effective runtime tuning,
per-device alignment data, complete service/framework topology wiring,
SELinux policy requirements and transitive runtime closure. The stock vendor
image cannot establish all of these without further static or runtime work.

Microsoft's public [Surface Duo kernel repository](https://github.com/microsoft/surface-duo-oss-kernel.msm-5..4)
is the kernel source reference (the double dot in `5..4` is intentional).
The userspace algorithm described here was identified in the local stock
binary; this investigation did not locate its source code.

## Ghidra reconstruction of the service boundary

The first Ghidra pass uses the user-installed Flatpak and the supporting
rootless `duo2-touch-re` Podman pod. Saved projects are under
`artifacts/touch-re-work/ghidra-projects`; exported pseudocode is in
`service-pass1` and `service-output` alongside that directory. These are
analysis artifacts, not original or buildable vendor source. Ghidra rebases
these ELF images by `0x100000`; addresses in this document remain original
ELF virtual addresses. `tools/touch-re/ExportTouchPipeline.java` handles the
base adjustment and records it in each export directory.

The service's `.gnu_debugdata` contains useful mini-debug symbols. Its
decompressed ELF and demangled symbols are saved locally in
`artifacts/touch-re-work/touch-service-minidebug.elf` and
`touch-service-symbols.txt`. Ghidra recognizes the relevant service names.

Confirmed service behavior:

* `HeatService::initTouchLibDynamicallyByPid` (`0x1e564`) checks PID `0x0c1d`,
  calls `dlopen` with the exact C1 path and flag 2, resolves
  `CreateHeatProcessorInstance`, invokes it with no explicit arguments, and
  stores the returned object at service offset `0x148`.
* `HeatService::init` (`0x1dc00`) prepares two 16-byte `EosHeatDevice`
  records at service offsets `0x158` and `0x168`. For report `0x0a`, fields
  are ID 1, a 32-bit value 2, and a HID collection pointer. For report `0x3c`,
  they are ID 2, a 32-bit value 1, and its collection pointer. The exact
  vendor name/meaning of the 32-bit field remains unresolved.
* Initialization calls middleware vtable offset `0x10` with the first
  device, `/data/vendor/vendor.touchpen_hal`, the service interface subobject
  at `this+0x10`, and the product ID. It then calls offset `0x28` with the
  second device, followed by `OnStitchingModeChange(true)` at offset `0x48`.
  Vtable offsets here are relative to the object's vptr. This establishes the
  startup request, not an invariant runtime stitching state.
* `HeatService::inputReport` (`0x1f13c`) splits an input bundle using lengths
  obtained from the HID report descriptor. A replay must preserve HID report
  boundaries; the raw 630-pixel matrix alone is not this interface's input.
* `HeatService::processHeatCollection` (`0x1ebe0`) selects the device record
  from the report's HID collection, with explicit heartbeat handling for
  device IDs 1 and 2. It calls middleware vtable offset `0x18` with the device
  pointer and a by-value report aggregate: low 32 bits of ARM64 x2 contain
  the length and x3 contains the byte pointer. This supports the reconstructed
  16-byte `HidReport` layout in the research header.
* Every non-heartbeat report is followed by middleware vtable offset `0x20`,
  the `PostDispatchProcessing` call. Omitting this phase would omit part of
  the stock processing lifecycle. Assembly at middleware `0x2e6610` confirms
  that `0xfe` dispatches to `ProcessIncomingReportHeartbeat`, while other
  report IDs dispatch to `ProcessIncomingReportHeat`.
* `HeatService::SendTouchReports` (`0x1f888`) passes the callback's array and
  count to `InputEvdev::TouchReports` (`0x25024`) under a recursive mutex.

The last function exposes a packed **31-byte output contact record**:

| Byte offset | Observed field | Evidence in the consumer |
| --- | --- | --- |
| 0–1 | Unresolved | Not interpreted by the examined consumer. |
| 2 | `uint16_t` contact ID | Used to match Linux multitouch slots; `0xfe` takes a heartbeat-marker path. |
| 4 | One-byte state/flags | Exactly 7 emits active touch; other values take the lift path. Individual flag semantics are not yet recovered. |
| 5, 9 | Two 32-bit coordinates | Passed to `SendMultiTouchXY`. |
| 13, 17 | Two 32-bit size fields | Maximum/minimum become `ABS_MT_TOUCH_MAJOR` / `ABS_MT_TOUCH_MINOR`. |
| 21 | `uint16_t` orientation | Values greater than 90 have 180 subtracted before `ABS_MT_ORIENTATION`; reused for heartbeat metadata on the marker path. |
| 23–30 | Device identity bytes | The adaptor copies the first eight bytes of `EosHeatDevice`; the examined consumer does not interpret them. |

The active path supplies constant pressure `0xffff`; this consumer does not
recover pressure from the unknown tail bytes. It emits a synchronization
report after a nonempty batch. Record stride, unaligned coordinate loads and
the active-state comparison were checked against ARM64 assembly, preserved
as `artifacts/touch-re-work/service-touchreports-assembly.txt`.

`tools/touch-re/recovered-abi.h` records these partial layouts with compile-time
size/offset checks. It deliberately leaves unknown fields unnamed and is
not yet sufficient to initialize or run the whole middleware.

The relocated `SurfaceHeatProcessorEos` vtable confirms the service calls:

| Vptr offset | Method | ELF address |
| --- | --- | --- |
| `0x10` | `InitPenTouchMw` | `0x2e2b68` |
| `0x18` | `ProcessIncomingReport` | `0x2e64ac` |
| `0x20` | `PostDispatchProcessing` | `0x2e67b0` |
| `0x28` | `OnDeviceAttached` | `0x2e6eb4` |
| `0x30` | `OnDeviceDetached` | `0x2e7c78` |
| `0x38` | `OnDeviceReset` | `0x2e8668` |
| `0x40` | `OnHingeAngleChange` | `0x2e8d70` |
| `0x48` | `OnStitchingModeChange` | `0x2e9bb4` |
| `0x50` | `OnDisplayChange` | `0x2ea2ac` |
| `0x58` | `OnRightOrLeftHandModeChange` | `0x2eb1e0` |
| `0x60` | `GetAxisRange` | `0x2eb700` |
| `0x68` | `GetMaxConcurrentPenTouchSlots` | `0x2ecc70` |
| `0x70` | `OnDeviceRotationChange` | `0x2ed198` |

Direct ARM64 calls, independently resolved through the ELF symbol table and
PLT, establish this pipeline outline. Branch conditions are omitted; it does
not imply every stage runs on every report:

```text
SurfaceHeatProcessorEos::ProcessIncomingReportHeat
  SurfaceHeatProcessorLogic::ProcessHeatFrame
    ParseFullFrame
    Parser::ProcessReceiveMessage
    Parser::IsValidForStitching / StitchHeatFrames
    TouchProcessingManager::ProcessFrame
      InitTouchSharedData
      TouchDetectionLogic
        CampoDetection::RunCampoDetection
        TouchDetection::ProcessTouch
      ProjectTuningMngr::Run
        RunTrackingLogic
        CampoTracking::RunCampoTrackingAndPrepareReport
    Reporter::SendTouchReports
```

`ProcessHeatFrame` also uses pen position/tilt, posture, feedback, telemetry
and pen-processing routines. It is not a standalone matrix-to-XY function.
The direct-call evidence, with call-site addresses, is saved in
`artifacts/touch-re-work/pipeline-direct-calls.json`; demangled PLT mappings
are in `middleware-plt.tsv` in the same directory.

## Saved middleware decompilation and parser execution

The usable middleware project is **`duo2-stock-touch-bounded`**. Its exports
are in `artifacts/touch-re-work/pipeline-decompiled`, with a per-function
status in `index.tsv`. The initial ten successful exports are supplemented by
`pipeline-large`: all three formerly timed-out functions now decompile with
a 180-second limit (`ProcessIncomingReportHeat`, `ProcessHeatFrame`, and
`HeatAdaptorEos::SendTouchReports`). `core-init` contains ten additional
initialization/tracking exports; `parser-core` has three successful exports;
`report-layout` has five. Seven service functions are exported separately.
`Reporter::SendTouchReports` still times out at 180 seconds, but its assembly
and actual execution are available. Each directory's `index.tsv` is the
source of truth for success, failure and filenames.

The earlier `pipeline-targeted` and `pipeline-bounded` exports are superseded
diagnostic attempts, not evidence to use for algorithm reconstruction.
Whole-library automatic analysis was stopped after failing to complete
within its requested limit. The successful approach imports without full
analysis, resolves 1,033 PLT stubs, marks known non-returning stubs, and
disassembles selected functions within symbol boundaries. Without the PLT
fix, the decompiler incorrectly followed exception/error paths into adjacent
functions. `PrepareTouchPlt.java` preserves that fix. Successful decompilation
still does not establish correct parameter types or fully validated logic.

`InitPenTouchMw` now exposes further replay requirements: it stores the
service interface at object offset 8, the adaptor at offset `0x10`, and
initializes the processing-logic subobject at `0x18`. Initialization supplies
a timer, persistent storage and a HID descriptor parser. These dependencies
must be implemented or deliberately modelled before a full replay is valid.

An isolated ARM64 execution test now validates one `ParseFullFrame` path:

* Supply the stored Zeta record via an already-initialized configuration
  singleton in emulator memory. This bypasses real initialization; it is
  not a dump of Android runtime state.
* Supply a synthetic internal `HeatSection` with an 8-bit full-frame payload
  of 630 distinct-pattern bytes. This is not a complete HID report.
* For region indices 0 and 1, the actual stock code returns success, a pointer
  to the original payload at section offset 16, and length 630. Byte-for-byte
  comparison confirms no copy or conversion on this path.
* Changing the depth field from 8 to 7 returns `0x80000003`, leaving the
  zero-initialized output pointer and length unchanged.

Reproduce from the project root:

```sh
tools/touch-re/pod.sh exec python3 tools/touch-re/probe-frame-parser.py \
  artifacts/duo2-stock-touch-pristine.so
```

The test is in `tools/touch-re/probe-frame-parser.py`; results are preserved
in `artifacts/touch-re-work/frame-parser-probe.txt`. Other parser branches
include region-specific reconstruction buffers and a configured conversion
path; those branches have not been executed by this probe. The probe does not
validate touch detection, tracking, rejection, output positions or the full
Android pipeline.

To extend the saved middleware project, run `tools/touch-re/ghidra-headless.sh`
with the projects directory, project name `duo2-stock-touch-bounded`,
`-process duo2-stock-touch-pristine.so -noanalysis`, and
`-scriptPath` pointing to `tools/touch-re`. Then use
`-postScript ExportTouchPipeline.java OUTPUT_DIRECTORY ELF_ADDRESS...`.
Use absolute host paths for Flatpak arguments. The saved project already
contains the PLT fix; a fresh import needs
`-preScript PrepareTouchPlt.java` with the path to the non-demangled GNU
`objdump -d -j .plt` output before exporting.

## Executable parser, detector, tracker and reporting replay

### Live touch topology snapshot (2026-11-05)

Two devices connected: all Android commands explicitly target Duo 2 serial
`0F01V80213900A`; the other phone was left untouched. Added bounded read-only
`snapshot-touch-config.py` (pinned serial, model and middleware hash, readable
mapping validation, exclusive private output). Saved
`touch-config-20261105-01.json`. Boot ID remains
`dad3fb42-3243-4e96-9b98-1609bb830961`, service PID 1206. Configuration hash
remains `18a25664e2b454586b8713fcf438351f357f834cfefb8b730c7b524be443e1cf`.
Repeated reads of posture, alignment object and instance pointers/counts agree;
this is not an atomic snapshot.

Posture word +0 is 2; screen bytes +8/+9 are both 1; touch/project instance
counts are both 3. Assembly of GetCurrentTopology at 0x3920e8 / 0x392138
confirms word value 2 selects topology 2 regardless of physical region.
The existing replay instead hardcodes separate topology 0/1. This is a proven
current fixture discrepancy, not proof of the older capture's topology or the
cause of its coordinate differences. Next: reconstruct stock stitching and
configuration propagation before requesting a fresh paired touch test.
No service restart, live algorithm change or input capture was performed.

### Experimental stitched replay (2026-11-05)

Exported stock IsValidForStitching (0x350b00) and StitchHeatFrames (0x351888)
to private `touch-stitch-20261105`. Updated replay with explicit `--stitched`:
contiguous input-info records, topology-2 processing, native validity and merge
calls, and host-style pending-frame restoration keyed by firmware cycle counter.
The default separate-panel mode remains available. Experimental flat-open
posture uses current observed left-region 1, stitched flag 1, hinge 180, gap 420;
these are NOT asserted to be the older recording's capture-time values. Pen
feedback, complete host lifecycle and other posture modes remain unmodeled.
No-error fallback is not generalized: unmodeled no-heat/disabled touch paths
fail closed. The captured main configuration matches stored Zeta byte-for-byte
across all 41,088 bytes; this does not cover separate mutable tuning/history.

`touch-stitched-20261105-01.json` completes the older paired recording:
3,565 input heat reports, 1,782 stitched frames, 1,783 waits, 1,782 pending
restores, two auxiliary-only reports, one pending half-frame at EOF. Produces
1,020 active and 61 release reports. Fixed comparison
`touch-stitched-comparison-20261105-01.json` still differs at first XY:
replay (1633,4546), Android (1765,4591); 894 vs 878 XY changes. Stitching alone
does not establish Android parity or explain remaining size/timing differences.
No coordinate fitting was introduced.

Nine focused touch tests pass, including stock validity checks requiring both
heat frames and matching cycle counters; Ruff F passes. These are not a full
middleware suite or independent stitching-algorithm validation. Next: fresh
single-finger capture with prospective live state snapshot, no nearby pen,
device flat/open. Await explicit user readiness; no capture is running.

### Android paired-input extension details (2026-11-03)

### Prospective finger baseline (2026-11-05)

User explicitly ready. Took `touch-config-before-baseline-20261105-01.json`,
then ran the existing paired collector for 70 seconds, targeting only Duo 2
serial 0F01V80213900A. Prompts: left centre taps/circle, lift, right centre
taps/circle, lift, left horizontal drag, stop. User subsequently confirms taps
felt normal and reports a two-finger motion on the left display. Its exact time
is unspecified; do not classify the entire recording as single-finger or infer
algorithm failures from contact-order differences in that segment. Drags and
absence of other accidental contacts were not separately confirmed.
No live probes or library changes.

Raw `duo2-stock-touch-baseline-20261105-01.jsonl` SHA256
`34e3d3d1b71a325cf621ed043a9cb6d02f7be83e8768d13c9490b01d8ca1a921`.
Framing result `touch-baseline-framing-20261105-01.json`: 7,103 HID reads,
18,059 evdev events, no SYN_DROPPED or bundle errors. Both heat report families
have 3,456 reports each. No claim of controller/hidraw loss detection. Boot ID
and service PID 1206 unchanged after collection.

Experimental stitched replay `touch-baseline-stitched-20261105-01.json` completes
6,912 heat reports / 3,456 stitched frames with no pending half-frame. Produces
3,194 active / 26 release reports. Comparison
`touch-baseline-comparison-20261105-01.json`: 3,043 replay vs 3,041 Android XY
changes; first replay XY (15933,5517), Android (16442,5790). Geometry projection
counts are both 3,168 but values differ, and Android initial major/minor values
are unavailable in the collector metadata. Do not score missing size values as
algorithm errors. This establishes a prospective mismatch for investigation,
not accuracy parity. No capture or replay remains active.

### Original paired-input implementation details

### Contact-history audit and recorder preparation (2026-11-05)

The baseline metadata contains active finger tracking ID 41 at recording start.
Its first Android touch therefore has prior tracker history absent from the
fresh replay. The inherited contact period ends 12.750s into recording and
includes two fingers; another two-finger period spans 13.171–14.261s. This is
event-derived evidence, not a claim about exact user gesture/panel timing.
`audit_touch_contacts.py` preserves initial state, rejects SYN_DROPPED, and
separates inherited, multi-contact and complete fresh single-contact spans.
Artifact: `touch-baseline-contact-audit-20261105-01.json`.

Added fixed per-contact XY comparison: 20ms timestamp margin clipped at
inter-contact midpoints prevents sample reuse; no spatial fit, offset search or
alignment of unequal-length streams. `touch-baseline-contact-comparison-20261105-01.json`
contains 22 fresh single-finger spans, all with equal projected sequence counts:
1,593/1,594 XY changes exact. One tap beginning at 62.699s differs by dx=8,
dy=-2 in library coordinates. Excludes inherited/multitouch intervals and does
not prove contact-size, lifecycle, corner coverage or an independent library.
Do not describe this selected subset as whole-capture parity. Empty output
does not guarantee all internal histories reset.

Twelve focused touch tests including private stock predicate checks pass;
Ruff F passes. Recorder v2 now includes initial major/minor/orientation/tool
axes and slot values, plus optional `--require-idle` rejecting any active
tracking slot before creating an output file. Built ARM64 binary
`duo2-paired-capture-v2-20261105`, deployed under that separate name (old
collector retained). Metadata-only probe succeeds; all added axes are available
and all tracking slots were inactive at probe time. No input was recorded.
Next physical test: prospective accessible-edge finger taps/drags with idle
start, flat-open device and pen away; wait for explicit readiness.

### Prospective accessible-edge capture (2026-11-05)

Recorded `duo2-stock-touch-edges-20261105-01.jsonl` with recorder v2 and
`--require-idle`; initial finger count is zero. SHA-256:
`d8557d480e3bb75ad7f4faa2db4f81edb0060b481c848e5207cf7d94ba33ebc7`.
The 90-second recording contains 8,070 HID reads and 9,657 evdev events,
with no reported SYN_DROPPED or framing errors. This does not prove
controller/hidraw losslessness. Boot ID and service PID remained unchanged.
The preceding read-only snapshot is `touch-config-before-edges-20261105-01.json`.

User reports normal edge touch behavior, with deliberate taps on the other
screen to dismiss the keyboard and some accidental touches near the inner
edge. Their precise timestamps are unknown; do not classify these contacts
as algorithm failures or assume all samples belong to the guided gestures.
App-control obstruction/coverage was not separately confirmed.

Artifacts under `artifacts/touch-re-work/`:
`touch-edges-{framing,contact-audit,stitched,comparison}-20261105-01.json`.
Stock native replay completes 3,890 stitched frames from 7,783 heat reports,
producing 1,902 active and 136 release records without parser/core failure.
Whole-stream XY change counts differ: 1,309 replay versus 1,312 Android.
This is still an experimental reconstruction of the stock host pipeline,
not an independent touch implementation.

Of 132 complete fresh single-contact spans, 127 have equal projected counts;
1,159 of their 1,172 ordered XY changes match exactly. Five unequal-count
spans remain unpaired, without nearest-point matching or coordinate fitting.
These selected-subset numbers are not whole-capture accuracy. All 13 residuals
in equal-count spans occur in just three contacts: eleven during the first
contact at 17.835s, one at 48.263s and one at 71.200s. Maximum absolute residuals
are 21 X / 66 Y in library units, not pixels. The two observed multi-contact
periods begin at 49.830s and 72.332s, so those residuals precede them; they
cannot all be attributed to those multi-contact periods. Single-finger taps
on the other screen cannot be identified from contact count alone.

Next offline investigation: initial tracker/history or host feedback state
for the first-contact mismatch, and report timing/lifecycle for unequal
sequences. Preserve the full recording, including extra contacts; do not
discard them to improve a score. No live library or Linux changes were made.

### Edge mismatch resolved: omitted envelopes and forced passes (2026-11-05)

The preceding mismatch investigation is superseded by a concrete replay fix,
not a coordinate fit or calibration change. The six descriptor envelopes in
collections 2/3 include auxiliary-only `0x08`/`0x3a`, ordinary heat
`0x0a`/`0x3c`, and mixed heat/pen `0x0b`/`0x3d`. The latter two **can contain
full touch heatmaps** and must not be skipped by touch replay merely because
pen replay also consumes them. The edge recording contains one of each mixed
report; the first arrives immediately before the first mismatching contact.
All accepted sections still undergo declared-length/type/encoding validation.

The stock host also allows auxiliary-only forced touch processing. Recovered
host gates at `0x335608`, native source lookup `0x5cca88` with constructor
`0x5ccacc`, and native stitch predicate establish when an unmatched frame is
buffered versus processed immediately. `probe-replay.py --stitched
--stock-stitch-fallback` models this path. Source lookup uses an isolated native
object, not a reset of the tracking singleton; unexpected lookup states fail
closed. Native processing still supplies the algorithms. Pen feedback and
general posture transitions remain unmodeled.

Control experiment `touch-edges-fallback-20261105-01.json` included only the old
heat envelopes: all 3,893 invalid-stitch decisions had source 0, so adding the
fallback predicate alone did not change the result. Adding the omitted
envelopes initially stopped at the explicit unsupported forced-pass guard;
after implementing that host path, full replay completes. The final artifact
`touch-edges-envelopes-20261105-02.json` includes 3,892 stitched frames and
eight auxiliary forced passes (source 1), 1,912 active and 136 release records.
No parser/core errors. The `heat_reports_before_stitch` diagnostic counter
includes auxiliary forced passes despite its historical name.

`touch-edges-envelopes-comparison-20261105-02.json`: all 132 complete fresh
single-contact spans now have equal counts and exact XY sequences, totaling
1,234 coordinate changes. The earlier five unequal-count spans and all 13
residuals are resolved. Within the same windows, all 1,741 geometry changes
(XY, major/minor, orientation) also match. No spatial adjustment or timing
optimization was applied.

Flattening only dirty Android slots still produces apparent multi-contact
mismatches: unchanged fingers are absent from that projection, whereas replay
reports can repeat them. Added `compare_touch_states.py` to retain complete
active slot state at every SYN_REPORT, apply replay updates/releases, sort
within each contact set, and collapse consecutive identical states. It rejects
SYN_DROPPED and unknown initial geometry. This does **not** compare contact
identity, repeated identical reports, latency or exact lift timing.

`touch-edges-complete-states-20261105-01.json` records exact whole-recording
equality: **1,405 XY contact-set changes and 1,921 full geometry contact-set
changes**, including the accidental/multi-contact periods and empty states.
This is equality of that defined projection of stock replay versus Android,
not proof of a complete independent library or all possible gestures.

Cross-check: `touch-baseline-envelopes-20261105-01.json` and corresponding
`touch-baseline-envelopes-comparison-20261105-01.json` resolve the previous
single-tap residual: all 22 fresh single-contact spans / 1,594 XY changes match.
The baseline's inherited contact remains unsuitable for cold-start parity;
its old metadata also lacks initial geometry. Do not claim whole-baseline
equivalence. Seventeen focused touch tests including the private native oracle
pass; Ruff F passes. Phone and service were untouched, all replays completed.

Next physical validation: deliberate two-finger motions, separate lifts and
cross-panel contacts from an idle start, with explicit user readiness. The
existing incidental multi-contact periods do not establish broad matching,
gesture or palm-rejection coverage.

### Deliberate multi-finger validation (2026-11-05)

After explicit readiness, recorded 120 seconds as
`duo2-stock-touch-multifinger-20261105-01.jsonl` (SHA-256
`3d36cbdd75426ae3a09df264e517760bb35c3a49f2fa119c624860ec0b040575`).
Guidance requested left/right two-finger pinches and drags, one finger on each
panel with separate lifts, and one stationary finger while another approaches
and retreats. These are instructions, not exact timestamped gesture labels.
User reports normal behavior and no palm contact; missed sections/extra fingers
were not separately confirmed. Event audit observes at most two active fingers.

Idle-start metadata, 18,654 HID reads, 86,005 evdev events, no SYN_DROPPED and
zero framing errors. HID/controller losslessness is not established. Boot ID
`dad3fb42-3243-4e96-9b98-1609bb830961` and touch service PID 1206 remained
unchanged. Pre-capture snapshot `touch-config-before-multifinger-20261105-01.json`
has the same configuration hash and stable repeated object reads. No phone
library, service or kernel changes were made.

Private artifacts under `artifacts/touch-re-work/`:

- `touch-multifinger-framing-20261105-01.json`
- `touch-multifinger-contact-audit-20261105-01.json`
- `touch-multifinger-envelopes-20261105-01.json`
- `touch-multifinger-complete-states-20261105-01.json`

Replay with `--stitched --stock-stitch-fallback` completes 9,162 stitched
frames plus three auxiliary forced passes, producing 15,863 active and
49 release records without parser/core errors. Whole-capture comparison of
unordered complete active-contact states is exact: **8,495 XY changes and
8,836 geometry changes** (XY, major/minor and orientation). No coordinate fit,
nearest-point association or timing optimization. This validates the defined
projection, including empty states, not tracking identity, identical repeated
reports, precise timing or an independent algorithm. Both capture and replay
have finished naturally.

Next coverage gap: deliberate three-or-more-finger contacts and palm/finger
classification. Neither the edge capture nor this no-palm two-finger run
establishes palm rejection or higher-contact-count behavior.

### Three-finger and palm-guided capture (2026-11-05)

Recorded `duo2-stock-touch-palm-three-20261105-01.jsonl`, SHA-256
`01757e82893f5840c7813496ab9f2c39fba853899ddd11b3805e8715ff73962a`.
The first metadata-only idle check rejected an active contact; after the user
was asked to lift everything, a second check passed and the recorder started
with zero active slots. No recording from the rejected check was used.

120-second guidance covered three-finger drags/separate lifts on each panel,
then brief palm-only contacts and palm-plus-finger drags. User specifically
reports that a **right-panel palm-only contact opened OneNote's keyboard**.
This is unwanted behavior observed on stock Android, not proof of successful
palm rejection. Completion of all other sections, left-palm behavior and
finger-drag behavior with a resting palm were not separately confirmed.
Do not infer exact gesture timestamps from instruction timing or assign an
individual event to the keyboard activation without further evidence.

Artifacts under `artifacts/touch-re-work/`:
`touch-config-before-palm-three-20261105-01.json`,
`touch-palm-three-{framing,contact-audit,envelopes,complete-states}-20261105-01.json`.
There are 11,408 HID reads, 50,987 evdev events, no SYN_DROPPED and zero framing
errors (not a guarantee against controller/hidraw loss). The audit observes
up to three active fingers. Boot ID remains
`dad3fb42-3243-4e96-9b98-1609bb830961`, service PID 1206, configuration hash
unchanged; pre-capture repeated object reads are stable.

Stock replay completes 5,519 stitched frames and two auxiliary forced passes,
emitting 10,112 active and 37 release records, with no parser/core failures.
Whole-recording unordered complete-contact-set comparison matches exactly:
**3,367 XY state changes and 3,586 full geometry state changes**. No fitting
or timing optimization. Identity, latency, duplicate reports and the causal
connection to app behavior are outside this projection. Matching Android's
output is a reverse-engineering reference, not a requirement to preserve its
unwanted palm activations in the eventual Linux implementation.
Capture and replay ended naturally; phone software/service state was unchanged.

### Independent active touch stages (2026-11-05)

Moved beyond native replay: independent antenna-to-physical-coordinate math,
blob profile radius estimation and radius-dependent border stretching now
substitute into the pipeline with exact complete replay output equality across
18,586 frames from the edge, two-finger and three-finger/palm-guided recordings.
There are 56,030 independent coordinate calls, 29,849 blob-radius calls and
28,011 stretching calls. Native detection/classification/tracking and caller
configuration remain required; this is not yet a Linux-ready standalone library.
See [touch-independent-core.md](touch-independent-core.md) for the source,
oracle cases, full artifact names, bounds and reproduction.

The separately recovered temporal radius leaf passes synthetic tests but has
zero entry calls in these captures. A prefix entry trace established active
`SetBlobRadius` calls instead; do not conflate those stages. All 33 focused
touch tests including private oracles pass, as does Ruff F. No device changes.
Next interaction, after explicit readiness: controlled fingertip-to-pad rolling
to label contact-area changes for the next classification investigation.

### Finger rolling held-out validation (2026-11-06)

After explicit readiness, recorded 120 seconds with center-left, center-right,
outer-left and outer-right fingertip-to-pad rolling prompts. Recorder ended
naturally; no service restart or phone software change. User feedback:
"felt normal, there shoulldn't have been any accidental contnacts".
Do not infer exact section completion or gesture timestamps from the prompts.
First observed contact is at 26.047 seconds; eight complete single-contact
spans, no initial contacts, maximum one active contact. No causal explanation
for the initial idle interval is established.

Raw capture: `duo2-stock-touch-finger-roll-20261106-01.jsonl` under
`artifacts/input-android-roundtrip-20261018/`, SHA256
`86664972eb3871da89a2df441e0e9d3c08d21e80d0acddfc3147f08f4490207a`.
11,552 HID reads, 22,388 evdev events, zero framing errors and SYN_DROPPED.
Boot ID and service PID remain the same as above; pre-capture configuration
hash unchanged, repeated object reads stable.

Native replay: 5,604 stitched frames plus one auxiliary forced pass. Exact
Android complete-contact-state projection equality: 4,713 XY changes and
5,323 geometry changes, excluding identity/timing/duplicate states. Independent
coordinate, blob-radius and border-stretch substitutions preserve all 5,605
complete replay frame objects. This adds held-out contact-size variation
coverage without demonstrating independent classification or a full library.

Artifacts under `artifacts/touch-re-work/`:
`touch-config-before-finger-roll-20261106-01.json`,
`touch-finger-roll-{framing,contact-audit,native,reference,complete-states,reference-verification}-20261106-01.json`.
See `touch-independent-core.md` for cumulative counts and remaining boundaries.

### Independent classification components (2026-11-06)

Added independent geometric border flags, four-model quadratic scores and
the bounded thumb score override, with private ABI hooks and synthetic oracle
tests. Five active stages preserve all 24,191 frames across four recordings;
six stages preserve the 11,126 palm/rolling frames. Thumb override matches:
7 in palm-guided and 1,295 in fingertip rolling, so the routine's name is not
evidence of physical thumb identity. No connection is established between the
seven matches and the user's earlier palm-only keyboard activation.

Forty focused tests pass, including 6,000 border, 2,000 four-model scoring and
3,000 thumb synthetic calls; Ruff F passes. All replay jobs finished. Device
was only checked with serial-targeted `adb get-state`; no software/state change
or physical capture this turn. Both phones remain distinguished by serial.
Full parameters, artifacts and remaining dependencies are documented in
`touch-independent-core.md`. Next requested capture is explicitly labeled
thumb-tip/pad input; do not begin until user readiness.

### Deliberate thumb capture (2026-11-06)

After explicit readiness, recorded 150 seconds with four 30-second prompts:
left tip, left broad pad, right tip, right broad pad, all near panel centers.
Prompts are not exact physical-action timestamps. User reports "felt normal,
no other contacts"; exact section timing is not independently confirmed.
Recorder finished naturally. Preflight idle
probe passed; boot ID, PID 1206 and configuration hash remain unchanged.

Raw: `duo2-stock-touch-thumb-20261106-01.jsonl` in
`artifacts/input-android-roundtrip-20261018/`, SHA256
`da2e85e5a0fbc9ddbe8d85b500d2d0ba17d074d7dca176b4a91b0d4675f02a06`.
18,414 HID reads, 42,431 evdev events, zero framing errors/SYN_DROPPED.
Zero initial contacts, maximum one active contact; 57 spans, 56 complete.
The final span starts at 137.140 seconds and remains active at the capture
boundary. Do not infer a completed lift, accidental contact or stuck input
without user feedback. Permission on this generated device capture was changed
to 0644 to allow ADB pull; no middleware changes.

Artifacts: `touch-config-before-thumb-20261106-01.json`,
`touch-thumb-{framing,contact-audit,native,reference-six,complete-states,reference-six-verification}-20261106-01.json`.
Native replay completes 8,975 stitched frames plus two auxiliary forced passes.
Android complete-contact-set projection matches exactly: 7,489 XY changes and
8,079 geometry changes (identity/timing/duplicates excluded). All six independent
substitutions preserve all 8,977 complete replay frame objects. Thumb override:
8,254 calls, 532 matches. All border codes are zero and stretching changes no
coordinates, consistent with center-focused coverage, not an edge test.
All replay jobs finished. This validates components, not a complete independent
touch pipeline; the final unclosed contact remains a capture-boundary caveat.

### Classifier input/tree reconstruction (2026-11-06)

Independently assembled feature ordering and ignore masks, then implemented
tree score-override sequencing including independent thumb evaluation and
virtual rectangle membership. Combined replacements preserve all 33,168 full
replay frames across all five clean-start recordings. Each new boundary is
called 45,116 times; 121 input sentinel cases occur in the palm-guided capture.
Virtual-area score boost is synthetic-only coverage. Forty-four focused tests
including private oracles pass; Ruff F passes. No device changes or commands.
Full artifact names and limits are in `touch-independent-core.md`.

Next focus is blob formation/merging/splitting. Initial CCL exports are private
`touch-ccl-20261106`; no independent detector exists yet. Requested next manual
test: two fingertips slowly approaching/separating near each panel's center,
then independent lifts. Wait for explicit readiness; no capture is running.

### Close-finger capture (2026-11-06)

After explicit readiness, recorded 180 seconds with four 35-second prompts:
left approach/separate, left independent lifts, right approach/separate, right
independent lifts. Center-focused; instructed to keep palms off. User reports
"felt normal, some exidental touches on the right panel". Exact timing of those
contacts and prompt adherence are not established. Do not attribute the brief
three-contact output to segmentation failure or claim a clean two-finger-only
capture. Prompts are not physical ground-truth timestamps.

Raw: `duo2-stock-touch-close-fingers-20261106-01.jsonl` under
`artifacts/input-android-roundtrip-20261018/`, SHA256
`dae23d3580fa669528005754c0c8392fec98fe3320e18e3060cd0aab64e174b4`.
19,662 HID reads, 72,992 evdev events, no framing errors/SYN_DROPPED.
Idle start, 17 complete contact spans; the last ends at 174.209 seconds before
the 180-second recording ends. Android sync counts: zero contacts 17, one
1,049, two 7,840, three 14. The recorder ended naturally; boot ID, PID 1206
and configuration hash remained unchanged. Capture permission changed to 0644
for ADB pull; no middleware change.

Artifacts in `artifacts/touch-re-work/`:
`touch-config-before-close-fingers-20261106-01.json`,
`touch-close-fingers-{framing,contact-audit}-20261106-01.json`.
Native and combined independent classifier replays finished. All 9,595 complete
frame objects are identical with the independent replacements. Native replay
matches Android's complete-contact-set projection: 7,777 XY changes and 8,921
geometry changes (identity/timing/duplicates excluded). All border codes are
zero; no stretching changes XY. Classifier input/scoring/tree each run 14,823
times. Full artifacts: `touch-close-fingers-{native,reference-classifier,complete-states,reference-classifier-verification}-20261106-01.json`.
Existing independent stages do not include blob formation/splitting. This is
a validated recording for investigating those stages, not proof they have
already been independently reconstructed. Accidental-contact caveat remains.

### Independent blob arithmetic, merging and short saddles (2026-11-06)

Added independent blob moment creation/addition/merging, label-equivalence
resolution with post-merge eligibility, and short-saddle peak suppression.
Together with the previous classifier/math substitutions, all 19,016 frames
of close-fingers, palm/three-finger and edges remain exactly identical. New
components have not yet been replayed across every earlier recording. Native
neighbor selection, long-saddle/topography logic, remaining feature extraction
and tracking remain dependencies; no standalone detector claim.

51 focused tests pass, including private native oracle cases, and Ruff F passes.
All replay/trace jobs completed; no phone commands/changes. Source boundaries,
counts, failure domains and artifact names are in `touch-independent-core.md`.
Next clarification: physical arrangement of fingertips in the close-finger test
(side-by-side, vertical or mixed); exact axis adherence was not recorded by the
prompts. User subsequently answered "proabably mostly side by side". Label the
capture probably predominantly horizontal, not exclusively horizontal or
precisely axis-controlled. A separately prompted vertical approach/separation
test is the next requested coverage. No capture is currently running.

### Vertical close-finger capture (2026-11-07)

Default ADB port 5037 listed no devices, although USB exposed the Duo's ADB
interface. Read-only host checks found an existing server on port 5038 owning
both phones. Used `adb -P 5038 -s 0F01V80213900A` for all device operations;
snapshot subprocesses used `ANDROID_ADB_SERVER_PORT=5038`. No servers were
stopped/restarted and the other phone was untouched. Root and idle probe passed.

Recorded 210 seconds after readiness, with four 40-second prompts: left
vertical approach/separate, left independent lifts, right vertical approach/
separate, right independent lifts. Final idle tail. User reports it worked as
expected, with one accidental palm touch on the left during the right-panel
work. Exact event timing is unknown; the brief three-contact output must not
be attributed conclusively to either that palm touch or a segmentation fault.

Raw: `duo2-stock-touch-vertical-fingers-20261107-01.jsonl` under
`artifacts/input-android-roundtrip-20261018/`, SHA256
`43a381f4eae432ef8a40ff9305a472493b91f4c861ef0e5aaa0f4ca5a21ebc2c`.
30,414 HID reads, 122,449 evdev events, zero framing errors/SYN_DROPPED.
Idle start; nine complete contact spans, final release at 180.363 seconds.
Sync counts: zero contacts 9, one 1,840, two 12,681, three 11. Boot ID, PID1206
and config hash unchanged; repeated snapshot reads stable. Recorder ended
naturally; capture permission changed to 0644 for pulling, no middleware changes.

Artifacts: `touch-config-before-vertical-fingers-20261107-01.json` and
`touch-vertical-fingers-{framing,contact-audit}-20261107-01.json` under
`artifacts/touch-re-work/`. Native and combined short-saddle/label/moment/
classifier replays completed with **14,954 identical full frame objects**.
Native replay matches Android's 12,675 XY and 14,542 geometry state changes
(complete-contact-set projection; identity/timing/duplicates excluded).
Independent short saddle clears 5,219 peak flags in 27,693 calls; label merging
combines 14,464 blobs in 97,431 calls. Creation/addition: 128,688 / 263,217 calls,
no creation/merge errors. Border code3 appears 21 times and stretching changes
50 positions; no causal attribution to the palm contact is established.
Result artifacts: `touch-vertical-fingers-{native,reference-saddle,complete-states,reference-saddle-verification}-20261107-01.json`.
All jobs finished; no additional interaction required for this comparison.

### Independent peak selection and long saddles (2026-11-07)

Continued offline after the vertical-finger capture. Added portable
`touch_long_saddle.py`, `touch_peak_detection.py`, private replay adapters and
oracle tests. Long saddles use a monotone stronger-neighbor walk; peak selection
uses four axial neighbors and a two-cell plateau rule. Geometry, signal tables
and coefficients remain caller inputs. Private exports remain under
`touch-peak-detection-20261107`, `touch-peak-neighbors-20261107` and the earlier
`touch-peak-saddles-20261106`; portable code is not a publication/provenance signoff.

Long-saddle combined substitution preserves all 33,970 frames across vertical,
close-finger, edge and palm-three recordings. The suppression branch clears
339 flags only in palm-three. This does not attribute those flags to a physical
palm. Full-blob synthetic oracle comparisons: 4,000 long-saddle and 6,000 peak
selection cases; all 57 focused tests and Ruff F pass. Combined peak-selection
and long-saddle replay also preserves all 33,970 frames, exercising 452,030
peak-selection calls and accepting 69,622 peaks. All replay jobs completed.
Detailed counts and artifact names are in `touch-independent-core.md`.

No live middleware changes or captures were made during this offline work.
Read-only ADB checks on port5038 confirmed the pinned Duo2 remains rooted and
the recorder's idle probe succeeds. Next proposed interaction is a held-out
two-finger diagonal/rotation sequence on each panel, testing transitions
between the already captured horizontal and vertical arrangements. Wait for
explicit readiness; no recorder is running.

### Diagonal/rotation capture (2026-11-07)

After explicit readiness, recorded 210 seconds with four guided 40-second
sections: left diagonal approach/separation, left horizontal–diagonal–vertical
rotation, then the same two sections on the right. Prompts are intended actions,
not measured per-frame orientation. User reports normal behavior and no known
accidental touches ("there should not be any accidental touches"). Hands-off tail;
recorder ended naturally. No live middleware changes.

Raw `duo2-stock-touch-diagonal-20261107-01.jsonl` in the Android roundtrip
artifact directory; SHA256
`6e3960e11a8f4ee9a3ba27147fdb394a974c31cec076f20c096c442da55495d0`.
34,623 HID reads, 181,827 evdev events, zero framing errors/SYN_DROPPED.
Idle initial state; two complete contact spans (15.526–108.189s and
113.251–190.932s), at most two fingers. SYN counts: one finger183,
two fingers16,545, zero fingers2. No physical-panel inference from those counts.
PID1206 and boot `dad3fb42-3243-4e96-9b98-1609bb830961` unchanged afterward.
Pre-capture config hash remains
`18a25664e2b454586b8713fcf438351f357f834cfefb8b730c7b524be443e1cf`;
repeated snapshot reads stable. Used ADB5038 with explicit Duo serial.

Artifacts: `touch-config-before-diagonal-20261107-01.json`,
`touch-diagonal-framing-20261107-01.json` and
`touch-diagonal-contact-audit-20261107-01.json`. No capture is still running.

Replay validation completed after user feedback: native replay matches all
16,297 Android XY state changes and 16,731 geometry state changes (unordered
complete-contact sets, identity/timing/duplicate reports excluded). Combined
independent peak/saddle, blob, classifier and geometry substitutions preserve
all **17,081 full replay frame objects**, including IDs, ordering and timestamps.
Peak selection: 272,807 calls / 34,966 accepted / zero capacity rejections;
short saddles: 32,175 calls / 1,071 cleared; long saddles: 32,175 calls / zero
cleared. Thus this recording does not add suppression-branch coverage for
long saddles. Label resolver: 113,595 calls / 14,916 merges; blob creation:
148,703 calls, zero errors. Border codes0/2 occur, but stretching changes zero
positions. No claim of new physical edge-accuracy validation from this capture.

Results: `touch-diagonal-{native,reference-peaks,complete-states,reference-peaks-verification}-20261107-01.json`.
Combined latest-stage coverage is now **51,051 full frames across five captures**.
All jobs finished. Next offline work: CCL adjacency/junction decisions before
topography orchestration and the remaining tracking/features. No additional
physical test is needed to begin that work.

### Independent CCL and topography reconstruction (2026-11-07)

Continued offline after the diagonal capture. Reconstructed
`RunCclForSpecificJunction` (`0x5e3fa4`), `RunCcl` (`0x5db5cc`) and
`RunTopographySegmentationFeature` (`0x5e3d28`) as portable decision/orchestration
modules plus private memory-layout adapters. All blob creation, accumulation
and label merging used by these replacements calls independent implementations.

Validation: 6,000 randomized grouping cases compare input/blob/label/pair/scratch
memory and return codes; 2,000 full-scan rectangles compare the same storage;
1,200 topography cases compare the complete detector object and source blob.
Tests include changed neighbor vectors, capacity failures, empty scan bounds,
counter wrap and topography's unusual swallowed scan-error behavior. The expanded
grouping test exposed and fixed a distinction between the passed current sample
and a heatmap neighbor read. All 64 focused tests pass; Ruff F passes.

Grouping-only and full-scan combined replays each preserve 26,502 frames across
edges, palm-three and diagonal. Artifacts:
`touch-{edges,palm-three,diagonal}-reference-{grouping,ccl}-20261107-01.json`
and the corresponding verification files. Full combined topography replay
now preserves all **51,051 full frames across five recordings**, including
diagonal and horizontal/vertical two-finger tests. Main CCL scans: 51,035,
visiting 843,768 cells; topography: 88,244 calls / 264,732 internal scans.
No recorded scan/merge errors; error paths have synthetic coverage only.
Artifacts: `touch-{edges,palm-three,diagonal,close-fingers,vertical-fingers}-reference-topography-20261107-01.json`
and their verification files. All replay jobs finished. See
`touch-independent-core.md` for the nested-hook accounting caveat.

No capture or live middleware modification was performed during this work.
Read-only ADB5038 check confirmed the same Duo2 boot and touch PID1206.
Next proposed held-out interaction after regression completion: three fingertips
approaching/separating, then independent lifts on each panel, without intentional
palm contact. This separates multi-group merge/lift behavior from the older
mixed three-finger/palm capture. Wait for explicit readiness before recording.

### Wireless ADB fallback before clean three-finger capture (2026-11-07)

The ready-triggered preflight failed before recording: neither existing ADB
server (5037/5038) listed the Duo, although USB still exposed serial
`0F01V80213900A` and an ADB interface. User reports reconnecting USB and toggling
debugging did not help. USB ADB failure cause remains unresolved; no servers
were killed or restarted. No three-finger capture was created.

User enabled wireless debugging at `192.168.1.152:41779`. Connecting through
ADB5038 succeeded without another pairing step. Explicit transport checks
confirmed `ro.product.device=duo2`, hardware serial `0F01V80213900A`, root,
PID1206 and the same boot. Idle recorder probe passed. Added optional
`--transport` to `snapshot-touch-config.py`, retaining the required pinned
hardware serial and now checking `ro.serialno` before reading process memory.
Wireless address is a transport selector, not a trusted identity, and may change.

Preflight snapshot `touch-config-wireless-preflight-20261107-01.json` has the
unchanged config hash `18a25664e2b454586b8713fcf438351f357f834cfefb8b730c7b524be443e1cf`
and stable repeated reads. Help/lint checks pass. Await renewed readiness for
the three-finger test; no recorder is running. Use explicit wireless transport
for recorder/pull and `ANDROID_ADB_SERVER_PORT=5038` for the snapshot subprocess.

### Prospective three-finger/lift capture over wireless ADB (2026-11-07)

After renewed explicit readiness, recorded 210 seconds via ADB5038 transport
`192.168.1.152:41779`, verifying hardware serial `0F01V80213900A`. Four guided
40-second sections: left three-finger approach/separation, left separate lifts,
right approach/separation, right separate lifts. Requested no intentional palm
contact and a final hands-off tail. User reports normal behavior, no palm
contact, and one finger interaction to reposition the OneNote canvas for better
observation. Exact timing and whether that overlapped other fingers are unknown;
do not attribute the four-contact output to it conclusively. The `three-clean`
filename describes the intended protocol, not a verified absence of extra
contacts. Recorder finished naturally.

Raw `duo2-stock-touch-three-clean-20261107-01.jsonl` in the roundtrip directory;
SHA256 `e423eb193c6bb6f77a9fdf3d665f6d72bebfad5fc79e19157aa4809a3857b919`.
33,923 HID reads and 219,291 evdev events, zero framing errors/SYN_DROPPED.
Idle initial state, seven complete contact spans, final release185.399s.
SYN counts: three fingers14,023; two1,878; one263; zero7; four13.
The four-contact output spans136.688304112–136.818540112s (130.236ms), then
returns to three. It is not yet attributable to the reported canvas adjustment
or a segmentation artifact. Preserve it in validation; do not filter it as
an assumed accident. No physical-panel inference from counts.
PID1206 and boot `dad3fb42-3243-4e96-9b98-1609bb830961` unchanged afterward.
Pre-capture configuration hash unchanged, repeated snapshot reads stable.

Artifacts: `touch-config-before-three-clean-20261107-01.json`,
`touch-three-clean-framing-20261107-01.json`, and
`touch-three-clean-contact-audit-20261107-01.json`. Native replay completed:
16,725 frames, matching all15,849 Android XY state changes and16,185 complete
geometry-state changes, including the brief four-contact interval. This
projection excludes identity, timing and adjacent duplicate reports. Artifacts:
`touch-three-clean-native-20261107-01.json` and
`touch-three-clean-complete-states-20261107-01.json`. Independent full-stage
replay also completed with **16,725 identical full frame objects**, including
ordering, IDs and recorded timestamps, with no filtering of the extra contact.
Artifacts: `touch-three-clean-reference-topography-20261107-01.json` and
`touch-three-clean-reference-topography-verification-20261107-01.json`.

Independent peak selection: 447,884 calls / 49,832 accepted / zero capacity
rejections. Short saddles clear2,708 flags; long saddles clear10, providing
suppression-branch coverage beyond the older palm-guided capture. These flags
are not attributed to the canvas movement, four-contact interval or any specific
physical gesture. Main CCL: 16,724 scans / 447,909 visited cells; topography:
37,281 calls / 111,843 completed internal scans, no scan/merge errors. Classifier
input sentinel occurs1,462 times; stretching changes161 positions. Neither
counter establishes physical precision or identifies a palm/finger by itself.

Combined latest-stage coverage is now **67,776 complete frames across six
recordings**. All jobs finished. No repeat is required merely because of the
reported canvas adjustment. Next offline work remains halo/shape features and
tracker/report state machines. No live middleware modifications were made;
capture permissions changed to0644 only for pulling the artifact.

### Independent halo/shape checkpoint (2026-11-07)

No new physical capture this turn. Reconstructed halo neighborhood initialization,
strong-neighbor pass and two weaker-signal expansion passes, plus the interior
ellipse/orientation descriptor block. Portable modules are `touch_halo.py` and
`touch_shape.py`; private layout/block hooks remain separate. Oracle coverage:
3,000 whole-blob halo cases and 6,000 partial-native shape cases. Shape's atan
uses the same host-libm approximation as the replay harness; Android-libm exact
replacement is not claimed. Central-moment accumulation and the outer feature
orchestration remain native.

All previous flags plus halo preserve 18,398 full frames across edges,
palm/three-finger and thumb. Adding shape preserves 9,421 edge/palm frames.
68 focused tests and Ruff F pass. Exact frame equality includes IDs, ordering,
geometry, state and timestamps; not all native state or an independent pipeline.
See `touch-independent-core.md` for artifacts, counts and boundaries.

Wireless ADB `192.168.1.152:41779` on server 5038 still identifies hardware
`0F01V80213900A` / `duo2`, root, boot
`dad3fb42-3243-4e96-9b98-1609bb830961`, service PID1206. Bounded read-only snapshot
`touch-config-before-halo-shape-corners-20261107-01.json` retains config SHA
`18a25664e2b454586b8713fcf438351f357f834cfefb8b730c7b524be443e1cf`;
repeated configuration reads stable and idle probe passed. No USB recovery,
reboot, service restart or live library replacement attempted.

Awaiting user readiness for a fresh 210-second corner-shape recording: four
40-second sections, accessible outer top-left / bottom-left of left panel,
outer top-right / bottom-right of right panel. Slow single-finger tip-to-pad
rolls and short drags, lifting between repetitions. Stay inside usable canvas;
do not require drawing over OneNote's top dead area or Android navigation bar.
Keep pen/palm away. No recorder running. Recheck idle state and start recording
only after explicit readiness, then issue each timed section prompt.

### Original paired-input implementation continuation

User now requests touch reverse-engineering before returning to Linux. Added
`touch_capture.py` and `probe-replay.py --descriptor PATH` to consume paired
Android JSONL using descriptor-sized HID bundle splitting. Full-file preflight
rejects missing footer/metadata, non-contiguous HID read sequences, backwards
timestamps, malformed bundles and SYN_DROPPED, even for bounded-prefix runs.
This does not detect controller/hidraw losses that the capture cannot expose.
Existing binary input remains supported. Outputs now record format, descriptor
hash and requested limit; existing output paths are rejected.

The old `duo2-stock-unrooted-paired-02.jsonl` recording contains 3,565 full heat
reports and two auxiliary-only reports. Full heat sections are 646 bytes;
auxiliary-only sections are 427 bytes. Added strict declared-length section
walking, excluding descriptor padding, rather than assuming auxiliary offset
656 in every report. Null-heat auxiliary delivery is supported by the stock
ProcessHeatFrame/ProcessReceiveMessage call chain, but the experiment still
fails closed on parser errors and unmodeled forced touch passes.

Initial 100-heat-frame prefix succeeds: 12 active and two release records,
saved as `touch-paired-prefix-20261103-01.json`. This is execution coverage,
NOT an Android accuracy result. Full replay stops at heat-frame index 3452
when the first auxiliary-only report produces parser error `0x80000031`.
No complete replay output was created. Next investigation: auxiliary parser
dispatch/state and live host handling; do not suppress that error to claim
completion. Five focused framing/section tests and Ruff F pass. Phone was
not modified; no touch capture or live probe started in this work.

Follow-up: localized error `0x80000031` to `Parser::UpdateTelemetryLogData`
(0x3485f8), not heat decoding. The input-info telemetry vector at +0x2144
was empty because the harness omitted host initialization. Stock
`SurfaceHeatProcessorLogic::InitTelemetryContainers` (0x335304) sizes it from
Zeta config +0xcd2, with 0x1da2-byte elements. Calling that routine (without
patching the parser or ignoring errors) makes both auxiliary reports return zero.
Reproducible private diagnostic: `probe-touch-aux.py`, with/without
`--initialize-telemetry`; results `touch-aux-diagnostic-20261103-01.json` and
`touch-aux-initialized-20261103-01.json`.

`touch-paired-full-20261103-01.json` now completes all 3,565 heat frames and
two auxiliary-only reports: 1,012 active / 61 release records. Added fixed
ordered XY and geometry projection in `compare_touch_replay.py`, deriving the
host major/minor and orientation conversion from InputEvdev::TouchReports.
This has no coordinate fitting, nearest-point matching or tracking-ID matching.
It deliberately is not a percentage accuracy metric for multi-contact data.

Comparison `touch-paired-comparison-20261103-01.json`: 890 replay vs 878 Android
XY changes, first mismatch at index zero. First replay active XY (1627,4546)
vs Android (1765,4591); corresponding sizes also differ. This old recording
has no capture-time touch configuration snapshot, and replay still supplies
neutral alignment/separate topologies/zero pen-posture input. Do not attribute
these differences to a particular algorithm yet. Next step is read-only live
configuration/topology inspection and a prospectively paired single-finger
capture. Phone absent from ADB at the end of this checkpoint; no reboot or
service restart was requested. No capture remains running.

`tools/touch-re/probe-replay.py` now executes the original ARM64 instructions
through these stages, preserving parser/core/tracker state across frames:

```text
captured HID report, validated supported full-frame layout
  -> ParseFullFrame (actual stock code)
  -> Parser::ProcessReceiveMessage (auxiliary bytes and heatmap)
  -> TouchProcessingManager::ProcessFrame
       detection / feature extraction / classification / tracking
  -> Reporter::SendTouchReports
  -> HeatAdaptorEos::SendTouchReports
  -> emulated IEosHeatService callback: packed 31-byte records
```

The surrounding Python driver supplies the orchestration; it does **not**
execute `ProcessIncomingReportHeat`, the complete `ProcessHeatFrame`, or
`PostDispatchProcessing`. Their decompilation determines the relevant calls
and object offsets. This distinction matters for stitching, feedback, pen
processing, telemetry and lifecycle behavior.

`stock_runtime.py` loads ELF PT_LOAD segments at their actual virtual
addresses, resolves Android APS2 packed relocations and PLT relocations, and
validates RELR entries at load base zero. It hash-checks the exact library.
Missing imported functions, unexpected report layouts, parser/core errors,
unmapped memory and instruction/time limits abort the experiment. Explicit
runtime support covers allocation, memory functions, singleton guards and
selected math functions; it does not implement Bionic or execute ELF startup.
Heap frees are retained for the lifetime of this bounded experiment.

`probe-core.py` runs the original initialization routines for all three
stored topologies, including `PrepareTouchInputStructure`, project tuning,
Campo detection and the touch-processing manager. The replay selects the
stored Zeta configuration explicitly. The alignment reader contains zero
offsets, the timer shared pointer is empty, pen/posture inputs are zero, both
screens are enabled, and topologies 0/1 run independently. No timer callback
was needed in the tested path. One persistent-storage callback returns a
read failure, causing stock initialization to keep touch reporting enabled.
The other synthetic callback records outgoing reports; neither callback
supplies or substitutes contact-detection results.

Region order follows attachment order: `SurfaceHeatProcessorLogic::OnDeviceAttached`
passes its current device count to `PostureManager::AddDevice`, then increments
it. The service initializes right first and attaches left second, supporting
right `0x0a` -> region 0, left `0x3c` -> region 1 for this startup sequence.
The service normally requests stitching later; the replay deliberately does
not reproduce that state.

Input layout verified for the replayed reports:

| Report offset | Meaning |
| --- | --- |
| 0 | Report ID (`0x0a` / `0x3c`) |
| 1 | 16-bit scan time |
| 3 | 32-bit outer payload length, 776 in tested captures |
| 10 | HeatSection: size 646, type `0x0100`, mode 1, depth 8 |
| 18, 22 | Span offset 0, sample count 630 |
| 26 | 630 heatmap bytes |
| 656 | Auxiliary section, type `0xff00` at +4 |
| 663 | Auxiliary payload passed to the stock parser |

The stock parser consumes these auxiliary bytes; feeding only a heatmap
would omit metadata used by the processing core. Its `InputProcessingInfo`
record spans `0xecec` bytes per region, with scan time at `+0x215c`, region at
`+0x2160`, `TouchProcessingInput` at `+0x2164`, and topology at `+0xd930`.
These offsets are build-specific and are not a stable vendor API.

### Replay results

All three full captures completed with zero parser/core error returns and
no unimplemented-import failures. Numbers below count individual emitted
records, not unique fingers or gestures.

| Capture | Heat frames | Active (state 7) | Release-path state 2 | Release-path state 0 |
| --- | ---: | ---: | ---: | ---: |
| `duo2-r33-touchupper-sw-raw-20260921.bin` | 1,438 | 442 | 56 | 0 |
| `duo2-r33-touchhold-v2-raw-20260921.bin` | 3,000 | 1,428 | 13 | 0 |
| `duo2-r33-touchpressure-raw-20260922.bin` | 10,342 | 9,488 | 15 | 1 |
| Total | 14,780 | 11,358 | 84 | 1 |

These are execution results, **not** an accuracy score against Android.
No paired Android output ground truth was available for these captures.

[Output plots](../artifacts/touch-re-work/replay-overview.png) show the stock
coordinates and size values over capture time. Units are the library's
output units, not display pixels. Machine-readable reports and logs are
`artifacts/touch-re-work/replay-{touchupper,touchhold,touchpressure}.{json,log}`.
JSON includes source hashes, assumptions, frame times, contacts and imported
function call counts. Earlier intermediate experiments used the internal
32-byte heat-report boundary; the current three full outputs use the final
31-byte service boundary.

A separate 150-frame entry trace (`replay-stage-trace.json`) observed 150
calls each to ParseFullFrame, ProcessReceiveMessage, ProcessFrame,
ProcessTouch, CclLogic, FeatureExtraction, Classification,
TouchDetectionTracking, RunTrackingProcess, Reporter::SendTouchReports and
HeatAdaptorEos::SendTouchReports. Entry coverage does not establish coverage
of every internal branch or rejection mode.

Reproduce one full replay from the project root:

```sh
tools/touch-re/pod.sh exec python3 /workspace/tools/touch-re/probe-replay.py \
  /workspace/artifacts/duo2-stock-touch-pristine.so \
  /workspace/artifacts/duo2-r33-touchupper-sw-raw-20260921.bin \
  --output /results/replay-touchupper.json
```

Add `--limit 150 --trace-stages` for bounded entry tracing. The pod mounts
this workspace read-only at `/workspace` and the analysis output directory
read-write at `/results`; no phone connection is needed.

### Recovered tracker-to-service conversion

The tracker buffer begins with a one-byte count; 24-byte
`GeneralFingerReport` records begin at offset 4. Each contains four floats
(X, Y, two extents), a 16-bit ID, 16-bit orientation in hundredths, and state
bytes at offsets 20 and 21. `Reporter::FillTouchReport` converts the four
floats to signed integers, constructs a 32-byte `HeatTouchReport`, and maps
states: byte 21 == 1 gives 0; otherwise byte 20 == 0 gives 7, else 2.
These are observed conversion rules, not complete names for vendor states.

`HeatAdaptorEos::SendTouchReports` converts those records to the packed
31-byte service format, divides non-heartbeat orientation by 100, copies
device identity, and adds the configured right-screen X offset when the
posture/device rules require it. Its stock offset initialization reads the
stored project geometry. The final Android consumer treats only state 7 as
active and the other observed states as releases. Research C layouts and
size assertions are in `tools/touch-re/recovered-abi.h`.

### What remains before hardware use

#### Pen region-routing oracle (2026-10-23)

`PenProcessingManager::UpdatePenTargetRegionAndPostion` (ELF 0x3652d4)
consumes the already reconstructed signed X at report+4 and writes region byte
report+21. The hash-checked stock routine and real getters pass 720 synthetic
cases in `tools/touch-re/probe-pen-region.py`:

- With at most two configured topologies, region becomes zero, X is unchanged,
  and the manager's last-region word at +0x144 is unchanged.
- Otherwise the boundary is configuration signed word +0x68 plus half the
  unsigned posture gap (integer division). Equality belongs to the left/top
  side; strictly greater X selects the right/bottom side.
- Physical region identity comes from posture, not from the raw report ID.
  With valid left-region values 0/1, the other side is its opposite.
- On the right side only, configuration byte +0x863 enables X localization:
  subtract the boundary and, if stitched, add the full gap. Otherwise X remains
  unchanged. Y and other report bytes are unchanged in the tested routine.
- For the multi-topology path the selected region also updates manager+0x144.

The fixture explicitly supplies only consumed fields and bypasses constructors.
It tests ordinary signed coordinates, not integer-overflow behavior. It does
not establish actual runtime values or reconstruct the upstream signal-to-X
algorithm. Private exports/results remain in `artifacts/touch-re-work/`.

#### Remaining integration work

This is a useful offline oracle and a concrete decompilation result, not a
replacement driver or recovered original source. Live equivalence still
requires paired Android raw-input/output captures, actual panel alignment
and persistent settings, plus reconstruction of topology transitions,
stitching, feedback and the complete dispatch lifecycle. Pen/palm scenarios,
multitouch matching, alternate frame encodings and real-time performance
are not validated by these three captures. No Linux driver was changed and
no proprietary library was installed or executed on the phone.



### Prospective halo/shape corner capture (2026-11-07)

After explicit readiness, recorded 150 seconds over wireless ADB transport
`192.168.1.152:41779` (default server), with pinned hardware identity verified.
Guided four approximately 30-second sections: left upper/lower outer corners,
then right upper/lower outer corners, with single-finger fingertip-to-pad rolls
and short drags inside OneNote, followed by hands off. Prompt delivery and
individual physical locations are not independently timestamped ground truth.
User reports normal feel/behavior and no accidental touches they noticed.

Preflight `touch-config-before-halo-shape-corners-20261107-02.json` has unchanged
configuration hash and stable repeated reads; all initial tracking slots idle.
Boot `dad3fb42-3243-4e96-9b98-1609bb830961` and service PID1206 remained unchanged.
Recorder ended naturally: 17,543 HID reads, 38,731 evdev events, zero framing
errors and zero SYN_DROPPED. Audit finds 29 complete single-contact spans,
no initial or overlapping contacts; final release at141.575552978 seconds.
Counts do not independently establish physical panel/corner identity.

Raw capture: `input-android-roundtrip-20261018/duo2-stock-touch-halo-shape-corners-20261107-01.jsonl`
under `artifacts/`, SHA256
`63358c425df87711c3bfbfe06bb630b1bac2316140d01a2d530fed90cc9f1ee7`.
Root-owned capture was copied with read-only `su -c cat` after ordinary ADB
pull was denied; source permissions unchanged. Framing/audit artifacts:
`touch-corners-{framing,contact-audit}-20261107-01.json` in `artifacts/touch-re-work/`.

Native replay matches all7,424 Android XY state changes and7,924 full-geometry
state changes. This projection excludes identity, timing and consecutive
identical reports. Artifacts: `touch-corners-native-20261107-01.json` and
`touch-corners-complete-states-20261107-01.json`. Combined independent-stage
replay, including halo and shape, preserves all **8,541 complete frame objects**
exactly, including IDs, ordering, states, geometry and recorded timestamps.
Artifacts: `touch-corners-reference-shape-20261107-01.json` and matching
`touch-corners-reference-shape-verification-20261107-01.json`.

Halo/shape each execute8,124 calls; halo totals are nonzero7,691 times.
Numeric border codes0 through5 occur. The seam/corner indicator and forced
blob-radius branch execute584 times, adding recorded coverage beyond the earlier
synthetic-only override coverage. Stretch changes2,716 of8,051 calls; no
edge-pitch calls or long-saddle suppression. These counters do not identify
physical panel coordinates or measure physical accuracy. Nested independent
CCL/topography implementations bypass some lower-level hooks (zero hook counts
are not proof those independent helpers were unused). All replay jobs finished.
The host-libm atan caveat and remaining stock tracking/report lifecycle apply.
No live middleware, kernel or package changes were made.


### Independent report conversion and initial lifecycle decisions (2026-11-07)

Continued offline after the corner capture. Reconstructed tracker-to-reporter
conversion (`Reporter::FillTouchReport`) and three tracker routines:
`TrackedFinger::SetTrackStatus`, `TrackedFinger::IsTrackedFingerClosed`, and
`TrackLib::IrregularEventHistoryHandling`. Conversion uses floor-to-integer,
verified against assembly; it preserves record padding and state precedence.
The lifecycle work covers observed numeric status transitions and conditional
missed-contact grace/closure, not matching or the entire tracker.

Validation: 6,000 report-record oracle cases, 12,000 whole-object closure cases,
3,000 status cases and 3,000 history cases. All nine reconstructed closure
branch reasons occur in synthetic tests. All 69 focused touch tests pass with
the private library enabled; Ruff F passes. Full combined replacement replays
preserve all 14,062 frames from corners (8,541) and palm-three (5,521), including
IDs, ordering, geometry, states and timestamps. The 93 closure calls include
68 closes and 25 grace decisions; recorded grace coverage is limited to
matched-contact and small-contact branches. No extra physical input was used.

Results: `touch-{corners,palm-three}-reference-lifecycle-20261107-01.json` and
matching verification reports in `artifacts/touch-re-work/`. Detailed boundary,
coverage and remaining-stock caveats are in `touch-independent-core.md`.
All jobs finished; no Android software, kernel or package changes.

Next requested prospective test: brief taps/short drags with clear lifts, then
two fingertips alternating lift/re-contact on each panel, inside OneNote and
without pen/palm contact. This is held-out contact-lifetime validation, not a
claim of known physical coordinates or guaranteed noise-branch coverage.
Await explicit readiness; recording has not started.


### Prospective lift/re-contact lifecycle validation (2026-11-07)

After explicit readiness, recorded 150 seconds over wireless ADB transport
`192.168.1.152:41779`. Guided four approximately 30-second sections: left
single-finger taps/short drags with clear lifts; left two fingertips alternating
lifts/re-contact; then the corresponding right-panel sections, followed by
hands off. User reports normal behavior and no contacts outside the requested
parameters. Exact gesture timing and panel location are not independently
verified. No contacts or frames are excluded from analysis.

Pre-capture snapshot `touch-config-before-lifecycle-20261107-01.json` confirms
pinned device/library identity, unchanged configuration hash and stable reads.
All initial tracking slots were idle. Boot
`dad3fb42-3243-4e96-9b98-1609bb830961` and service PID1206 remain unchanged.
Recording ended naturally: 15,281 HID reads, 46,155 evdev events, zero framing
errors and zero SYN_DROPPED. Audit finds 60 complete spans, initial finger count
zero, no more than two contacts at a time, final release at 138.202501049 seconds.
Sync counts: one finger 2,754; two fingers 3,657; zero fingers 60.

Raw: `artifacts/input-android-roundtrip-20261018/duo2-stock-touch-lifecycle-20261107-01.jsonl`,
SHA256 `971d976ad9730977b075c99c196278a3b57b895ec00583c4549ff6066b4ab76e`.
Copied read-only through root `cat`; source permissions unchanged.
Audit/framing: `touch-lifecycle-{framing,contact-audit}-20261107-01.json`
in `artifacts/touch-re-work/`.

Native replay matches all 4,822 Android XY and 6,472 full-geometry contact-set
changes. This comparison excludes identity, timing and adjacent duplicates.
Combined independent-stage replay preserves all **7,383 complete frame objects**
exactly, including IDs, ordering, geometry, states and timestamps. It uses all
prior active replacements plus report conversion and the three lifecycle routines.
Artifacts: `touch-lifecycle-{native,complete-states,reference,reference-verification}-20261107-01.json`.

The lifecycle replacement executes 112 closure decisions: 84 ordinary closes,
3 state-one closes and 25 matched-contact grace decisions. There are 117
external status calls and 7,383 history calls. Report conversion executes 10,242
times (10,158 active, 84 state2). These are internal calls, not independently
identified physical taps. No new closure branch is established; remaining
synthetic-only branch caveats still apply. No state0 reports in this recording.

Combined report/lifecycle validation now preserves **21,445 complete frames
across three recordings** (corners, palm-three, lifecycle). All jobs finished;
Android unchanged. User feedback is recorded above; no repeat is needed.
Next work can continue offline on matching, prediction/filtering and remaining
report orchestration.


### Independent track filters and selection (2026-11-08)

Continued offline with contact-size smoothing, coordinate IIR, movement bounds,
distance-history buckets, separation hysteresis and IIR parameter selection.
Assembly establishes binary32 size smoothing versus mixed binary32/binary64
coordinate IIR. The distance half-period is cached, unlike the full-period
setting; tests preserve and vary that state explicitly.

All six named-leaf replacements initially recorded zero replay calls. Their
unchanged outputs are not real-input validation. Investigation found the same
logic inlined into `AddFingerToTrack`; private adapters now substitute those
active blocks, preserving required live-through registers and adjacent resets.
There are 28,000 leaf and 28,000 interior-block oracle comparisons, including
whole-object/global state and stateful sequences. Tests of interior blocks are
partial native execution, not standalone function ABI validation. All **74
focused touch tests pass** with the private library; Ruff F passes.

Combined replacements preserve all **21,445 complete replay frame objects**:
corners 8,541; lift/re-contact 7,383; palm-three 5,521. Each of the six active
blocks executes 28,166 times. Corner/lifecycle IIR remains bypassed, while the
palm-three recording exercises 1,098 active IIR calls, 22 separation-state
transitions and 22 IIR enable transitions. This adds actual recorded smoothing
coverage without requiring a new capture. Physical contact identity/palm cause
cannot be inferred from internal numeric states alone.

Artifacts: `touch-{corners,lifecycle,palm-three}-reference-inline-filters-20261108-01.json`
and corresponding verification reports in `artifacts/touch-re-work/`.
`touch-inline-filters-tests-20261108-01.log` records the final suite.
The earlier zero-call `reference-filters` and `reference-filter-selection`
outputs remain explicitly distinguished from these active-path results.
`touch-independent-core.md` records boundaries and limitations; matching,
velocity estimation, Kalman prediction and jitter restriction remain stock.
No Android middleware, kernel or packages were changed. All jobs finished.

Next requested held-out interaction: slow/fast single-finger drags with pauses
and reversals, then nearby two-finger approach/separation while moving on each
panel, inside OneNote and without pen/palm contact. Await explicit readiness;
recording has not started. These gestures do not guarantee branch activation
or provide absolute physical-coordinate ground truth.


### Prospective filter-motion validation (2026-11-08 local date)

After explicit readiness, recorded 150 seconds over wireless ADB transport
`192.168.1.152:41779`. Four guided approximately 30-second sections: left
single-finger slow/fast short drags with pauses/reversals; left nearby two-finger
approach/separation with motion; then corresponding right-panel sections,
followed by hands off. User reports normal behavior and no accidental touches
they noticed. Exact physical gesture timing/locations are not independently
verified. No contacts or frames are excluded from the comparison.

`touch-config-before-filter-motion-20261108-01.json` verifies the pinned device
and library, unchanged configuration hash and stable repeated reads. Initial
tracking slots idle. Boot `dad3fb42-3243-4e96-9b98-1609bb830961` and service
PID1206 remain unchanged. Recorder ended naturally: 24,331 HID reads, 96,039
evdev events, zero framing errors and zero SYN_DROPPED. Audit: ten complete
spans, initial finger count zero, maximum two simultaneous fingers, final
release at 144.255187319 seconds. Sync counts: one 5,895; two 5,935; zero 10.

Raw capture:
`artifacts/input-android-roundtrip-20261018/duo2-stock-touch-filter-motion-20261108-01.jsonl`,
SHA256 `d37ab2cc47740b6d9f1587653699dd9768d5c5723c1950150ba900e661c9ba2f`.
Copied using read-only root `cat`; source permissions unchanged. Framing/audit:
`touch-filter-motion-{framing,contact-audit}-20261108-01.json` under
`artifacts/touch-re-work/`.

Native replay matches all 11,593 Android XY and 11,841 full-geometry contact-set
changes (excluding identity, timing and adjacent duplicates). Combined
independent replacements preserve all **11,978 complete replay frame objects**,
including IDs, ordering, geometry, states and timestamps. Artifacts:
`touch-filter-motion-{native,complete-states,reference,reference-verification}-20261108-01.json`.

Each of the six active filter/selection blocks executes 17,763 times; coordinate
IIR is active for 904 calls. Separation has 15 transitions and 796 state3 outputs;
IIR parameters have 15 enable transitions. These counters do not assign a
specific gesture or physical contact identity to an internal state. Closure:
33 decisions (15 ordinary closes, 5 state-one closes, 13 matched-contact grace).
Report conversion: 17,794 calls, including 17,779 active and 15 state2 reports.
No edge-pitch/forced-radius/long-saddle-suppression coverage is added here.

Combined active-filter coverage is now **33,423 complete frames across four
recordings**, with 45,929 calls to each of the six blocks, 2,002 active IIR calls
and 37 separation transitions. All jobs finished; no live software changes.
User feedback is recorded above. No repeat is needed; next offline work remains
matching limits, velocity/prediction and jitter restriction.


### Independent matching radius and jitter restriction (2026-11-08)

Continued offline after the filter-motion capture. Implemented matching-radius
selection/allowances/caps and the jitter state machine. Matching remains a
radius update, not contact assignment. Jitter replaces the interior block after
stock panel-region routing, preserving the native function entry/exit.

10,000 matching whole-object comparisons and 12,000 jitter state-sequence
comparisons pass; the latter covers initial/stationary/moving/settling numeric
states, direction restriction, anchors and wraparound. All 76 focused touch
tests pass with the private library enabled; Ruff F passes.

Both matching-only and combined matching/jitter substitutions preserve all
**20,519 complete frames**: corners 8,541, filter-motion 11,978. Combined runs
execute 25,743 matching updates and 25,689 jitter calls with 10,813 transitions.
Corner matching covers edge allowance and lower clipping; motion additionally
covers distance buckets1/2, separation allowance and upper clipping. Highest
distance bucket/fallback and noise allowances remain synthetic-only. Jitter
runs exercise all numeric states0/1/2/3, but alternate configuration-table
selection remains synthetic-only. No claim of complete independent tracking.

Artifacts in `artifacts/touch-re-work/`:
`touch-{corners,filter-motion}-reference-{match-limit,jitter}-20261108-01.json`
and matching verification reports; test log `touch-match-jitter-tests-20261108-01.log`.
Detailed boundary/coverage notes are in `touch-independent-core.md`.
All jobs finished; no new device capture, middleware, kernel or package change.

Next requested prospective test: single-finger stationary holds followed by tiny
slow movements/reversals without lifting, then lift/re-contact, near the center
and an accessible outer edge of each panel. Stay inside OneNote, pen/palm clear.
This tests held-out pause/restart/small-motion sequences without claiming measured
physical displacement or guaranteed branch coverage. Await explicit readiness;
recording has not started.


### Prospective stationary holds/tiny-motion validation (2026-11-08 local)

After explicit readiness, recorded 150 seconds over wireless ADB transport
`192.168.1.152:41779`. Four guided approximately 30-second sections: left center,
left accessible outer edge, right center, right accessible outer edge. Requested
single-finger three-second holds followed by tiny slow movements, pauses and
reversals without lifting, then lift/re-contact between repetitions inside
OneNote, pen/palm clear. User answered “both good” to normal behavior and
accidental-contact/canvas-adjustment feedback; recorded as normal behavior with
no accidental contacts or canvas adjustments reported. Exact gesture timing and
physical displacement are not independently measured. No data excluded.

Preflight `touch-config-before-jitter-holds-20261108-01.json` verifies pinned
identity/library, unchanged configuration hash and stable repeated reads. All
initial tracking slots idle. Boot `dad3fb42-3243-4e96-9b98-1609bb830961` and service
PID1206 unchanged afterward. Recorder ended naturally: 20,845 HID reads, 30,587
evdev events, zero framing errors/SYN_DROPPED. Audit: eight complete single-finger
spans, no initial/overlapping contacts, final release at 140.311948023 seconds.
Sync counts: one finger 9,016; zero fingers 8.

Raw: `artifacts/input-android-roundtrip-20261018/duo2-stock-touch-jitter-holds-20261108-01.jsonl`,
SHA256 `f5ba811304187e2dd33d0d80961291f5d30b70671580e231d0164956b1f6ffb9`.
Copied read-only via root `cat`; source permissions unchanged. Artifacts:
`touch-jitter-holds-{framing,contact-audit}-20261108-01.json` under
`artifacts/touch-re-work/`.

Native replay matches all 4,727 Android XY and 9,025 full-geometry contact-set
changes (excluding identity, timing and adjacent duplicates). Combined independent
replacements preserve all **10,232 complete replay frame objects**, including
IDs, ordering, geometry, states and timestamps. Artifacts:
`touch-jitter-holds-{native,complete-states,reference,reference-verification}-20261108-01.json`.

Jitter executes 10,084 times, with 1,281 transitions and 4,978 output-position
changes. Output-state counts: state0 64; state1 5,116; state2 605; state3 4,299.
No alternate-table calls. Matching executes 10,095 times, all distance bucket0,
including 23 lower-limit, 9 edge-allowance and one speed-allowance application.
Coordinate IIR stays bypassed; no separation transitions. No previously
synthetic-only matching/jitter branch is established by this recording.

Combined matching/jitter coverage now totals **30,751 complete frames across
three recordings**, with 35,838 matching updates and 35,773 jitter calls,
including 12,094 state transitions. These are internal calls, not measured
physical motions. All jobs finished, no live software changes. No repeat needed;
next offline work remains velocity/prediction and contact assignment.


## Independent motion and reported-position replay (2026-11-08)

No new device recording or live software/configuration change in this turn.
`touch_velocity.py` now supplies independent approximate distance, speed,
prediction-error history and reported-position updates through the pinned
private adapter. The active inline motion path and named reported-update path
are both substituted; Kalman gain calculation, forward/backward prediction and
contact assignment remain stock.

All 34,000 new oracle comparisons and all 79 focused touch tests pass. Combined
replacements preserve all 8,541 corner, 11,978 filter-motion and 10,232
stationary-hold full replay frames exactly: **30,751 frames**, 35,838 active motion
updates and 35,838 reported updates. There are 65 status1, 35,716 status2 and 57
status3 calls. Initial stationary/moving, filtered, edge/source thresholds and
both clipping directions occur. Direct status3 bypass and noise override remain
synthetic-only. Exact frame equality is against native replay; the earlier
Android contact-set projection comparisons still exclude IDs and timing.

Evidence: `artifacts/touch-re-work/touch-{corners,filter-motion,jitter-holds}-reference-velocity-20261108-01.json`
and corresponding `reference-velocity-verification-20261108-01.json` reports.
All three verifier results have `equal=true` and matching capture/library/
descriptor hashes. Focused oracle log: `touch-velocity-unit-20261108-02.log`;
full-suite log: `touch-velocity-tests-20261108-01.log`. See
`touch-independent-core.md` for boundaries, arithmetic and branch counts.

The prospective diagonal-motion capture was subsequently authorized with
“ready” and completed; see the next entry for results and feedback.


## Prospective diagonal motion capture (2026-11-08)

User authorized recording with “ready”. Four guided ~30-second sections within
150 seconds: left slow diagonal zigzags with pauses/lifts, left quicker curves
and reversals, then the same on the right. One fingertip inside the OneNote
canvas, pen/palm clear, followed by a hands-off prompt. Physical speed and
movement timing were not measured; no events are excluded. User answered “all good” to the normal-behavior and accidental-contact/canvas-adjustment question: normal behavior, with no accidental contacts or canvas adjustments reported.

Idle probe showed all slots released and no existing recorder. Preflight
`touch-config-before-diagonal-motion-20261108-01.json` has stable repeated reads,
boot `dad3fb42-3243-4e96-9b98-1609bb830961`, touch-service PID 1206 and unchanged
configuration SHA256 `18a25664e2b454586b8713fcf438351f357f834cfefb8b730c7b524be443e1cf`.
Boot and PID remain the same afterward. Recorder ended normally at 150 seconds.
No service restart, firmware/kernel/package change or persistent device setting
change was performed.

Raw capture:
`artifacts/input-android-roundtrip-20261018/duo2-stock-touch-diagonal-motion-20261108-01.jsonl`,
39,536,379 bytes, SHA256
`d21fa80a42062bcf576f0b5d8cb4089d395a4e5845d1de2cc97448af5388efaf`.
23,371 HID reads, 64,455 evdev events, zero framing errors and SYN_DROPPED.
The count audit finds 28 complete single-contact spans, zero initial contacts
and no overlap; one-contact syncs 11079 and zero-contact syncs 28. Last release
143.553844696 seconds. Counts/lifetimes do not identify physical panels or prove
which instructed gesture occurred. Evidence:
`touch-diagonal-motion-{framing,contact-audit}-20261108-01.json` under
`artifacts/touch-re-work/`.

Native replay completed with 11,489 frames. Android projection comparison
matches all 10,941 XY and 11,108 geometry contact-set changes, excluding IDs,
timing, within-set ordering and adjacent duplicate states. Evidence:
`touch-diagonal-motion-{native,complete-states}-20261108-01.json`.
Combined independent replay matches **all 11,489 complete frame objects**,
including IDs, order, states, geometry and timestamps, with matching capture,
library and descriptor provenance. Evidence:
`touch-diagonal-motion-{reference,reference-verification}-20261108-01.json`.
No implementation or tuning changes were made for this held-out recording.

Motion and reported updates each execute 11,095 times. Reported statuses 1/2/3
occur 31/11059/5 times, with 30 initial-stationary,1 initial-moving, 11064 filtered,
5 edge/source and 23 lower-clipping branch applications. Direct status3 bypass
and noise override remain synthetic-only. Matching covers buckets 0/1/2;
jitter has 11,064 calls and 1,222 transitions with no alternate-table use.
IIR smoothing remains bypassed and separation does not transition.

Combined motion-stage coverage now totals 42,240 exact frames across four
recordings, with 46,933 calls each to the active inline motion block and reported
update. All jobs finished; user feedback is recorded and the prospective test is complete. No repeat needed.


## Independent Kalman gain replay (2026-11-08)

No new recording or live device change in this turn. The independent
`touch_kalman.py` replaces velocity-history bucketing, velocity/SNR index
selection and per-axis predicted/posterior covariance and gain updates.
Covariance initialization, regional SNR acquisition and prediction orchestration
remain stock. All 24,000 new oracle comparisons and all 82 focused touch tests
pass; Ruff F also passes on the new/modified Python files.

With all earlier active replacements enabled, all 11,489 diagonal-motion and
11,978 filter-motion frame objects match native replay exactly: **23,467 frames**.
The replacements execute 28,858 bucket updates, 28,858 index selections and
57,716 axis updates, including 1,592 separation-floor applications in the
filter-motion recording. Each axis has 28,858 calls. Both recordings exercise
velocity indexes0–6 and SNR index0; higher velocity/SNR indexes and source1
variance remain synthetic-only. The comparison includes IDs, ordering, states,
geometry and timestamps; prior Android projection limitations still apply.

Evidence: `artifacts/touch-re-work/touch-{diagonal-motion,filter-motion}-reference-kalman-20261108-01.json`
and corresponding `reference-kalman-verification-20261108-01.json` reports.
All verification results are equal with matching capture/library/descriptor
hashes. Passing focused oracle log: `touch-kalman-unit-20261108-02.log`;
full-suite log: `touch-kalman-tests-20261108-01.log`. See
`touch-independent-core.md` for numerical boundaries and synthetic coverage.

The prospective paired-motion capture was subsequently authorized with “ready”
and completed; see the next entry.


## Prospective Kalman paired-motion capture (2026-11-08)

User authorized recording with “ready”. Four guided ~30-second sections within
150 seconds: left two-finger parallel diagonal motion at slow/quicker speeds,
left one stationary finger with the other approaching/moving away without
fingertips touching, then the same on the right. Deliberate lifts/recontacts,
OneNote canvas, pen/palm clear, followed by a hands-off prompt. User answered
“both good” to normal behavior and accidental-contact/canvas-adjustment questions:
normal behavior, with no accidental contacts or adjustments reported. Physical
speed, spacing and movement timing are not measured; no data is excluded.

Idle preflight showed all slots released and no recorder running. Snapshot
`touch-config-before-kalman-pair-20261108-01.json` shows stable repeated reads,
boot `dad3fb42-3243-4e96-9b98-1609bb830961`, touch-service PID 1206, and unchanged
configuration SHA256 `18a25664e2b454586b8713fcf438351f357f834cfefb8b730c7b524be443e1cf`.
Boot/PID remain unchanged after capture. Recorder ended normally after 150 seconds.
No service restart or firmware/kernel/package/configuration change.

Raw: `artifacts/input-android-roundtrip-20261018/duo2-stock-touch-kalman-pair-20261108-01.jsonl`,
47,533,619 bytes, SHA256
`9e8f275cde32aa85a419e58c1cfecfe935e54b7804f40ef1cdd5811a2c840dee`.
23,824 HID reads, 129,752 evdev events, zero framing errors and SYN_DROPPED.
Count audit: zero initial contacts, 29 complete nonempty contact spans, last
release 137.523421088 seconds. Sync counts: one contact 131, two contacts 11112,
three contacts 18, zero contacts 29. A nonempty span may include lifts/recontacts
of individual fingers while another remains down; these are not per-finger
lifetime counts.

Despite two-finger instructions and normal subjective feedback, stock evdev
reports three contacts from 135.415831088 to 135.605969088 seconds (190.138 ms,
18 syncs). Raw IDs 1134/1135/1136 occur together. The first three-contact positions
are (13147,8587), (13464,6253), (12872,8295); ID 1136 remains at (12872,8295) across
all 18 samples. This establishes a stock-reported transient, not its physical
cause. Do not infer an accidental third touch, palm, or detector split from this
alone. Preserve all events in validation. Private extract:
`touch-kalman-pair-third-contact-20261108-01.json` under `artifacts/touch-re-work/`.
Framing/count evidence: `touch-kalman-pair-{framing,contact-audit}-20261108-01.json`.

Native replay completed with 11,735 frames and matches Android's 10,988 XY
and 11,291 geometry contact-set changes, including the transient. This
projection excludes identity, timing, within-set ordering and adjacent duplicate
states. Artifacts: `touch-kalman-pair-{native,complete-states}-20261108-01.json`.
Combined independent replay preserves **all 11,735 complete frame objects
exactly**, including IDs, ordering, states, geometry and timestamps throughout
the three-contact transient. Library/capture/descriptor hashes match.
Artifacts: `touch-kalman-pair-{reference,reference-verification}-20261108-01.json`.

Kalman replacements execute 22,374 bucket updates, 22,374 index selections and
44,748 axis updates, including 332 separation-floor applications. Velocity
indexes 0–4 and SNR index 0 occur. Combined Kalman coverage is now 35,202 frames
across three recordings, with 102,464 axis updates and 1,924 separation-floor
applications. Source 1 and higher index cases retain the synthetic-only limits
listed in `touch-independent-core.md`.

The reported-position replacement executes two direct updates, establishing
real-recording coverage for a previously synthetic-only branch. This does not
establish that those calls caused the transient. IIR smoothing is active 505
times and separation transitions 48 times. All raw events remain included.
The transient's physical cause remains undetermined despite exact replay.

All jobs finished; user feedback is recorded and the prospective test is
complete. No repeat needed. No live software/configuration changes were made.


## Independent covariance setup and forward edge replay (2026-11-08)

No new recording or live device change in this turn. The independent setup
module now selects regional SNR and seeds covariance through two interior blocks
of stock `KalmanUpdate`; existing independent bucket/index/axis routines still
execute and count normally. A separate module replaces the forward-edge
candidate decision and its output writes, including rejected-path writes.
Candidate application, backward prediction/history and contact assignment remain
stock. All 30,000 new oracle cases and all 85 focused touch tests pass; Ruff F
passes on the eight new/modified Python files.

All 8,541 corner and 11,735 Kalman paired-motion replay frames match native
exactly with all active replacements: **20,276 frames**. This includes the
paired capture's documented transient, without assigning a physical cause.
Setup executes 30,354 times, with 89 covariance initializations. SNR uses row-map
routing at rows0–11; source1 and threshold routing remain synthetic-only.
The forward decision executes 234 times: 224 interior rejections, 7 small-history
rejections, 2 later rejections and one accepted left-edge candidate. Other edge
paths remain synthetic-only. Frame equality includes IDs, ordering, states,
geometry and timestamps; earlier Android projection limitations still apply.

Evidence: `artifacts/touch-re-work/touch-{corners,kalman-pair}-reference-forward-20261108-01.json`
and corresponding `reference-forward-verification-20261108-01.json` reports,
all equal with matching library/capture/descriptor hashes. Focused logs:
`touch-kalman-setup-unit-20261108-01.log`, `touch-forward-unit-20261108-01.log`;
full suite: `touch-forward-setup-tests-20261108-01.log`. See
`touch-independent-core.md` for numerical boundaries and branch coverage.

The prospective edge-approach capture was subsequently authorized with “ready”
and completed; see the next entry.


## Prospective forward edge-approach capture (2026-11-08)

User authorized recording with “ready”. Four guided ~30-second sections within
150 seconds: left straight approaches toward accessible canvas edges with
slow/quicker strokes and lifts before the edge; left diagonal approaches toward
accessible corners; repeat on right. Instructions kept one fingertip inside the
canvas, avoided toolbars/navigation gestures, and kept pen/palm clear, followed
by a hands-off prompt. Physical position/speed and gesture timing are not measured.

User feedback: “felt normal, there was a short contact on the inner edge on the
left panel when movong to the inner edge on the right edge”. Recorded as normal
behavior plus a brief left-inner-edge contact while moving toward the right
inner edge; exact timing is unspecified. No navigation gesture or canvas
adjustment was reported. Preserve all events, including the reported brief
contact; no data is excluded and no fault attribution is made from it alone.

Idle probe showed all slots released and no existing recorder. Preflight
`touch-config-before-forward-edges-20261108-01.json` shows stable repeated reads,
boot `dad3fb42-3243-4e96-9b98-1609bb830961`, touch-service PID 1206 and unchanged
configuration SHA256 `18a25664e2b454586b8713fcf438351f357f834cfefb8b730c7b524be443e1cf`.
Boot/PID remain unchanged afterward; recorder ended normally after 150 seconds.
No service restart or firmware/kernel/package/configuration change.

Raw: `artifacts/input-android-roundtrip-20261018/duo2-stock-touch-forward-edges-20261108-01.jsonl`,
30,714,106 bytes, SHA256
`9ad45d73bda479146073fbd4f03a6672302ad0b44f7ee2db264b84a75b9398bb`.
18,837 HID reads, 43,990 evdev events, zero framing errors and SYN_DROPPED.
Count audit: zero initial contacts, 56 complete single-contact spans, no overlap,
one-contact syncs 8,304 and zero-contact syncs 56. Last release 148.012483614 seconds.
Counts/lifetimes do not independently identify physical panel/gesture or locate
the reported brief contact. Evidence under `artifacts/touch-re-work/`:
`touch-forward-edges-{framing,contact-audit}-20261108-01.json`.

Native replay completed with 9,169 frames and matches all 7,968 Android XY
and 8,361 geometry contact-set changes. This projection excludes identity,
timing, within-set ordering and adjacent duplicate states. Combined independent
replay preserves **all 9,169 complete frame objects exactly**, including IDs,
ordering, states, geometry and timestamps; provenance hashes match. No code or
tuning changes were made for this prospective test. The entire recording,
including the reported brief contact, is retained, without claiming its exact
frame location. Evidence:
`touch-forward-edges-{native,complete-states,reference,reference-verification}-20261108-01.json`.

Setup executes 8,323 times, all row-map SNR selections across rows 0–11, with
56 covariance initializations. Forward prediction makes 67 decisions: 52 interior
rejections, 6 small-history rejections, 8 later rejections and one accepted
right-edge candidate. The right-edge path now has real-recording coverage;
left-edge acceptance was established by the prior corner replay. Top/bottom
paths and the alternative SNR routing modes remain synthetic-only.

Combined setup/forward-stage coverage is **29,445 full frames across three
recordings**, with 38,677 setup visits, 145 initializations and 301 forward
decisions (two acceptances, one left and one right). Physical edge identity is
not independently established by these internal branch names.
All jobs finished, user feedback recorded, no repeat needed. Android unchanged.
Next offline work: forward-candidate application and backward prediction/history.


### Prospective inward starts and re-touches (2026-11-08)

After prediction application and backward-history consumption were implemented
and passed the saved-capture regressions, the user said ready for the prospective
150-second recording. Four guided 30-second sections: left straight inward
strokes from near accessible canvas edges, left diagonal inward strokes with
lifts/re-touches, then the same two sections on the right; hands-off tail.
Slow and quicker starts were requested, remaining inside the canvas and clear
of navigation/toolbars, palm and pen. This targets fresh-contact behavior but
does not guarantee activation of the stock backward-history gates.

Read-only preflight required idle contacts and verified the pinned hardware
serial `0F01V80213900A`, wireless transport `192.168.1.152:41779`, stock library,
and stable repeated configuration reads. Snapshot:
`touch-config-before-inward-starts-20261108-01.json`. Configuration SHA-256
`18a25664e2b454586b8713fcf438351f357f834cfefb8b730c7b524be443e1cf`.
Boot `dad3fb42-3243-4e96-9b98-1609bb830961` and service PID1206 were unchanged
before/after capture. No service restart, configuration or device software change.
Recorder stopped naturally for duration, reporting 14,781 HID reads, 30,139
evdev events and zero SYN_DROPPED. Framing audit found zero errors. Contact audit:
76 complete single-contact spans, no inherited contacts or overlaps; first
contact at 11.673248925 seconds and last release at 144.425572925 seconds.
These spans do not independently identify the physical panel or gesture.

Raw: `artifacts/input-android-roundtrip-20261018/duo2-stock-touch-inward-starts-20261108-01.jsonl`,
23,424,441 bytes, SHA-256
`e1c125ecbcb156fe781b2f71ab69f8f80c47a3ff36ca5316ea1823549c7b6f82`.
Descriptor SHA-256
`b81204bb34d6b66d8ba0158a45c39e8106d09c02e4ea743d81d96acdc3691970`.
Audits: `touch-inward-starts-{framing,contact-audit}-20261108-01.json` under
`artifacts/touch-re-work/`.

User feedback: “felt normal, ther eshould not be any touches”. In response to the
normal-behavior/accidental-contact question, interpreted as normal behavior with
no unintended touches reported. No navigation gesture or canvas adjustment was
reported. All captured events are retained.

Capture began `2026-11-08T12:34:34.905070886Z`. Native replay matches all
5,184 Android XY and 5,773 geometry contact-set changes; that comparison excludes
IDs, timing and within-set ordering and collapses adjacent duplicates. With
all active independent replacements enabled, all **7,114 complete replay frame
objects match stock exactly**, including IDs, ordering, states, geometry and
timestamps; capture/library/descriptor provenance also agrees. No implementation
or tuning changes were made for this prospective recording.

Application: 6,078 calls (5,831 idle, 177 forward, 69 backward, one direct virtual
route), one accepted forward candidate and 176 rejections. There are 75 virtual
checks but no virtual hold, pending hold or status change. Backward consumption
is now exercised by a real recording: 69 calls, comprising 29 append-and-consume
and 40 consume-only calls, with 20 history completions. No empty-entry call,
capacity growth or block reclamation occurs. Those paths remain synthetic-only.
Forward branches: 154 interior, 21 small-history, one later rejection, one left
branch visit and one bottom branch visit. The bottom path returns acceptance,
so bottom-edge candidate acceptance now has recorded coverage. Branch labels
refer to internal coordinates, not an independently established physical edge.
Top-edge acceptance remains synthetic-only.

Setup has 5,800 SNR/init-block calls, row-map rows 0–11 and 76 initializations.
Reported updates: 5,800 calls, statuses 1/2/3 = 104/5,584/112, with 96 initially
stationary and eight initially moving cases, 48 lower and ten upper clips.
Report conversion runs 5,855 times, including 76 state-2 records.

Artifacts: `touch-inward-starts-{native,complete-states,reference,reference-verification}-20261108-01.json`
and logs under `artifacts/touch-re-work/`. All jobs finished and user feedback
recorded. No repeat needed. Android unchanged. Next offline work is backward
history preparation and its line/border helpers, followed by contact assignment.


### Prospective history starts and acceleration (2026-11-08)

After preparation math/gates passed 93 tests and 28,018 saved replay frames,
the user said ready for a prospective 150-second recording. Requested protocol:
four 30-second sections, left straight inward strokes, left diagonal inward
strokes, then the same two sections on the right, followed by a hands-off tail.
Short/long strokes, slow starts and gentle acceleration were requested, with
full lifts and staying inside accessible canvas areas clear of navigation,
toolbars, palm and pen. The user later confirmed a late start (see below), so
the first requested section is not counted as fully performed/captured.

Idle preflight and read-only snapshot
`touch-config-before-history-starts-20261108-01.json` verified hardware serial
`0F01V80213900A` over wireless transport `192.168.1.152:41779`, the pinned stock
library and stable repeated configuration reads. Configuration SHA-256
`18a25664e2b454586b8713fcf438351f357f834cfefb8b730c7b524be443e1cf`.
Boot `dad3fb42-3243-4e96-9b98-1609bb830961` and service PID1206 were unchanged
before/after. No device software/configuration changes or service restart.
Capture began `2026-11-08T13:22:14.349231045Z` and stopped naturally for duration.
It contains 12,116 HID reads, 26,604 evdev events, zero framing errors and zero
SYN_DROPPED. Contact audit: 55 complete single-contact spans, no initial contacts
or overlaps, first contact at 39.538839307 seconds and last release at
141.081630307 seconds. Spans do not independently identify panels/gestures.

Raw: `artifacts/input-android-roundtrip-20261018/duo2-stock-touch-history-starts-20261108-01.jsonl`,
19,349,399 bytes, SHA-256
`17c26030b8f3e97d831b4df885df79e8f79d8e1235d8dc0c5a194d5c65b06c59`.
Descriptor SHA-256
`b81204bb34d6b66d8ba0158a45c39e8106d09c02e4ea743d81d96acdc3691970`.
Audits: `touch-history-starts-{framing,contact-audit}-20261108-01.json` under
`artifacts/touch-re-work/`.

User feedback: “behaved normally”. No accidental contact, navigation gesture
or canvas adjustment was reported, but the reply explicitly confirms normal
behavior only. Asked about the 39.5-second quiet opening, the user confirmed
“I started touching later”. Thus this is a late-start prospective recording,
not evidence that attempted early touches were lost. All events and quiet time
are retained; no physical panel or missing gesture is inferred from the trace.

Validation completed without source or tuning changes. Native replay matches
4,472 Android XY and 4,855 geometry contact-set changes (excluding IDs, timing,
within-set ordering and adjacent duplicates). All **5,809 complete replay frame
objects match stock exactly** with all active replacements, including preparation
math/gates, with matching capture/library/descriptor provenance.

Preparation: 74 calls = 42 threshold, 19 direction, nine direct finish and four
seed routes. All threshold calls observe irregular count zero. Direction results:
17 none and two bottom; two line setups and two border-coordinate calls. Both
interpolation-count decisions are zero, so no intermediate interpolation points
are added. The two-point cap remains synthetic-only. Backward consumption:
16 calls, six append-and-consume and ten consume-only, with six history
completions; no initially empty call, growth or reclamation.

Application: 5,062 calls, 4,907 idle, 138 forward, 16 backward and one direct
virtual route. One forward candidate accepted, 137 rejected, 51 virtual checks,
no status change or virtual/pending hold. Forward branches: 118 interior and
19 small-history rejections, one right branch visit and one top branch visit.
The top path returns acceptance, giving top-edge acceptance recorded coverage;
internal branch names do not independently locate physical edges/panels.

Artifacts: `touch-history-starts-{native,complete-states,reference,reference-verification}-20261108-01.json`
and logs under `artifacts/touch-re-work/`. All jobs finished and normal-behavior
and late-start feedback recorded. All captured events retained; no repeat needed.
The quiet opening prevents claiming full execution of the first requested
section but does not invalidate the recorded-output regression. Android unchanged.
