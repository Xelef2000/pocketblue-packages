# Phase 20 — Surface Pen

## Protocol and existing Linux interface

The Surface Duo 2 does not expose an Intel IPTS/THC device. Pen input is a
collection of the same Microsoft D6 controller (`045e:0c1d`) used for both
touch panels, transported over the already working SPI-HID link. Its live HID
report descriptor contains a standard Digitizers-page Pen application in
input report `0x01`.

The current kernel binds the compound device to `hid-multitouch`, while normal
HID input mapping creates a separate direct stylus device named
`spi 045E:0C1D Stylus`. That descriptor-created device advertises:

- `BTN_TOOL_PEN`, `BTN_TOOL_RUBBER`, `BTN_TOUCH`, and `BTN_STYLUS`;
- X range 0–9600 and Y range 0–7200;
- pressure range 0–4096;
- X and Y tilt fields; and
- a 16-bit miscellaneous value, likely the descriptor's scan time or pen
  identifier metadata.

Like recent Intel Surface tablets, the Duo firmware supplies raw DFT pen
measurements in the nested report format understood by `iptsd`, which creates
standard input events in userspace. Unlike those tablets, the Duo uses the D6
SPI-HID transport rather than Intel IPTS/THC. The descriptor-created standard
pen collection remains silent because the active data path is the raw DFT
report family.

Stock Android's `vendor.surface.touchpen@1.3-service` confirms this split. Its
binary names Surface Pen, Surface Slim Pen, and Surface Slim Pen 2; opens the
D6 hidraw device; forwards pen reports; creates a `surface_touchscreen` uinput
device for processed touch; and separately handles pen identification,
automatic Bluetooth bonding, the tail button, and Slim Pen features. Bluetooth
auto-bonding remains optional and separate from basic DFT inking.

## Validation plan

1. Decode the D6 DFT families and capture standard evdev events during hover
   and strokes.
2. Validate coordinate coverage and determine whether one logical coordinate
   space spans both panels or changes with the active panel.
3. Validate pressure, X/Y tilt, tip, side button, and eraser state.
4. Confirm compositor output association and palm rejection while the pen is
   in range.
5. Treat Bluetooth auto-bonding, the tail button, battery status, and Slim Pen
   2 haptics as optional extensions after basic digitizer input works.

## Live test status

The first live capture appeared to show only D6 heartbeat/status traffic and
no report `0x01`; the descriptor-created stylus evdev node emitted no events.
That result was initially misinterpreted as the controller not transmitting
pen data. A report-boundary-preserving `hidraw` capture corrected the diagnosis.

The stock Android touchpen HAL's mini-debug symbols and disassembly identified
two additional startup transactions:

- feature report `0x70` is read and then set to value `1` to advertise/enable
  the HAL's auto-bond capability; and
- output report `0x38` carries the Bluetooth pen/adapter connection state. At
  startup with neither connected, Android sends value `0`.

`scripts/d6-pen-init.py` reproduces these transactions. On the live controller,
feature `0x70` initially returned value `2`; changing it to `1` and sending
`[0x38, 0]` both succeeded. These reports concern optional Bluetooth auto-bond
state and are not what enables basic inking.

With no touch bridge process running, `scripts/d6-raw-report-capture.py`
captured 1,636 complete reports during a staged hover, drawing/pressure/button,
and eraser test. The idle baseline contained only `0xfe` heartbeats and `0x2e`
status. Pen hover alone started a high-rate vendor-data stream, proving active
pen detection without contact. The principal report families are paired by
panel:

- right: `0x0b` (1540 bytes), `0x0d` (2000 bytes), and `0x1a` (4340 bytes);
- left: `0x3d` (1540 bytes), `0x3f` (2000 bytes), and `0x4c` (4340 bytes).

**Scope correction (2026-10-23):** those side labels describe the earlier
capture configuration, not a universal physical-panel identifier. Controlled
stock Android left-only and right-only tests both emitted the full
`0x0b/0x0d/0x1a` family while Android mapped their coordinates to the correct
respective halves. See `docs/input-android-roundtrip.md` for hashes and evidence.
Do not route stock pen data by outer report ID alone; nested coordinates and
controller/topology state require further analysis.

The eraser stage also produced distinct 64-byte `0x07` and `0x39` reports.
Short `0x2f`–`0x34` reports accompany transitions and/or fragments. The
generic HID stylus collection ignores these vendor-defined reports, explaining
why its evdev node remains silent; the touch bridge neither consumed nor
blocked them.

Most importantly, the large D6 reports already contain the same nested format
understood by linux-surface `iptsd`. After the normal three-byte HID report
header, they contain nested HID frames followed by report frames beginning at
offset 29. The captured stream includes standard `iptsd` DFT frame types such
as metadata `0x5f`, window `0x5c`, magnitude `0x5b`, touched-antennas `0x5e`,
and detection `0x62`. For example, `5f 00 10 00` is exactly the `iptsd`
16-byte DFT-metadata header. Reusing the existing `iptsd` decoder therefore
avoids creating a signal decoder from scratch.

## `iptsd` proof of concept

Upstream `iptsd` v3 builds on aarch64 Alpine, and its own
`iptsd-check-device` accepts `/dev/hidraw0` as an IPTS touchscreen. It reads the
D6 HID descriptor and metadata, switches reporting mode, and creates both an
`IPTSD Virtual Touchscreen 045E:0C1D` and an
`IPTSD Virtual Stylus 045E:0C1D`.

The only change required to reach the existing decoder was an allowlist in
`ipts::Device::is_touch_data()` for the six complete D6 DFT report IDs. The
clean proof patch is
`patches/iptsd/0001-ipts-accept-surface-duo-2-d6-dft-reports.patch`.
Short D6 reports remain excluded. A fully instrumented live run parsed 1,391
DFT windows and produced 430 evdev events. It validated:

- pen proximity and tip contact (`BTN_TOOL_PEN`, `BTN_TOUCH`);
- pressure, with values from 0 through 3078 on the 0–4096 output axis;
- both tilt axes (`ABS_TILT_X` and `ABS_TILT_Y`);
- the side button (`BTN_STYLUS`); and
- eraser selection/contact (`BTN_TOOL_RUBBER`, `BTN_TOUCH`).

The initial geometry was wrong: the test produced X values only in the
7529–9600 portion of the virtual axis and many samples clamped to 9600. Offline
decoding showed that D6's first DFT axis spans the 30-row panel direction while
its second DFT axis spans both 21-column panels continuously. Upstream `iptsd`
used the single-panel metadata in the opposite order.

`patches/iptsd/0002-dft-map-surface-duo-2-dual-panel-coordinates.patch`
transposes the primary and tilt-transmitter coordinates and selects a
42-column by 30-row combined sensor space. A live eight-corner test then
produced the expected global layout on the 9600 by 7200 stylus axis:

- left display: approximately `(0,0)`, `(4400,0)`, `(4450,7200)`, and
  `(200,7000)`;
- right display: approximately `(4920,0)`, `(9500,0)`, `(9500,7100)`, and
  `(4920,7100)`.

The hinge transition lies near X=4800. This validates panel orientation,
left/right ordering, full-height coverage, and global output association.

## Touch and palm rejection

The same patched `iptsd` instance also emits a virtual multitouch device. A
30-second finger-only baseline produced 838 synchronized frames and 176
tracking-ID transitions. Its observed coordinate range was X=0–9533 and
Y=0–7126, confirming that the dual-panel coordinate correction also covers
touch input.

Palm rejection uses the upstream `iptsd` touchscreen option in
`config/iptsd-surface-duo2.ini`:

```ini
[Touchscreen]
DisableOnStylus = true
```

A 40-second simultaneous capture recorded the virtual touchscreen and stylus
devices independently. No finger or palm contact was emitted while
`BTN_TOOL_PEN` was asserted. One touch appeared only in a 645 ms interval in
which the pen left proximity, and suppression resumed when pen proximity
returned. This validates both palm rejection and automatic touch recovery
after the pen is removed.

The packaged implementation now runs three decoder workers: one touch worker
per panel and one stylus-only worker consuming all six pen report families.
Because upstream `DisableOnStylus` only coordinates devices within one process,
the stylus worker holds a crash-safe advisory lock while the pen is in
proximity; both touch workers suppress and lift their contacts while that lock
is held. Palm rejection was revalidated with this cross-process arrangement.

The virtual pen uses a stable USB identity (`045e:0c20`) with a matching
libwacom tablet definition. GNOME Settings therefore recognizes it as a
graphics tablet. An experiment splitting the stylus stream into separate
`pen-left` and `pen-right` devices made both devices visible in Settings, but
Mutter still mapped each device across the complete two-display desktop. The
split was therefore reverted in favor of the hardware's single combined pen
range.

The combined mapping initially remained compressed into the left panel. The
first workaround stored GNOME's `output` key explicitly as `['', '', '']`.
Although this equals the schema default, making it an explicit value disables
automatic monitor matching. Mutter then applies the identity matrix and the
complete desktop aspect ratio. This produced correct full-width coordinates in
the default orientation, but it also meant the pen had no monitor transform:
after GNOME rotated the tiled logical monitor by 270 degrees in book posture,
pen coordinates were badly displaced.

The libwacom device is now correctly marked `IntegratedIn=Display`, but
automatic matching still cannot identify the tiled monitor. The combined pen
reports about 171 by 120 mm, while each synthetic tile EDID reports 80 by 120
mm; Mutter's automatic candidate scoring compares the input dimensions with a
monitor object and finds no size match. Changing either physical dimension to
game this heuristic would make calibration metadata incorrect.

The live fix instead stores the exact stable tiled-monitor identity at
`/org/gnome/desktop/peripherals/tablets/045e:0c20/`:

```text
['MSH', 'Surface Duo 2', 'DUO2-TILED']
```

Mutter then maps the tablet to the complete DRM tiled logical monitor and
recomputes its matrix when the monitor transform changes. Full-width placement
and the 270-degree rotated book posture were physically validated.

Device package r35 makes this topology-aware association persistent. The root
display-mode helper publishes `both`, `left`, or `right` in
`/run/surface-duo2-display-mode`; a graphical-session path unit invokes a user
oneshot that maps those states to `DUO2-TILED`, `DUO2-LEFT`, or `DUO2-RIGHT` in
the current user's dconf database. Both single-panel mappings and restoration
to TILE were physically validated with correct pen placement. After removing
all live `/etc` and per-user unit overrides, a clean reboot loaded the watcher
from `/usr/lib/systemd/user` and started it automatically. A controlled test
then injected the wrong `DUO2-LEFT` identity while TILE was active; publishing
`both` triggered the packaged watcher and restored `DUO2-TILED` with a
successful service result and no display errors. This avoids falsifying panel
or tablet physical dimensions merely to satisfy Mutter's automatic matcher.

A prior GNOME calibration had also saved an `area` ending near `0.498`, which
clipped the active range to roughly half of the tablet. Resetting `area` to
four zeroes removed that distortion. GNOME's current per-output calibration
UI is still misleading for this one-tablet/two-panel topology and should not
be used until it can calibrate the combined desktop.

## September 11: reassess GNOME calibration after TILE

The user confirms the calibration button is present. Before suppressing it,
recheck the old half-width failure against the current tiled configuration.
GNOME 50.4 exposes one 2688x1892 monitor, with a logical 946x1344 rectangle
at scale 2 and transform 3. The read-only GTK4 probe likewise sees one monitor
covering that logical rectangle. GNOME's calibrator fullscreens on the GDK
monitor, so the old two-output limitation may no longer apply.

Baseline saved in `artifacts/phase30-pen-calibration-baseline-20260911.json`:
area is four zeroes, output is `MSH / Surface Duo 2 / DUO2-TILED`, mapping
absolute, keep-aspect false, left-handed false. No settings or packages changed.
The user confirmed that the calibration screen covers both panels, then
completed calibration. Readback retained the `DUO2-TILED` association and
saved area `[0.006572410464286804, 0.004340261220932007,
-0.006342500448226929, -0.016913294792175293]`, rather than the old half-width
value. The monitor remained at transform 3. No custom Settings patch or
libwacom metadata change was needed. The user confirmed correct panel mapping
after calibration and again after rotating the device. The Settings calibration
item is therefore complete for the current tiled configuration; keep its button.
This does not establish pixel accuracy near the outer edges or solve nonlinear
edge/tilt errors, which remain open. The original zero-area baseline remains
available for rollback.

## Wireless charging

The stock DTBO assigns `ms_pen_charging_gpio` to TLMM GPIO39. The stock
`pen_charger.ko` is a minimal raw-GPIO sysfs driver: its write handler parses
an integer and passes it directly to `gpiod_direction_output_raw()`. Android's
`batteryd` logs and init rules establish the polarity unambiguously:

- raw GPIO value `0` is logged as enabling the pen charger;
- raw GPIO value `1` is used when accessory charging is disabled.

The mainline DTS models this active-low line as a fixed regulator consumed by
the generic `regulator-output` driver. This provides the standard
`/sys/bus/platform/devices/pen-charger/state` userspace switch without carrying
the Android `surface_util` driver. The first live build mistakenly described
the line as active-high. Its `enabled` state produced no pen LED, while changing
the same live GPIO to low immediately illuminated the attached pen's charging
LED. This physically validates GPIO39 and the active-low polarity. Kernel r6
corrects the descriptor so `enabled` drives low and `disabled` drives high.

Device package r31 adds `surface-duo2-pen-charger status|on|off` as the stable
userspace interface to that regulator-output state. Reading status is
unprivileged; changing it remains root-only. A later device-settings UI can
wrap this narrowly scoped command with authenticated policy instead of making
the raw regulator or all GPIO controls writable to desktop users.
