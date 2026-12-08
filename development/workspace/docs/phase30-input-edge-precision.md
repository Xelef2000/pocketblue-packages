# Touch and pen edge precision

## Current priority and outstanding usability failures

September 20 update: pen handoff and r33 writing smoothing are accepted for now;
remaining pen precision is deferred. Resume touch edge/small-target precision.
The pen-first sequence below records the earlier September 11 priority.

User's September 11 instruction: finish pen work first, then return to touch.
Touch is not finished or merely cosmetically inaccurate. Expanding Mobile
Network and Power menus in GNOME Quick Settings is nearly impossible, whereas
Wi-Fi and Bluetooth in the left column, farther from the display edge, work
reliably. A touch intended for maximize can activate the neighboring close
button. Preserve these as explicit real-application regression tests after
edge reconstruction changes; synthetic crosshair results alone are insufficient.

Pen sequence: validate the compositor crash fix, resolve tilt-triggered false
button events, then finish edge/tilt accuracy. r18 is only a provisional
isolated-spike mitigation, not a completed pen fix.

## September 11: unchanged-driver browser baseline

Capture: `artifacts/duo2-touch-edges-2026-09-11T12-06-13.594Z.json`.
The viewport was 1344x946 at scale 2, with both panels tiled at 90 Hz.
All 40 recorded contacts ended with pointerup, with no pointercancel or
overlapping contacts. This controlled page disables native touch gestures;
it does not establish that ordinary application gestures never reject taps.

Each panel's local left-edge targets at x=20.16 repeatedly landed at x=33.5;
right-edge targets at x=651.84 repeatedly landed at x=661.5. Bottom targets
at y=908.16 often landed at y=929.5; top targets at y=37.84 often reached
y=23.5. Repeated identical coordinates suggest saturation rather than merely
a fixed affine offset. Typical movement was small (maximum 9 logical pixels).
The right panel's center also showed a roughly 20-pixel horizontal residual,
unlike the left center; do not blindly apply one more shared curve.

The existing touch curve maps raw normalized x=0.025 to 0.05 and x=0.975
to 0.985, numerically consistent with the observed plateaus. This does not
yet locate the loss in raw hardware, centroid reconstruction, or later input
processing. The next test records raw heatmaps concurrently with timed
browser contacts before changing the decoder or calibration.

No live calibration, service, or package changes were made for this baseline.
Pen uses a separate DFT decoder and horizontal curve. Its nonlinear outer-edge
and tilt-related errors remain untested this session; address after touch.

## Concurrent raw capture

`artifacts/duo2-edge-raw-20260911.bin` contains 1,290 complete timestamped
heatmap records. Browser result:
`artifacts/duo2-touch-edges-2026-09-11T12-12-11.080Z.json`.
The recorder has been stopped; it made no feature-report or mode writes.
The last two browser contacts have no matched raw frame in the capture;
exclude them rather than guessing an association.

All 1,290 matrices have byte-identical first/second and last/penultimate
columns, and last/penultimate rows. The first two rows match in 1,280 frames.
This is evidence of repeated boundary samples already in D6's reports, not
merely compositor clamping. It does not prove the physical electrode geometry
or establish whether the firmware deliberately synthesizes these borders.

For isolated edge contacts, thresholded centroid reconstruction gives exactly
0.5 or 19.5 on the 21-sample axis. Normalizing by 20 and applying the current
curve produces 0.05 or 0.985, matching the browser plateaus. Remaining weak
interior samples can be removed by the deactivation threshold, further limiting
position information. Do not fix this by fitting another curve to one target
distance: the data must distinguish several distances first.

`scripts/analyze-d6-edge-capture.py` reproduces the duplication counts and
compares browser contacts with nearby same-panel raw frames. Exploratory
Gaussian marginal fits that omit the repeated boundary samples are unstable
when only one or two independent samples carry signal: center/width/amplitude
can trade off despite near-zero residual. These fits are diagnostic, not a
validated replacement for IPTSD. No driver or calibration change deployed.

Next: use `touch-edge-capture.html?edges` for repeated 1/3/5/8-percent inset
targets along both horizontal margins, with concurrent raw capture. This
tests whether residual interior signal distinguishes positions within the
plateau before selecting a reconstruction model. Pen DFT analysis remains
separate; touch padding is not evidence of the same pen failure.

## Inset comparison

Raw: `artifacts/duo2-edge-insets-20260911.bin` (1,032 records).
Browser: `artifacts/duo2-touch-edges-2026-09-11T12-18-08.634Z.json`
(32 contacts; last three have no matched raw frame).
At 1/3/5-percent insets the left-side thresholded centroid often remains
at 0.5; on the opposite side, 95/97/99-percent targets repeatedly produce
19.5. Browser errors reach about 27 pixels at the leftmost target and
23 pixels at the 95-percent target. The 8-percent measurements recover some
interior signal but differ between panels. Free center/width/amplitude
Gaussian fits remain underdetermined at these narrow boundary contacts.

This confirms multiple intended positions sharing a decoded coordinate;
it does not establish that all raw position information is absent. Weak
interior signal and amplitude still vary, confounded by pressure/contact
shape. No extra curve or speculative Gaussian replacement is deployed.
Touch precision stays open. Proceed with independent pen DFT and browser
tilt capture using `?pen`, while retaining these touch datasets for replay.

The recorder now handles SIGTERM gracefully so its output buffer is flushed
when stopped, and the browser additionally records wall-clock milliseconds
per sample for more direct timing checks. Earlier unmatched contacts remain
excluded; their cause is not established.

## Pen baseline: contact validity must precede calibration

User reports hover triggering clicks, cursor moving off-screen at the right
edge, and missed taps. The background is now white for pen tests, preserving
red crosshairs and dark instructions for visibility against the black tip.

Browser capture `artifacts/duo2-pen-edges-2026-09-11T12-24-15.844Z.json`
has 20 contacts, but targets 5 and 17 report zero pressure throughout
(51 ms and 1443 ms). Several other contacts last about 1 second and one
lasts 10.5 seconds. These may include unintended contact/target advancement;
do not use the sequence as trustworthy target-to-position calibration data.
Reported tilt commonly reaches 20–49 degrees even in this intended upright
test; that is decoded tilt, not an independent measurement of physical angle.

Raw `artifacts/duo2-pen-edges-20260911.bin` contains 15,238 reports and
hit its 32 MiB bound after about 64 seconds. The unit exited normally and
was already inactive when collection was requested. Later browser events
may lack raw coverage. The recorder now accepts a bounded `--max-mib`
argument for subsequent pen sessions (default unchanged).

Source review shows the decoder can set contact at zero pressure using its
MPP2 contact fallback; zero-pressure clicks alone therefore do not prove
where the error originates. Next isolate hover-only evdev/DFT contact state,
including group/panel association and stale state, before imposing a pressure
threshold that could discard legitimate light strokes. No pressure, driver,
or coordinate-calibration change has been deployed.

## Hover-only control

`artifacts/duo2-pen-hover-events-20260911.jsonl` records 5,371 evdev
events over about 51 seconds of activity; raw counterpart is
`artifacts/duo2-pen-hover-raw-20260911.bin` (about 24 MiB). Both recorders
were stopped after the user completed the pass.

There were 20 BTN_TOOL_PEN entries and 20 exits, no BTN_TOUCH assertions
or releases, and no pressure-axis change events. The capture did not query
initial ABS state, so absence of pressure events is not an independent
absolute-pressure measurement. False hover clicks did not reproduce in this
control. X events ranged 1047..9600 and Y 0..5415, reaching advertised axis
limits; that does not yet locate the edge clipping in the input pipeline.

Next isolate contact-to-hover transition: touch briefly, lift a few millimeters
without leaving proximity, then hover. Repeat on each panel and across the
hinge. Distinguish a stale contact after release from a newly asserted contact
during pure hover before changing MPP2 fallback/pressure thresholds.

## Contact-to-hover pass: spurious side-button pulses

User reported inconsistent timing and one visible Firefox context menu during
hover. Raw `artifacts/duo2-pen-release-raw-20260911.bin` and evdev
`artifacts/duo2-pen-release-events-20260911.jsonl` were collected and both
recorders stopped. There are nine tip-contact assertion/release pairs and
two BTN_STYLUS (331) assertion/release pairs, not one. The button pulses
occur at approximately epoch 1789130636.972 and 1789130660.229, last about
15 ms each, and occur with pressure state zero. Either pulse may be invisible
to the user depending on cursor location/application state. Do not claim an
exact association between the single observed menu and one of the pulses.

`scripts/inspect-d6-pen-buttons.py` walks nested HID/report framing and prints
DFT windows around selected timestamps. Near the first pulse, group 1855373
has a short Type 9 row-0 magnitude spike (sum 3370 versus tens/hundreds in
neighboring groups), with a phase opposed to the position signal. This is
consistent with the decoder's legacy magnitude/phase button path, not proof
that the pen was physically pressed. The second pulse needs further group
state analysis; do not conflate both with the same proven mechanism.

Candidate direction: suppress isolated button assertions while preserving
immediate releases, scoped to D6. Before deployment, replay the captured
false pulses and validate deliberate short/held side-button presses so a
debounce does not silently break legitimate button use. No filtering or
pressure-threshold change is installed. Tip-hover false contact remains a
separate concern; this pass specifically demonstrated side-button pulses.

## Deliberate button control and r18 candidate

Control artifacts: `duo2-pen-button-control-{raw,events}-20260911` under
`artifacts/` (binary raw and JSONL evdev respectively). Six button presses
were recorded, lasting 239.6, 314.1, 254.8, 1246.9, 1875.9 and 1861.2 ms,
with no tip contact. Do not claim all eight requested presses were captured.

Testing IPTSD r18 adds a D6-pen-only 25 ms assertion filter at the uinput
output. Releases and tool lifts reset it immediately; gaps longer than
50 ms or backwards timestamps restart confirmation. It does not modify tip
contact, pressure, coordinates, eraser decisions or other tablets. This is
a bounded workaround for transient button assertions, not a raw-decoder fix.

The production helper is compiled by `scripts/test-d6-button-filter.cpp`;
tests cover isolated spikes, held presses, immediate release, gaps, backwards
time and explicit reset. `scripts/replay-d6-button-filter.py` replays complete
evdev SYN frames: the problematic pass changes 2 button assertions to 0,
the deliberate control preserves 6 of 6, and pure hover remains 0. This is
output-filter replay, not a full DFT or physical regression. Existing r17
patches plus the new patch apply to a fresh source archive.

The shared tux server was idle and its r17 recipe matched the local baseline.
Only the recipe, new patch and helper were copied; build unit
`duo2-iptsd-r18-build` started. No package has yet been deployed to the phone.
Require actual side-button and hover validation before claiming this fixed.

First r18 build stopped at checksum validation because the new checksum entries
were placed ahead of the existing source archive. Reordered them to match
the source list (no digest changed); `duo2-iptsd-r18-retry` passed checksum
validation and applied all patches. Working phone r17 APK was saved as
`artifacts/builds/iptsd-3.1.0-r17.apk`; the original remains in phone APK cache.

Retry build succeeded. r18 APK is saved in `artifacts/builds/` and staged at
`/var/tmp/iptsd-3.1.0-r18.apk` on the phone. Offline installation simulation
selected only iptsd r17 -> r18. Installed with the pen worker stopped and a
restart trap; all three workers are active afterward, pen PID 21705. Only
the pen worker was explicitly restarted. Existing `/etc` calibration files
were retained (`iptsd.conf.apk-new` supplied by APK). Package triggers also
regenerated initramfs and ran boot-deploy successfully; no reboot occurred.
Physical false-click and deliberate-button validation remains pending.

User subsequently reported normal-feeling button behavior and no observed
false presses, explicitly noting this was not a guarantee. Retain r18 as a
provisional mitigation, not proof that all hover-input issues are resolved.

## Clean r18 position baseline

Raw `duo2-pen-r18-edge-raw-20260911.bin`, evdev
`duo2-pen-r18-edge-events-20260911.jsonl`, and browser
`duo2-pen-edges-2026-09-11T13-28-03.336Z.json` are saved under artifacts.
Both recorders were stopped. All 20 targets have normal pointerup, positive
pressure, and 73–237 ms contact duration. Evdev has exactly 20 tip assertion/
release pairs and no side-button assertions. No unintended advances were
reported. This is a usable baseline, unlike the earlier contaminated run.

The browser still shows roughly -20 pixels at some far-left targets,
+12..17 pixels at far-right targets, and -10 pixels near the top. Reported
tilt ranges up to 54 degrees; physical tilt was not independently measured.

`scripts/analyze-d6-pen-positions.py` reconstructs the current primary
interpolator from raw DFT windows near pen-down, before calibration, output
clamping and GNOME transforms. All 20 have same-panel matches within 8 ms.
Target 6 already reaches raw X=0 in this stage (unclamped parabola center
about -0.016 antenna units); target 9 is about 0.000854 normalized. Thus
GNOME cannot be the sole source of the far-left error. MPP2's alternate
position frame yields similar coordinates and does not rescue that edge.

An offline exponent experiment (-1.5 only for truncated interpolation windows,
versus current -0.7) moves outer-edge coordinates inward but also moves hinge
edges; it is not a validated fix and is not deployed. A global coordinate
or interpolation tweak risks worsening already-good regions. Next isolate
tilt dependence at fixed target locations before selecting a correction.

## Tilt run: false buttons recur and Mutter crashes

User reports deliberate rightward tilt caused multiple false right-clicks,
then GNOME exited to GDM; login restored the desktop. User also clarified
that the preceding baseline did not control physical tilt, so its reported
angles alone are not evidence of a tilt-decoder defect.

Preserved `artifacts/duo2-pen-tilt-{raw,events}-20260911` captures (binary
raw and JSONL evdev). Both recorders stopped. The evdev stream includes
13 tip contacts, three BTN_STYLUS pulses lasting about 30.2, 89.8 and
270.0 ms, and one eraser entry/exit. Thus r18's isolated-spike filter is
insufficient for tilt-triggered button errors. Do not raise the debounce
indiscriminately: a 270 ms false pulse overlaps deliberate click durations.
The interrupted run is not valid calibration data.

GNOME Shell PID 15021 crashed at 15:41:03 CEST (reported by coredump at
15:41:05). Core remains on the phone at:
`/var/lib/systemd/coredump/core.gnome-shell.10000.8f7b8d75a3df4e5e9ea3d00267b6a6f7.15021.1789134063000000.zst`.
No live-session debugger was attached. Matching Mutter r7 debug symbols
were downloaded into `artifacts/builds/` and staged separately under
`/var/tmp/duo2-mutter-debug-r7` on the phone, without installing packages.

`artifacts/pen-tilt-crash.gdb` examines this specific core (its explicit
load address is not portable to other crashes). It resolves the stack to:

1. `wl_resource_get_client`, argument x0 = NULL;
2. `meta_wayland_tablet_tool_check_focus_serial`, tablet-tool.c:1121;
3. `cursor_shape_device_set_shape`, cursor-shape.c:195.

GDB shows tool=0xffff85c37110, focus_surface=0xffff8d5dd370,
focus_surface->resource=NULL, current_tablet=0xffff85c17d70. This confirms
the immediate NULL-resource dereference; it does not yet prove the entire
surface/tool lifetime sequence or tie one particular false click to the crash.
GDM and all three input workers were active after relogin.

Mutter r8 candidate rejects a focused surface with no resource before
checking its client. `scripts/test-mutter-tablet-focus.py` compiles the exact
function against data-only doubles: baseline reproduces the invalid NULL
resource call; patched passes six valid/invalid focus scenarios. Patch dry-run
passes. These are focused tests, not a full compositor/lifetime regression.
Server was checked idle and r7 recipes matched before copying only the recipe
and guard patch. Build `duo2-mutter-r8-build` started; phone remains on r7.
Do not resume tilt calibration until the compositor fix has been deployed
and validated. Pen button decoding and edge precision remain open.

## Follow-up: r8 staged and spectral distinction

Mutter r8 build completed successfully. Candidate
`artifacts/builds/mutter-999950.4-r8.apk` is staged at the same basename
under `/var/tmp` on the phone; SHA256
`c4f3c0457b7c4a2314f34871592a37eea66cb75a0a8733465b683050b8a90c08`.
Offline simulation upgrades only Mutter r7 -> r8. The phone's r7 rollback
APK hash matches the saved baseline. Installation/session restart is pending
user readiness; do not assume r8 is installed.

Comparing Type 9 (Button) DFT windows during evdev assertion intervals,
including 25 ms before assertion, shows a strong signal distinction:

* Six deliberate presses: median row-0 / strongest-other-row magnitude ratios
  about 739..2702. Row 0 dominates in 384 of 394 sampled windows, including
  transition windows (16/17, 20/22, 16/18, 83/85, 125/126, 124/126).
* Three tilt-induced false pulses: median ratios 0.004, 0.004 and 0.006;
  row 0 dominates in zero of 31 sampled windows (0/4, 0/8, 0/19).

The existing legacy button fallback checks absolute row-0 magnitude and phase,
but not whether another row dominates. Candidate next step is a D6-specific
spectral-confidence check rather than extending debounce. This comparison
does not by itself validate all pens, weak legitimate presses, eraser behavior
or a complete decoder replay. No spectral filter has been implemented or
installed yet. Preserve immediate release and validate deliberate presses
before claiming the false-button issue fixed.

## r8 deployment (2026-09-11 16:04 CEST)

User approved the session restart. Verified both saved APK hashes and installed
Mutter r8 offline; the transaction upgraded only Mutter r7 -> r8. GDM restarted
successfully and opened the user session. Visual login confirmation is pending.
The independent `phase30-mutter-r8-rollback.timer` is armed for 16:14:33 CEST
to restore r7 and restart GDM unless cancelled after user confirmation.
Recovery script: `artifacts/phase30-mutter-r8-rollback.sh`. Do not assume r8
remains installed after that deadline without querying the device.

User confirmed the pen worked after the restart. Cancelled the rollback timer
and verified it is inactive; Mutter r8 remains installed and GDM is active.
This confirms basic input/session recovery, not yet the tilt crash regression.

Added `scripts/analyze-d6-button-confidence.py` to reproduce the magnitude
comparison directly from raw/evdev capture pairs. Rerun reproduced 384/394
row-0-dominant windows for six deliberate presses versus 0/31 for the three
false tilt pulses, with the median ratios reported above. This is interval-
selected signal analysis, not full decoder replay. Before deploying a spectral
gate, capture deliberate side-button presses while tilted and an eraser control
if supported: the existing positive control did not establish angle coverage.
No new pen decoder or coordinate change was deployed during this follow-up.

## Tilted deliberate-button control and r19 candidate

Captured `artifacts/duo2-pen-tilted-control-{raw,events}-20260911.*` with
Mutter r8 and IPTSD r18. Both capture units were stopped and files copied back.
User flagged the first right-panel click as accidental: interval 10, epoch
1789135750.028, x=6545/9600, is excluded from the intentional-control result.
The remaining 18 intervals match nine left followed by nine right presses.
All have row-zero-dominant windows; median magnitude ratios range about
24.6..95.5, even with the requested upright/left/right tilt sequence.
The captures do not contain explicit per-angle markers, so angle labels are
inferred from the requested order, not independently established ground truth.
GDM and pen worker remained active after the test.

IPTSD r19 adds `0014-d6-reject-off-frequency-side-button.patch`: only D6
(045e:0c1d) side-button assertions require the combined-axis row-zero magnitude
to exceed every other frequency row. Uses 64-bit sums, preserves immediate
release and the existing 25ms confirmation filter. No coordinate, tip pressure,
touch, eraser or other-device changes. False eraser transitions remain a
separate open concern; no eraser control was performed in this capture.

Full packaging patch stack applied to a fresh 3.1.0 archive (older patches
retain their existing offsets/fuzz). `scripts/test-d6-button-confidence.py`
compiled the exact gate and passed scope, assertion/release, tie and overflow
tests with undefined-behavior sanitizer. Not a full decoder replay or proof
against fragmented legitimate presses. Shared server was checked for active
builds, and its r18 recipe matched, before starting `duo2-iptsd-r19-build`.
Candidate is not yet installed; validate physically before calling this fixed.

Build subsequently succeeded (14:14:18 UTC). Saved
`artifacts/builds/iptsd-3.1.0-r19.apk`, SHA256
`b8d9b513fb3545c617671a41036ad28fb5b277e5d78c83cf4a487be2e174c303`,
verified phone copy and offline simulation (only IPTSD upgrade), then installed
via `artifacts/phase30-iptsd-r19-install.sh`. Installation finished successfully;
r19 installed and all three input workers active. Only pen worker explicitly
restarted; no GNOME restart or reboot. APK trigger regenerated initramfs as
with r18. Previous r18 APK remains at `/var/tmp/iptsd-3.1.0-r18.apk`, hash
`b6515a3f7285805c3ec59a5f290ad29f24d3a29d0c7cc34d4c026f192d24e42b`.
Await physical no-button tilted-hover regression and deliberate-button check.

## r19 no-button tilted-hover regression

Three-minute capture on 2026-09-11 18:17:24–18:20:25 device local time
completed automatically. Saved `artifacts/duo2-r19-tilt-hover-{raw,events}-20260911.*`:
29,785 raw reports, 65,586,570 bytes; 11,535 evdev events over 133.14 seconds
of activity. No BTN_STYLUS or BTN_TOUCH transitions were recorded. This is
a successful no-false-click trial, not a guarantee across all angles/positions.
Initial evdev state was not queried by this capture helper.

Two brief BTN_TOOL_RUBBER assertions remain (epochs 1789143540.467791 and
1789143543.154846; about 15.3ms and 15.0ms). Nearby Type9 windows have weak
row zero relative to other rows, consistent with off-frequency leakage, but
r19 intentionally changes side-button assertions only. Capture a real eraser
positive control, if supported, before extending the gate to eraser detection.
There were 181 pen proximity entry/exit pairs; hover continuity is not proven.
Recorded X changes ranged 0..4639 (nominal combined axis 0..9600), so do not
claim both-panel coverage from the requested sequence alone. GDM and all input
workers remain active; no compositor crash/error was logged during the capture
(only login-keyring warnings). r19 deliberate-button regression is still pending.

## r19 eraser positive control; r20 candidate

User confirmed a physical eraser end. Captured
`artifacts/duo2-r19-eraser-control-{raw,events}-20260911.*`; stopped cleanly
after about 96 seconds (12,295 raw reports, 27,073,590 bytes; 6,141 evdev events).
Six contact down/up pairs were recorded in the requested eraser-contact phase.
Two sustained eraser proximity intervals lasted 6.94s and 5.96s, with median
Type9 row-zero/other-row ratios 186.3 and 177.5 (462/463 and 397/398 dominant
windows including transition margins). Two short reentries at lift also had
dominant row zero. By contrast the previous two false-hover eraser pulses had
0/3 dominant windows each, median ratios 0.0138 and 0.0153.
Analyzer now accepts `--event-code 321` for this reproducible comparison.

The six requested side-button holds produced seven output intervals: the third
appears split by a 45ms gap. Nearby Type9 row zero remains dominant, so the new
gate is not indicated as the cause by these samples. BinaryMPP2 group 3173372
has a transient contradictory first-window decision (row4=100857, row5=1690),
consistent with existing binary-state decoding plus re-confirmation delay.
This is not a complete state-machine replay or proof that the user held the
physical switch continuously. Keep held-button continuity open.

Extended patch 0014 to require dominance for eraser assertions as well as
side buttons; r20 preserves coordinates, tip pressure, other-device behavior
and immediate release. Exact-gate tests now include valid/invalid eraser and
non-D6 eraser cases; all passed, and full patch stack applied to fresh source.
Shared buildserver checked idle and r19 recipe matched before starting
`duo2-iptsd-r20-build`. No live r20 installation yet.

Build subsequently succeeded. Saved and verified r20 APK SHA256
`846e2b74a954a971f3887488be2fce8ea629889f18f845a4a0d487e869418563`.
Offline simulation changed only IPTSD. Installed using
`artifacts/phase30-iptsd-r20-install.sh`; service completed successfully and
all three input workers plus GDM are active. r19 rollback APK remains verified
at `/var/tmp/iptsd-3.1.0-r19.apk`. No reboot or calibration changes. Await
physical tilted-hover/real-eraser regression; held-button continuity remains open.

## r20 combined hover and eraser verification

Saved `artifacts/duo2-r20-hover-eraser-check-{raw,events}-20260911.*`.
Capture stopped cleanly after 122.6 seconds: 11,980 raw reports / 26,379,960
bytes; 5,681 evdev events spanning 52.60 seconds of input activity.
No side-button assertions were recorded. The tip-down hover segment had no
contact or eraser assertions. After the separating gap, exactly six eraser
contact pairs appeared, three with X around 2300/9600 (left), three around
7100/9600 (right); each contact occurred with eraser proximity asserted.
All six eraser intervals showed dominant row-zero signal in every sampled
window (112/112, 139/139, 101/101, 81/81, 63/63, 62/62).

User mentioned a possible accidental left-panel touch. There is no additional
pen contact in the hover segment to attribute to that accident. This pen-only
capture cannot exclude a finger touch reported by the separate touch workers.
This is a successful focused regression for false hover clicks/eraser events
and real eraser contacts, not exhaustive reliability or accuracy validation.
Keep r20 installed; held-side-button continuity and pen edge/tilt accuracy
remain open, followed by the explicitly deferred touch precision work.

## r20 held-button regression

Captured `artifacts/duo2-r20-button-hold-check-{raw,events}-20260911.*` and
stopped both capture units. All six requested holds appeared as exactly six
continuous BTN_STYLUS assertion/release pairs: 4.894, 6.245, 5.225, 5.316,
4.399 and 5.720 seconds. First three X positions were about 2100–2340/9600
(left), last three about 6660–7500/9600 (right). No tip or eraser assertions.
8,563 events spanned 65.25 seconds. Three final releases coincided with pen
proximity loss in the same output frame, not interruptions followed by a
second assertion within a hold. GDM and all input workers remained active;
no compositor errors were logged, only login-keyring warnings.

This controlled trial did not reproduce the earlier split hold. Do not claim
that the transient BinaryMPP2 decision glitch has been fixed: r20 does not
change that decision logic. Keep it documented for recurrence, retain r20,
and resume the separately open pen edge/tilt accuracy work without adding
speculative release debounce based on a non-reproducing trial.

## r20 upright edge-position capture

Saved `artifacts/duo2-r20-pen-edge-upright-{raw,events}-20260911.*` and
`artifacts/duo2-pen-edges-2026-09-11T17-13-29.983Z.json`. Browser viewport
1344x946, DPR2, all 20 target rows ended in pointerup with positive initial
pressure. No side-button or eraser assertions. All targets matched raw DFT
samples within about 8ms of browser receipt timestamp.

Right outer targets 13/15/18/20 have outward X errors +15.7/+14.7/+18.2/+16.7
CSS pixels. Left outer target 4 is at browser X=0 (error -20.2px), with raw
pre-curve normalized X about 0.000072 versus target 0.015. Other left outer
errors vary (+2.3, -6.2, -1.7px). Vertical errors generally point up, about
0.3..14.7px. No calibration or interpolation changes were deployed.

Evdev contains 32 contact pairs, not 20. Additional assertions are clustered
around targets 3/4 and right outer targets 13/15/18/20, including multiple
attempts not represented in browser rows. Do not call this a clean 20-contact
calibration: ask whether the user retried targets before interpreting as
contact fragmentation. Reported browser tilt varies and sometimes repeats
unchanged across targets despite instructed upright posture; do not treat
these values as independently validated pen angles or fit tilt compensation
without checking the update path.

User confirmed repeated attempts were needed at the right edge. Treat the
extra contacts there as retries, not evidence that the driver split an
otherwise continuous contact. The first successful browser tap is therefore
selection-biased: missed attempts are absent from the browser target rows.
The short additional contacts at left targets 3/4 are not independently
explained by this right-edge confirmation.

Offline truncated-window exponent experiment (-1.5 instead of -0.7) moves
right outer raw X from about .9941..9987 to .9892..9907 (target .985), but also
moves hinge-edge estimates and interacts with the existing horizontal curve.
Do not deploy this as a fix based on four outer targets: the analysis is not
a full decoder/output-transform replay and the same change alters currently
better-mapped positions. Next measurement should sample several distances
from each horizontal edge to distinguish saturation from a smooth residual.
No live calibration, curve or decoder changes were made in this follow-up.

## r20 dense edge insets and cell-centre hypothesis

Saved `artifacts/duo2-r20-pen-edge-insets-{raw,events}-20260911.*` and
`artifacts/duo2-pen-edges-2026-09-11T18-21-59.635Z.json` (1344x946, DPR2).
User could not reach the rightmost cross because the pointer was off-screen,
and deliberately aimed left. **Exclude target 16 from calibration fitting**:
its recorded position is a compensated tap, not a known physical .995 input.
Target 15 (.985 global, 3% panel inset) already reported browser X=1343.5.
Targets 13/14/15 had X errors +7.3/+19.6/+19.7 CSS pixels with live transforms.

Promising offline geometric model: treat antenna coordinates as cell centres,
`x_centre = (41 * x_raw + 0.5) / 42`, rather than endpoints spaced over 41.
This compares raw estimates directly with known targets; it does NOT include
the existing empirical curve, GNOME area calibration or full decoder state.
For non-compensated right inset targets 13/14/15, raw errors +15.4/+19.3/+16.9
become +0.3/+3.7/+1.0 CSS pixels. Left targets 2/3/4 improve from
-17.8/-15.2/-14.6 to -1.8/+0.4/+0.4. The earlier upright capture's right
outer targets become -3.2/-3.6/+2.5/-2.3 CSS pixels. This is evidence for a
geometric normalization problem, not proof of the physical antenna layout.

Do not simply deploy the affine replacement: interpolation is already clamped
at raw antenna positions 0/20/21/41 near outer/hinge edges. A cell-centre
transform alone maps these inward and leaves the last strip unreachable.
Dense inset targets 1/8/9 still have about 9.3px residual under this model.
Need a justified boundary interpolation/extrapolation model and full output
transform checks, rather than another fitted curve that hides saturation.
No live changes made; r20 remains the baseline.

## r21 horizontal geometry candidate

Extended `scripts/analyze-d6-pen-positions.py` with `--cell-centres` and
`--edge-extension 0.5` for horizontal-only offline evaluation. Half-cell
extrapolation improves dense hinge targets 8/9 to about -0.9/-2.0 CSS pixels
before GNOME transforms; leftmost target 1 is +4.6px. The compensated target
16 remains excluded. These are sample comparisons, not full decoder replay.

New packaging patch `0015-d6-use-horizontal-cell-centres.patch`, IPTSD r21:
use (position+0.5)/42 horizontally on D6, allow half-cell extension of only
truncated horizontal windows, and bypass the previous horizontal empirical
curve. Vertical interpolation/normalization and non-D6 behavior unchanged.
Secondary transmitter uses the same horizontal geometry as the primary to
keep tilt-delta calculations consistent. Actual tilt compensation is not
implemented. GNOME area calibration is retained for now and must be accounted
for when evaluating live residuals. Old curve helper is retained but unused.

`scripts/test-d6-cell-interpolation.py` compiles the exact function with
synthetic profiles and verifies half-cell edge reconstruction, bounded
extrapolation, unchanged legacy bounds/interior and weak-signal rejection.
Tests and existing exact button/eraser gate tests pass under UBSan. Patch
applies after the r20 stack. Shared server checked idle, r20 recipe matched;
started `duo2-iptsd-r21-build`. No live r21 deployment at this point.

Build subsequently completed successfully. Saved r21 APK at
`artifacts/builds/iptsd-3.1.0-r21.apk`, SHA256
`5949b61727a229d6ae41f89ac2b5a94e32ccfc232912beb8d7f38fa497922c29`.
Verified phone copy and offline simulation (only IPTSD upgrade). Installed
using `artifacts/phase30-iptsd-r21-install.sh` with pen-worker restart trap;
r20 rollback remains `/var/tmp/iptsd-3.1.0-r20.apk`. No GNOME calibration
changes. Repeat the dense insets measurement before claiming a live improvement.

## r21 live dense-inset result: better geometry, exposed edge jitter

Saved `artifacts/duo2-r21-pen-edge-insets-{raw,events}-20260911.*` and
`artifacts/duo2-pen-edges-2026-09-11T19-05-03.514Z.json` (16 rows,
1344x946 DPR2). User reports cursor flickering sideways at the right edge of
both panels. Right outer targets 13/14/15 had live horizontal errors
+2.3/+4.1/+6.7 CSS pixels versus r20 +7.3/+19.6/+19.7. Target16 completed
with +4.7px error, but the user has not explicitly confirmed no compensation
on this run. Left target2 remains -10.7px; don't call calibration finished.

Examined consecutive raw Type6 horizontal estimates in windows from 700ms
before to 100ms after targets, excluding frame gaps >=30ms. Near target8
(left panel right edge), a 6.48px jump occurs while row.first remains16;
the old clamp would pin both samples at656px, while the new estimate moves
672→665.5. Near target16 (right outer edge), a10.08px jump occurs with
row.first37, old clamp pins both at1328px, new estimate1332→1342.
These are observed local maxima in sampled windows, not full-trace maxima
or proof all movement is noise. Small/weak off-peak components change while
the window index stays constant; no evidence of panel-coordinate swapping
in these examples. Half-cell extrapolation exposes sensitivity previously
hidden by clamping. Stabilise the boundary estimate without restoring the
unreachable edge, and evaluate motion latency as well as stationary jitter.
No further changes deployed; r21 remains a trial, r20 rollback is available.

## r22 boundary stabilisation candidate

Added `d6-edge-filter.hpp` and packaging patch 0016. Only truncated D6
horizontal position windows are filtered, after tilt calculation. Three-sample
triangular weights 1:2:1 reduce alternating sample noise without changing a
settled coordinate or imposing a new coordinate clamp. Interior samples pass
through exactly. History resets on lift, missing/duplicate group, unavailable
group, nonfinite input, or a different boundary (`row.first`). At about67Hz,
a constant-speed ramp is delayed one frame (~15ms), a step settles after two
frames (~30ms). This is a temporal stabilisation trial, not a validated sensor
noise model; user-visible motion lag must be tested.

`scripts/test-d6-edge-filter.cpp` compiles the production helper with UBSan;
tests pass for interior bypass, resets, group rollover, ramp delay, finite
step settling and no overshoot on the tested step. `scripts/replay-d6-edge-filter.py`
reconstructs horizontal estimates and feeds that compiled helper. It is NOT
a full decoder replay, and local jump metrics include intentional movement.
On r21 capture windows, max steps near targets8/16 fall6.48→2.18 and
10.08→4.34 CSS pixels. Target9 remains11.80px because history is reset;
do not claim the filter removes every discontinuity. Interior targets3–6,
12–14 remain unchanged in this replay. GNOME transforms are not included.

Shared server checked idle, r21 recipe matched, then started
`duo2-iptsd-r22-build`. No calibration, pressure, button, vertical-coordinate,
touch or non-D6 changes. Retain r21 rollback and test steady hover plus slow
movement at both right edges before marking this an improvement.

Build succeeded; r22 APK saved under `artifacts/builds/`, SHA256
`3f22f3a467beedcb9bef08b5ea7360086bc1406617f60d93328bf412f22bd33f`.
Phone copy verified, offline simulation upgraded only IPTSD. Installed via
`artifacts/phase30-iptsd-r22-install.sh`; all input workers and GDM active
after successful completion. r21 rollback remains in `/var/tmp`. Live hover
stability, edge reachability and movement-lag validation are still pending.

## r22 edge-hover/movement capture

Saved `artifacts/duo2-r22-edge-hover-motion-{raw,events}-20260911.*`;
capture stopped cleanly after about156s, 22,531 reports / 49,612,610 bytes.
11,956 evdev events span74.99s of input activity. No contact, side-button or
eraser assertions. There were45 pen proximity entry/exit pairs, so this is
not evidence of uninterrupted hover tracking. GDM and pen worker active.

Exploratory output step metric, considering consecutive in-proximity frames
less than30ms apart within the same output half: left1749 steps, p95~3.22px,
max~24.92px; right2260 steps, p95~3.92px, max~8.82px. These are nominal CSS
pixel equivalents (1344/9600), not measured compositor positions; GNOME
transforms are omitted. The trace includes intended inward/outward movement
and lacks exact stationary-period markers. Do not compare these whole-trace
maxima directly to the earlier per-target windows or claim measured jitter
reduction/latency from them. User only reported done; ask for perceived
flicker and lag before accepting the filter or adjusting it further.

## r22 subjective result and r23 signal-reference correction

User reports flicker unchanged, perhaps slightly better: do not mark r22 a
successful jitter fix. During 4,450 Type6 samples in the activity span, there
were3,178 consecutive valid edge frames, only6 edge entries, and no observed
group-gap/edge-change resets between valid edge samples. The filter is not
primarily being defeated by a continually changing window/group identifier.

Nearest raw samples to all45 evdev proximity exits fail the amplitude check:
30 horizontal-only,14 vertical-only,1 both. Horizontal failures use inner
fit index3 instead of peak index4: inner amplitude is often35..50 while
the original peak is95..258 (one mixed weak case~69). PositionMinAmp is50.
Thus the shifted edge fit loses tracking despite a stronger central signal.

Patch0017, IPTSD r23, keeps PositionMinAmp unchanged but uses the original
peak at index4 as the phase/amplitude reference for D6 horizontal estimates;
fit samples remain the same three in-bounds points. Explicitly reject
nonpositive projected fit amplitudes. Vertical and non-D6 paths unchanged;
retain r22 finite smoothing and r21 geometry. This is not a global threshold
reduction or a hold-last-position workaround.

Offline candidate accepts30/45 nearest recorded loss samples, leaving15
with genuinely weak vertical samples. This is not a full live replay or a
prediction of exactly30 fewer losses in a new test. Saved r21 target estimates
barely change. Added `--peak-phase` to position analyzer. Exact compiled
interpolation tests pass including weak-inner/strong-peak acceptance, weak
peak rejection and wrong-phase rejection. Server checked idle, r22 recipe
matched, started `duo2-iptsd-r23-build`. No r23 installed yet at this point.

Build succeeded. Saved and verified r23 APK SHA256
`17a75a7719f576d7053541a0c93e03cb94c265069b0cd2f1a2c569720c6cec93`.
Offline simulation upgraded only IPTSD. Installed using
`artifacts/phase30-iptsd-r23-install.sh`; successful completion, r23 installed,
all input workers and GDM active. r22 rollback preserved under `/var/tmp`.
No reboot, GNOME restart or calibration changes. Live edge-hover regression
is pending; no claim yet that this fixes visible flicker.

## September15 r23 live edge-hover check

Device reachable by direct SSH at192.168.1.146 (old Wi-Fi-bound proxy no longer
appropriate on this host network). Verified r23 and all input workers before
capture. Saved `artifacts/duo2-r23-edge-hover-motion-{raw,events}-20260915.*`;
stopped cleanly after155s, 16,460 raw reports /36,244,920 bytes. 8,122 evdev
events span65.92s of activity; no tip, side-button or eraser assertions.
35 pen proximity entries/exits remain, many clustered during one segment.

Nearest raw Type6 to each exit (all within0.98ms) classifies horizontal/vertical
validity as:27 (ok, amplitude),5 (amplitude, amplitude),2 (amplitude, ok),
1 (magnitude, amplitude). Unlike r22's edge-reference rejection, the remaining
amplitude rejections here occur at the actual peak under the r23 algorithm.
Most exits therefore involve a genuinely weak vertical signal under existing
thresholds. This does not prove the threshold is ideal or justify reducing it
without a noise/hover-height control. Raw output count comparisons across
different hand motions are not a controlled improvement metric. User reported
done but no subjective flicker/lag verdict yet; ask before accepting r23.

## r23 height comparison: weak signal does not explain all flicker

User reports no major improvement between near-glass and higher hover.
Saved `artifacts/duo2-r23-hover-height-{raw,events}-20260915.*`, stopped both
capture units; GDM/pen active. 7,234 events span41.48s, nine pen proximity
entry/exit pairs, no contact/button/eraser assertions.

Raw candidate horizontal estimates have large consecutive jumps even when
both axes' central peak amplitudes exceed100 (twice PositionMinAmp), packets
come from the same panel, and receipt gap is under25ms. Of1,267 such pairs,
examples jump1320.59→1344.0 (23.41 nominal CSS px) and1321.09→1344.0 (22.91px),
with minimum peak amplitudes145.34/148.38. These are pre-filter estimates,
not compositor cursor measurements; hand motion and height lack exact markers.
Still, strong-signal boundary instability remains alongside weak-signal losses.
Do not keep lowering thresholds or increasing temporal smoothing based solely
on the dropout count. Next investigate robustness of the extrapolated fit,
especially weak off-peak components/near-flat transformed parabolas, against
the saved strong-signal trace. No live changes in this follow-up.

## Multi-component boundary-fit experiment (rejected)

Added read-only `scripts/analyze-d6-boundary-fit.py`. Fits the existing
inverse-power quadratic to additional positive in-bounds components, using
amplitude-derived weights; falls back to existing fit if fewer than four
usable points. On height capture strong-signal consecutive pairs (1267),
p95 step12.23→12.51 CSS px and maximum23.41→23.41: no improvement. On the
r21 inset recording, p95 worsens7.56→8.08px despite slightly smaller maximum.
Reject this candidate; no package change or deployment.

The height recording contains no strong, non-truncated horizontal windows,
so it cannot independently establish an interior signal shape at that same
height. The separate r21 inset capture provides489 strong interior fits with
inferred profile width (antenna units) p5/median/p95~0.718/1.007/1.529.
Using a single assumed fixed width from another capture is not justified.
In strong right-truncated height frames, the second inner component has
median amplitude~7.9% of peak (p5~4.3%, p95~13.0%); inverse-power fitting
makes relative error in these tails influential even with a strong peak.
This supports investigating shape constraints, but does not prove a physical
sensor model or isolate all intentional hand movement.

Next useful controlled data: a slow centre-to-right-edge sweep at constant
near-glass height on each panel, with pauses in the interior and at the edge,
so interior shape and boundary fit can be compared within the same motion.
Keep r23 unchanged rather than deploying the unsuccessful weighted fit.

## Constant-height sweep: MPP2 position stream is a better candidate

Saved `artifacts/duo2-r23-centre-edge-sweep-{raw,events}-20260915.*`;
15,467 evdev events span97.08s. No contact/button/eraser assertions,19 pen
proximity entry/exit pairs. GDM and pen worker remain active.
The weighted multi-component fit again fails to improve maximum steps.
Interior inferred profile widths vary with position and panel within this
sweep (left median~1.54..1.87, right~1.55..1.73 antenna units); right boundary
median~1.25. A single fixed-width boundary fit is not supported.

Extended boundary analyzer `--type 7` for alternate MPP2 positions. Comparing
same-panel samples where Type7 arrives0..8ms after Type6, requiring both
signals >100 peak amplitude and consecutive pairs under25ms:

* Sweep:2370 matched pairs, Type6/Type7 horizontal step p95=3.16/1.37 CSS px,
  maximum=14.25/4.55px. Median/p95 coordinate disagreement0.31/2.34px.
* Height recording:1267 matched pairs, p95=12.23/5.17px,
  maximum=23.41/13.76px; median/p95 coordinate disagreement2.16/9.20px.

These are unsmoothed, pre-GNOME estimates on aligned receipt times, not full
group/state replay or measured physical jitter; include deliberate movement.
Alternate report's target coordinates remain broadly similar, while its
noise is lower in these two recordings. This warrants a D6-specific MPP2
horizontal-position candidate rather than a new empirical calibration curve.
Do not simply emit both reports: Type6 currently synchronizes state and
Type7 arrives later, so naive switching risks alternating coordinates,
additional lag, stale coordinates after proximity loss, or lost support for
pens lacking Type7. Design/test group matching, lift/reset and fallback first.
No live change or new package; r23 remains installed.

## r24 alternate horizontal boundary candidate

The shared local pmaports checkout had moved to `main` for other projects.
Left it untouched. Created detached worktree
`/home/felix/Documents/Projects/DUOLlinux/pmaports-duo2-input-work` from
`surface-duo2-testing`; copied only the verified r23 IPTSD package directory
from the server baseline. New changes live there, not in the shared checkout.

Patch0018 and `d6-mpp2-boundary.hpp` cache valid D6 Type7 horizontal boundary
positions and select them on the next Type6 event only if group is exactly
previous, boundary row.first matches, the sample is finite/in-range and age
is <=50ms. Capture requires matching current primary group, proximity, both
axis magnitudes and valid vertical interpolation. Lift clears cache. Interior,
invalid, missing, stale or different-boundary samples use original Type6.
No extra coordinate events are emitted; primary Type6 cadence and pressure,
buttons, vertical position and tilt computation are retained. Existing finite
edge smoothing remains. This adds about one report interval at a valid edge
(~15ms), roughly30ms total ramp delay with the existing filter; test lag.

`scripts/test-d6-mpp2-boundary.cpp` tests compiled production selection helper:
fallback, exact group, gaps/duplicate groups, boundary mismatch, unavailable
group, lift reset, nonfinite/out-of-range, rollover, age expiry and backwards
clock guard. Tests pass under UBSan; not full decoder/state replay. Initial
r24 build was started before adding the real-time expiry guard; do not deploy
that artifact. Force rebuild with final helper/checksum before installation.

Final guarded rebuild `duo2-iptsd-r24-final-build` completed successfully on
September 15. Installed offline with a pen-worker restart and an EXIT restart
trap; simulation upgraded only IPTSD. Package SHA256:
`b56d9625defadb08c8a6e0edfe11f91b62b858b971367f65cf8b52f0b466b824`.
Install and initramfs/boot-deploy triggers completed successfully; GDM and all
three IPTSD workers are active. No reboot or kernel replacement performed.
Verified r23 rollback APK remains in `/var/tmp/iptsd-3.1.0-r23.apk`.
Physical edge-hover stability and slow-motion lag validation remain pending;
do not count this candidate as a confirmed precision fix.

### r24 first live validation

User reports flickering "reduced a lot" but still present at the right and
bottom edges. Retain r24 as the improved baseline, not a finished edge fix.
User subsequently confirmed a slight delay, noticeable mainly when paying
attention to it; writing feels okay. This validates the latency tradeoff for
this trial, not completion of edge precision work. Retain r24 as the baseline
and avoid adding blanket smoothing to the interior or other axes.

Saved `artifacts/duo2-r24-edge-raw-20260915.bin` and
`artifacts/duo2-r24-edge-events-20260915.jsonl`; bounded captures had already
completed before collection. 18,318 evdev events span129.90s, with70 proximity
entries and69 exits, no tip/button/eraser assertions. GDM and pen worker active.
Proximity transitions remain a separate unresolved observation; this capture
does not distinguish deliberate lifts from tracking losses.

Exploratory raw-coordinate step statistics, consecutive same-HID reports
<25ms apart, both axis peak amplitudes >100 and both samples truncated on
the axis being examined (CSS scales1344 horizontal/946 vertical):

* Type6 horizontal: n2526, p95=9.17px, maximum20.25px.
* Type7 horizontal: n3093, p95=3.97px, maximum11.36px.
* Type6 vertical: n545, p95=3.50px, maximum6.07px.
* Type7 vertical: n3021, p95=1.21px, maximum7.97px.

These are unfiltered estimates including intentional motion, with different
eligible sample populations, not matched comparisons or actual output jitter.
They support further investigation, not copying the horizontal fix directly
to vertical. Current r24 leaves vertical interpolation unchanged. Next inspect
vertical boundary validity/dropouts and matched Type6/Type7 coordinates before
considering a separately guarded vertical candidate. Preserve the improved
horizontal baseline and avoid blanket smoothing that increases all pen lag.

### r25 primary vertical reference candidate

Added read-only `scripts/analyze-d6-vertical-boundary.py`. Same-HID receipt-time
matched Type6/7 pairs (0..8ms, both boundary windows sharing row.first, both
vertical peaks >100) yield2468 pairs in the r24 capture. Among2340 adjacent
pairs <25ms, vertical step p95/max is3.573/7.737px for primary versus
1.101/4.469px for alternate. Median/p95 coordinate disagreement is0/2.646px.
Still not decoded-group matching, output replay, or physical jitter ground
truth; clamped coordinates and intentional movement affect these statistics.
Earlier r23 centre-edge/height captures contain no eligible vertical boundary
windows, so do not provide independent confirmation for this axis.

More concrete: among2959 eligible primary vertical boundary windows, legacy
interpolation rejects196; selecting the peak as reference recovers all196,
with no newly invalid windows in this population. All196 have legacy inner
reference amplitude <50 while the peak is58.18..142.24. This is the same
off-centre-reference eligibility problem previously fixed horizontally.
Peak selection alone does not improve strong-signal jitter (p95/max
3.584/8.354px); treat it as a dropout fix, not a smoothing fix.

Candidate0019/r25 adds an independent `peak_reference` option to the exact
interpolator and enables it only for the D6 primary vertical coordinate.
Preserves vertical limits/normalization, secondary tilt interpolation, all
horizontal behavior including r24, pressure, buttons and non-D6 callers.
No extra temporal filtering, global threshold reduction or calibration change.
Expanded exact C++ interpolation tests pass under UBSan: weak-inner recovery,
unchanged vertical bounds/interior, empty/wrong-phase rejection. Existing
button-confidence test also passes. These are isolated function tests, not a
full live decoder replay. Shared build server checked: no active compilation;
only existing log-reader/other read-only inspection processes. Started
`duo2-iptsd-r25-build`; live deployment and validation pending.

Build subsequently completed successfully. Installed r25 offline with only
IPTSD upgraded; SHA256
`4d5407169cedceabb983c81782e07cc65707ab341fdabbd821fe424c9790f821`.
Installation uses the same pen-only stop/EXIT-restart wrapper as r24; keeps
the verified r24 APK in `/var/tmp` for rollback. Physical bottom-edge tracking
test is next; no calibration changes or reboot requested.

### r25 bottom-edge result and r26 vertical alternate trial

User reports "still jumping around". Stopped active capture units before final
collection: `artifacts/duo2-r25-bottom-{raw,events}-20260915.*`. 7542 evdev
events over52.74s,89 proximity entry/exit pairs, no tip/button/eraser assertions.
Do not claim live dropout reduction from this uncontrolled movement test.
On2133 eligible primary boundary reports, offline legacy rejects482 versus
peak-reference1 (481 recovered, no newly invalid); these are interpolation
eligibility estimates, not89 measured failure causes.

New independent capture supports the alternate vertical stream:1253 matched
boundary pairs and1150 adjacent paired steps. Primary peak-reference vertical
step p95/max5.156/8.354px versus alternate1.452/2.997px. Legacy cross-stream
coordinate disagreement median/p95=.931/3.624px. Same read-only analyzer and
limitations as above; receipt matches are not decoded report-group matches.

Candidate0020/r26 reuses the tested50ms/exact-previous-group cache independently
for vertical boundaries. Requires matching vertical AND horizontal row.first
(key=vertical.first+256*horizontal.first, signed8-bit origins) to reject other
panel/window data; resets at lift and each alternate report. Uses unchanged
vertical bounds/normalization and inversion, peak-reference interpolation,
valid horizontal fit, both magnitudes and current-primary-group match.
Selection occurs after tilt calculation. No vertical temporal smoothing;
approximately one report interval (~15ms) lag only while cache is selected.
Primary invalid positions still lift, so this cannot repair every dropout.
Horizontal r24 behavior, contacts/pressure/buttons and interior stay unchanged.
Expanded exact helper tests cover vertical edge/window mismatch, interior and
reset; UBSan and existing exact interpolation tests pass. Not full pipeline
replay. Checked shared server for active builds before starting
`duo2-iptsd-r26-build`; deployment/physical validation pending.

Build completed successfully and r26 was installed offline after simulation
confirmed only IPTSD changes. SHA256
`0d683febea3cc182663f54aeaafdc9c696f81d7e72bb9416d3697144a237ac5d`.
Verified r25 rollback remains on phone. Installation completed successfully;
GDM and all three input workers active. No reboot or calibration changes.
Await controlled bottom-edge test before accepting the vertical stream trial.

### r26 live result: retain as improved baseline

User reports "much better", jitter basically gone except a little at the
lower-right corner. User subsequently confirmed this affects the lower-right
corner of both panels; do not claim complete edge precision. No explicit
assessment of the added vertical delay yet (r24 horizontal delay was acceptable).
Keep r26 installed and avoid further global smoothing or calibration changes.

Stopped both capture units cleanly; collected
`artifacts/duo2-r26-bottom-{raw,events}-20260915.*`.
Raw12285 reports/27051570 bytes;5033 evdev events over46.70s activity,
50 proximity entries/exits, no tip/button/eraser assertions. GDM and all
three input workers remain active. Counts are not directly comparable to
prior tests with different movement/duration; cannot quantify dropout change.
Offline matched-boundary comparison:870 pairs,792 adjacent paired steps;
primary peak-reference vertical p95/max3.786/6.128px versus alternate
1.946/3.516px. This measures raw estimates including movement, not live output
jitter or cache hit rate. The user's visual confirmation is the live result.
Next isolate the remaining corner and assess vertical lag during writing;
precision checklist remains open.

### Remaining lower-right corners: cache eligibility check

User clarified residual jitter is at the lower-right corner of both panels.
Added `scripts/analyze-d6-corner-cache.py`, a read-only reconstruction of r26
vertical-cache eligibility using decoded metadata group/sequence/type matches,
Python interpolation and capture receipt timestamps as an age approximation.
Not a full decoder replay, live cache instrumentation or measured motion test.
On the r26 recording,454 of459 valid both-axes-truncated samples would select
the alternate vertical cache;3 have no cache and2 have window mismatch.
Only5 eligibility-reason transitions occur within consecutive same-window
corner samples. This includes all captured corner origins, not just the two
reported lower-right corners. Frequent fallback switching is therefore not
supported as the general cause of the residual corner jitter by this capture.
Do not relax the freshness/window guards on this evidence.

Keep r26 unchanged. Next capture stationary near-glass holds at each lower-right
corner and slightly inward, to separate horizontal/vertical jumps and tracking
loss from deliberate movement. No new build or deployment for this diagnostic.

### Focused r26 corner/inward holds

Saved `artifacts/duo2-r26-corners-{raw,events}-20260915.*` after cleanly stopping
capture units.14911 evdev events over109.53s activity,30 proximity entry/exit
pairs, no tip/side-button/eraser assertions. GDM and pen worker active.
User completed left corner/inward/corner then right sequence; no visual
direction assessment supplied. No driver changes.

Vertical-cache reconstruction:3619 of3645 valid corner samples select
alternate,26 missing, no group/window/age rejections. Origins vertical25 with
horizontal16(left) or37(right), matching the requested lower-right corners.
Primary invalid228 includes intentional lifts; not all proven dropouts.

Actual evdev SYN frames preserve unchanged ABS values, exclude gaps >=25ms
and lift transitions. Convert movement using uinput maxima9600/7200 to nominal
landscape CSS1344/946; these are pre-compositor movements, not measured physical
jitter. Ten-second bins relative to first event include hand movement:

* Left corner0..20s: horizontal step p95=2.10..2.24px, vertical1.31..1.45px.
  Inward20..30s:.98/.66px.
* Right corner60..80s: horizontal p95=3.36..4.20px, vertical2.50..3.15px.
  Inward80..90s:.70/.66px.
* Right final corner100..110s: horizontal p95=3.36px; vertical p95=0
  (median Y clamped at7200), but maximum vertical jump4.60px.

Horizontal motion dominates most corner bins, particularly right panel;
occasional vertical excursions persist. This is not an accuracy measurement.
Retain r26. Next compare a corner-only filter candidate offline against both
these holds and earlier moving sweeps, checking motion lag before deploying.
No blanket smoothing, calibration change or relaxed freshness guards.

### September16: offline extra corner-filter comparison

Added `scripts/evaluate-d6-corner-filter.py`, read-only processing of recorded
evdev SYN frames after existing r26 filtering. Geometric gate uses last3% of
each panel's width and height as a proxy, NOT decoded truncated-window state.
Resets on proximity loss, panel/gate change or gaps >=25ms. Nominal landscape
CSS scaling only; no real motion ground truth or end-to-end latency measurement.
Compared two-sample mean, EMA with65% current/35% prior output, and radial
one-pixel deadband. No production changes or remote build.

Focused holds, left1290/right1739 eligible adjacent frames:

* Baseline horizontal step p95: left2.24px/right3.92px.
* EMA .65: left1.68/right2.796px (~25/29% reduction); vertical p95
  .820/1.277px versus baseline1.314/1.971px.
* Two-sample mean horizontal p95:1.82/3.15px, less reduction than EMA.
* Deadband horizontal p95:1.788/3.22px, and can retain a static1px bias.

EMA displacement from original output p95=.959/1.612px, maxima3.242/4.420px.
These are offsets from the input trace, not calibration error. Earlier r26
moving bottom-edge recording has only124/72 gated adjacent frames: EMA
horizontal p95 changes2.80->2.145px /1.68->1.409px. Sparse moving corner data
does not establish natural-writing behavior or accurate movement preservation.

Synthetic67Hz constant-speed ramps20/100/500px/s: extra mean lag7.46ms,
EMA lag8.04ms at each speed; deadband lag50/10/2ms respectively. Reject the
deadband for now because slow motion can stick and retain bias. EMA remains
only a possible corner-local trial, offering modest improvement, not a proven
fix. Any production candidate must use real sensor-window state, group/time
guards and live writing validation rather than this geometric proxy. Keep
r26 unchanged; no new APK or deployment yet.

### September16: r27 guarded corner-filter trial

Implemented `d6-corner-filter.hpp` and patch0021 in isolated pmaports worktree.
The D6-only path applies alpha=.65 EMA to clamped coordinates after r26
reconstruction and tilt calculation, only when both primary sensor axes are
truncated. Both row.first origins form the history key. Passes through and
clears history for interior/single-edge, missing group or invalid coordinates;
first sample after lift, changed window, nonconsecutive group or elapsed time
outside (0,25]ms is unfiltered. Uses steady-clock time, preserves uint32 group
rollover. No contact/pressure/tilt changes or new calibration. Physical scope
is sensor corners, not the offline evaluator's geometric3% proxy, so offline
improvement numbers cannot be assumed to match this live candidate exactly.

`scripts/test-d6-corner-filter.cpp` tests exact helper under UBSan: EMA values,
interior bypass, panel/window reset, gaps/duplicates/missing groups, clock
backwards/same/stale, lift reset, nonfinite/out-of-range, group rollover and
25ms boundary, convergence and steady ramp lag. All pass. Exact interpolation
and button-confidence tests also pass. Patch dry-run/applied with zero fuzz to
local extracted r26 tree. Full pipeline and physical latency still need tests.
Shared server checked before use: no active builds; existing log readers and
read-only inspection processes left alone. Verified server APKBUILD matched
local r26 before updating only this package. Started `duo2-iptsd-r27-build`.
No live deployment yet; phone confirmed r26 with GDM/pen worker active.

Build subsequently completed successfully. Installed r27 offline after
simulation confirmed only IPTSD upgraded. APK SHA256
`3dc2fd177bce81a8bed49c2475d36ec5ce45ce24694c19f04a3dff858a02e9e5`.
Installation completed successfully; GDM and all three IPTSD workers active.
Verified r26 rollback remains `/var/tmp/iptsd-3.1.0-r26.apk` with SHA256
`0d683febea3cc182663f54aeaafdc9c696f81d7e72bb9416d3697144a237ac5d`.
No reboot or calibration changes. Await corner-hover and writing validation;
r27 is a trial, r26 remains the last user-validated baseline.

### September19 r27 retest and bottom calibration limit

User reports jitter a little better, but ~1mm bottom strip unreachable and
nonlinear offset at right edges. Captures completed by timeout; saved
`artifacts/duo2-r27-corners-{raw,events}-20260919.*`.17341 evdev events span
205.66s,69 proximity entry/exit pairs,8 tip contacts, no other reported keys.
Both coordinates reach advertised uinput maxima X9600/Y7200 (Y max110 events).
Thus this recording does not show a hard driver ceiling below the bottom.
No further filtering changes; no explicit writing-lag verdict yet.

GNOME tablet045e:0c20 area was
`[0.0065724104642868042, 0.0043402612209320068, -0.0063425004482269287, -0.016913294792175293]`.
Verified local Mutter `meta-input-settings.c`/native backend interprets this
as left/right/top/bottom padding and maps Y via `(y-top)/(1-top-bottom)`.
Maximum input therefore maps to~.98347, consistent with an unreachable strip.
This is a concrete mapping-limit candidate, not a measured physical width.
Saved original in `artifacts/pen-area-before-bottom-fix-20260919.txt` and changed
only bottom to0.0 via the live user's GSettings, verified readback. Left/right,
top and `['MSH','Surface Duo 2','DUO2-TILED']` output binding preserved. r27 stays
installed, no reboot/build. Await user confirmation bottom is reachable.
Nonlinear right-edge offset remains unresolved and is not explained/fixed by
this linear bottom adjustment; do not replace it with a guessed global curve.

User confirmed after the bottom-padding change: "now I can reach the bottom
of the panel". Retain bottom=0.0; bottom reach is user-validated. This does not
validate nonlinear right-edge accuracy or exhaustively validate both-panel
calibration. Keep right-edge offset and residual corner jitter open.

Prepared a new `?pen&rightedge` measurement mode in
`scripts/touch-edge-capture.html`:30 crosshairs, local panel X=.50,.85,.92,.97,.99
at Y=.20,.50,.80, left panel then right. Upright pen instructions, white
background, smaller12px crosshair for outermost targets, and landscape guard.
Includes `rightEdgeMode` in downloaded JSON. Syntax and nominal1344x946 target
bounds checked. Existing measurement modes retained. Deployed as separate
`/var/tmp/touch-edge-capture-r27-rightedge-20260919.html` and launched Firefox
waiting at Start. Raw capture not started; awaiting readiness. No further
calibration or driver change. User should aim physical tip at target without
compensating for cursor offset; stop/report if a target is unreachable.

User completed page before readiness/raw capture. Saved browser-only result
`artifacts/duo2-pen-edges-2026-09-19T15-18-18.529Z.json`:30 rows,1344x946,dpr2.
No corresponding raw/evdev recording; do not claim raw target reconstruction.
User could not reach rightmost right-panel targets because pointer was offscreen.
Exclude targets20/25/30 from physical target fitting (possible compensated
aim/clipping); their small recorded errors are not evidence of good accuracy.
Right-panel97% targets19/24/29 show first-down X errors+16.2/+12.7/+9.7 CSSpx;
left-panel97% targets4/9/14 show+5.7/+5.2/+.2px. One tap per target, varying
reported tilt (up to~48degrees), and no independent tip-angle ground truth:
cannot fit a trusted nonlinear correction from this single pass.

Current GNOME horizontal area remains left=.0065724104642868042,
right=.0043402612209320068: scale1/(1-left-right), with maximum mapping above1.
Rightward expansion contributes to clipping near the outer right boundary,
but does not establish the complete source of nonlinear offset. Proposed next
diagnostic: back up current area, neutralize only horizontal padding while
retaining top and validated bottom0, then repeat with synchronized raw capture
and upright aiming. Not applied yet. Keep r27 filter unchanged.

### Horizontal-neutral target run

User ready: backed up to `artifacts/pen-area-before-horizontal-neutral-20260919.txt`,
set live area `[0.0,0.0,-0.0063425004482269287,0.0]`, verified readback/output binding.
Started bounded raw/evdev capture and new page; user completed. Stopped captures
cleanly, saved `artifacts/duo2-r27-neutral-{raw,events}-20260919.*` and
`artifacts/duo2-pen-edges-2026-09-19T15-22-52.008Z.json` (30rows,1344x946,dpr2).
8141 evdev events,15 proximity entry/exit pairs,34 contact pairs, no other key
assertions. More contacts than targets; do not interpret all as intended taps.

First-down horizontal median errors across three rows, local X50/85/92/97/99%:
left +1.5/+2.3/+3.26/+7.16/+6.22px; right +3.5/-.2/+2.76/+6.66/+6.22px.
Right97% median previously+12.66px; now+6.66px. This is an uncontrolled repeat
with one tap per target and varying reported tilt, not an exact calibration
effect estimate. Outer99% readings are clipped, not trustworthy fit targets.

Nearest Type7 raw interpolation estimates (horizontal cell centres, peak phase,
half-cell extension) align closely with the target-time observations. All three
left99% positions are exactly combinedX=.5; right first two99% positions=1.0,
third=.999427. Right97% rawX=.989912/.989601/.987353 vs target .985. Thus an
upstream reconstruction/boundary error remains even with neutral GNOME X;
do not attribute remaining error solely to compositor calibration. Nearest
report analysis is not full group/filter replay or physical ground truth.

Keep horizontal-neutral area for this investigation with backup available;
top and verified bottom0 unchanged, r27 unchanged. Next inspect premature
boundary saturation/interpolation; avoid an empirical curve fitted to clipped
99% observations or claiming nonlinear edge precision fixed.

### Unclamped fit inspection; exponent change not deployed

Added `scripts/analyze-d6-edge-saturation.py` to inspect unclamped Type7
horizontal fits near browser first-down times. Sept19 neutral99% delta values
are1.476..1.924 versus target-derived1.29; five of six exceed the1.5 bound.
Raw components still vary; overshooting interpolation precedes clipping.
Removing the clamp alone would not correct accuracy.

Offline exponent-.9 versus default-.7 reduces overshoot on this run, but
older r21 right99% target16 changes raw error-1.33->-10.53px, and right97%
target15+1.12->-3.08px (older target aiming may have compensations; not ground
truth). It would worsen left-edge cases if applied globally. No exponent
change deployed or selected as a reliable physical model.
Across Type7 right-truncated consecutive same-HID reports <25ms, changing
only right-edge exponent reduces clipping, but neutral-run step p95 rises
3.35->4.18px. These metrics include hand movement and no full group replay;
releasing saturation can itself expose motion. Sweep transition checks contain
large deliberate movements and cannot certify continuity. Do not claim safety
from these unlabelled transitions.

Next diagnostic isolates physical tilt: `?pen&boundarytilt` page, local X
.92/.97/.99 at mid-height on each panel, upright/lean body left/lean body right
for each target (18 taps). Small centred crosshairs, white background,
landscape guard and explicit angle prompts. JS syntax checked; deployed
`/var/tmp/pen-boundary-tilt-20260919.html`, Firefox opened waiting at Start.
Capture not started; awaiting user readiness. Driver r27, horizontal-neutral
calibration and bottom correction unchanged. Reported DFT tilt is not an
independent physical-angle measurement, so use the instructed angle labels.

User completed the page before raw capture readiness. Saved browser-only
`artifacts/duo2-pen-edges-2026-09-19T15-29-17.089Z.json`:18rows, correct mode,
1344x946. No raw recording exists for this run. All six99% taps land at panel
boundary (first-down error+6.22px). At97%, upright/left-lean/right-lean X errors
are left+2.66/+10.66/+5.66px and right+10.66/+10.16/+6.16px. One tap per label,
unconfirmed physical angle execution and unreliable/repeated reported tilt
prevent fitting a trustworthy tilt correction. Clipped99% values cannot show
whether angle changes the underlying overshoot. No driver/calibration change.
Need synchronized raw repeat. To avoid another browser-only run, do not open
the next page before capture starts; wait for readiness, start capture, then
launch a fresh page and give movement instructions.

### Synchronized boundary-tilt repeat

Saved `artifacts/duo2-r27-boundarytilt-{raw,events}-20260919.*` and browser
`artifacts/duo2-pen-edges-2026-09-19T15-31-52.659Z.json` (18rows,1344x946).
Stopped bounded capture units; GDM/pen worker active.4620 evdev events,
8 proximity entry/exit pairs,33 tip contact pairs for18 targets, no other keys.
Extra contacts are not individually labelled; nearest-report alignment is
not necessarily the exact previous-group coordinate selected by the driver.

At97%, first-down X errors for upright/left/right prompts:
left+5.16/+7.16/+7.16px; right+6.16/+10.66/+8.66px.
Right97% and99% reported tilt remains exactly[31,10] for all six browser
first-down samples, despite different angle prompts. Left92% reported
tiltX~31 versus left97%~0, which also raises a position-dependent tilt question.
Do not infer actual pen attitude from these decoded values. Need confirmation
physical angle instructions were followed before diagnosing stale/bad tilt.

Nearest Type7 unclamped fits still overshoot. Fixed-.9 candidate is not
validated: left99% candidate errors-6.35/-5.57/-3.83px, while right99% gives
-.58/+1.07/-11.15px. Last raw estimate differs materially from browser clipping,
so do not fit corrections to isolated nearest reports; full group/filter
alignment and contact selection would be required. No live changes, r27 and
horizontal-neutral/bottom0 calibration retained.

### Corrected physical-tilt repeat (September19)

User clarified prior run missed angle instructions; do NOT use that run as
evidence that physically changing tilt failed to update reports. Repeated
with explicit upright/left/right prompts and capture running before page launch.
Saved `artifacts/duo2-r27-tiltrepeat-{raw,events}-20260919.*` plus
`artifacts/duo2-pen-edges-2026-09-19T15-35-34.199Z.json` (18rows).
6307 evdev events,23 proximity entry/exit pairs,22 contact pairs; extra contacts
not individually labelled. GDM and pen worker remain active.

First-down X errors upright/left/right at99%:
left+4.72/-10.28/+6.22px, right-.78/-8.28/+5.22px. At97%:
left-1.34/-6.84/+4.16px, right+1.66/+.66/+2.66px.
Physical tilt affects measured position, though taps/clipping confound exact
error magnitude. Upright results differ substantially from prior assumptions;
a fixed exponent/curve fitted to mixed-angle samples is not supported.

Reported right tilt stays[33,7] from targets12..18. Inspected Type6 secondary
row1 in +/-100ms windows around each browser first down: all13..14 reports
per target13..18 fail at least one axis magnitude>10000 test. Some preceding
92% windows have valid tilt updates; other windows fail horizontal fit.
Default dft_tilt_min_mag=10000 verified in local source; no active override
found in phone config. Code updates angle only on successful secondary fit,
otherwise retains previous angle. This supports stale tilt as a real issue
on the corrected-angle run, not a basis for lowering thresholds blindly.
No live changes. Next address invalid/stale tilt semantics and determine whether
usable secondary information exists before applying tilt-based tip correction.
Do not advertise stale-angle reset alone as a fix for coordinate accuracy.

### r28 stale-tilt candidate prepared, not deployed

Added patch0022 and bumped isolated-worktree IPTSD recipe to r28. D6 resets
altitude/azimuth before each valid primary report's secondary tilt attempt and
on lift. Existing successful calculation overwrites neutral values. Other
devices retain previous behavior. Zero produces neutral ABS tilt in current
uinput conversion; this is an invalid-data fallback, NOT measured uprightness.
No thresholds, coordinates, pressure, buttons, geometry or calibration changed.
Potential visual brush-angle changes on weak/valid transitions require live
validation. Current TipDistance remains default0 (phone only has commented
setting); stale tilt currently does not drive IPTSD tip-position compensation.
Thus this correctness fix is not itself a coordinate-accuracy fix.

Reconstructed exact r27 source from local release archive and package patch
stack in `/tmp/duo2-r28-source.lQuC8N/iptsd-3.1.0`, then applied0022 with zero
fuzz. `scripts/test-d6-stale-tilt.py` compiles exact primary tilt block with
measurement stubs under UBSan: magnitude failure on either axis, exact10000
threshold, invalid fit, recovery and non-D6 behavior pass. Existing exact
interpolation/button tests also pass. Not a full build/replay or lift runtime
test. Package source checksum updated.

Secondary signal inspection, right-panel targets13..18 +/-100ms: median row1
vertical magnitudes71/61/5/5/8/1 and horizontal13/52/9/11.5/7625/10, compared
with required>10000 on both axes. Median vertical peak amplitudes~1..8 versus
minimum50. Some intermittent fits remain, but simply lowering tilt magnitude
threshold cannot provide dependable continuous secondary position here.

Build blocked by infrastructure: tux@192.168.1.250 returns No route to host
(checked twice), felix@cool-pi times out. Local pmbootstrap exists but sudo -n
requires authentication. No remote checkout changed, build launched, APK
installed or phone restart. Phone remains r27 with horizontal-neutral area and
validated bottom0. Resume build on available server after checking occupancy,
or user can build using isolated worktree; do not use shared main checkout.

Server restored September19. Confirmed idle and remote APKBUILD matched local
r27 after excluding only new r28 recipe changes; updated only IPTSD recipe and
0022. `duo2-iptsd-r28-build` completed successfully. Re-ran local exact primary
tilt test (pass). APK SHA256
`531811574b50c0ca5ad0b45b0851552f044bf004b0a4f8bde79df02c5eda3a53`.
Offline simulation showed only IPTSD upgrade; installed using pen-worker
stop/EXIT-restart wrapper. Installation successful; GDM and all three IPTSD
workers active. Verified r27 rollback APK remains in `/var/tmp` (SHA256
`3dc2fd177bce81a8bed49c2475d36ec5ce45ce24694c19f04a3dff858a02e9e5`).
No calibration changes or reboot. Await live centre-to-edge tilt validation;
edge accuracy and usable physical tilt at weak-signal boundaries remain open.

### r28 hover-only validation: no usable secondary signal

Saved `artifacts/duo2-r28-tilt-{raw,events}-20260919.*` after stopping captures.
10838 evdev events over66.14s,20 proximity entry/exit pairs, no contacts/buttons.
ABS events contain only X/Y; no tilt transitions. Raw Type6 secondary row1
fails the default both-axes magnitude test for all4132 reports (2214 left,
1918 right), so this run cannot exercise valid-tilt recovery even in interior.
Do not infer a recovery regression or claim recovery passed. Constant neutral
ABS values can be suppressed by the input subsystem; absence of events alone
does not prove their value. Read-only EVIOCGABS queried current tilt afterward.
Next validation should include actual pen contact: prior tap captures have
valid secondary tilt windows, unlike this hover-only sample. No code/config
changes; r28 remains installed, GDM and pen worker active.

Unprivileged EVIOCGABS initially denied; retried read-only under sudo and
confirmed current ABS_TILT_X/ABS_TILT_Y are both0. No input grab or writes.

### r28 contact validation: neutral fallback and recovery exercised

Saved `artifacts/duo2-r28-contact-{raw,events}-20260919.*` and
`artifacts/duo2-pen-edges-2026-09-19T15-56-02.025Z.json` (18targets), after
cleanly stopping captures.6003 evdev events over92.70s,35 proximity entry/exit
pairs,27 tip contact pairs.125 updates on each tilt axis. GDM/pen active.
Browser first-down tilt now includes both neutral and measured angles rather
than the repeated stale right-edge angle in the older capture.

Reconstructing SYN frames with unchanged ABS state (initial tilt assumed0,
consistent with prior query): nonzero middle frames36left/33right; nonzero
edge frames15left/16right. Within same-panel proximity segments,13 transitions
to nonzero on each panel and12left/13right to zero. After the final browser
target, extra middle taps show14left/8right nonzero frames plus neutral frames,
demonstrating recovery after the edge sequence on both panels.
Raw Type6 secondary eligibility model: left51eligible/1941below-magnitude/
2invalid-fit, right49eligible/1465below-magnitude. Not exact full decoder/event
alignment; do not claim every output validated against a specific report.

Retain r28: live test exercises measured updates, neutral fallback and recovery.
This is scoped stale-reporting validation, not robust continuous tilt support.
Weak secondary information persists, so do not enable tip compensation or fit
an angle-dependent coordinate curve from neutral fallback values. Edge accuracy
remains open; calibration and thresholds unchanged.

### Secondary transmitter survey: Type7 row1 is a candidate, not yet deployed

September19: added read-only `scripts/analyze-d6-secondary-candidates.py`.
Primary reference: linux-surface's [Pen DFT data format](https://github.com/linux-surface/linux-surface/wiki/Pen-DFT-data-format)
identifies Type6 row1 and Type7 row1 as secondary-transmitter rows, with some
Type7 semantics explicitly uncertain. The [DFT analysis project](https://github.com/iwanders/analysis-ithc-iptsd)
also describes contact-dependent secondary rows. These support investigation,
not treating all strong rows as interchangeable measurements.

Replayed the existing captures with both primary magnitudes >2000, both
secondary magnitudes >10000 and finite interpolation. No live config changes.

| Capture | Primary Type6 eligible | Type6 row1 fits | Type7 row1 fits | Additional previous-group candidates |
| --- | ---: | ---: | ---: | ---: |
| r28 contact | 1911 | 100 | 770 | 634 |
| r28 hover | 3833 | 0 | 634 | 607 |
| r27 corrected tilt repeat | 2207 | 63 | 471 | 386 |

Type7 counts have their own primary denominator, so do not divide them by
Type6 counts directly. Last column models use only when direct Type6 tilt is
missing: same panel, immediately preceding group (unsigned wrap), receipt age
0..25ms, same primary vertical/horizontal window origins. Cache clears on a
failed newer Type7 report or invalid primary, and Type7 capture requires its
group to match the most recent Type6 group. This would raise candidate coverage
from 5.2% to38.4% for contact, 0% to15.8% for hover, and2.9% to20.3% for the
corrected tilt-repeat capture. These are offline eligibility counts, not usable
angle accuracy or a full event-pipeline replay. No physical displacement bound
has yet been applied to these counts.

For same-panel/group row1 pairs with Type7 receipt within8ms of Type6, relative
secondary-minus-primary offset disagreement is median0.034 / p95 0.234 antenna
index units (99 contact pairs), and0.059 /0.211 (61 tilt-repeat pairs). Axes have
different physical scales: these are not millimetres or angle errors. Both
vectors are calculated entirely within their own report, avoiding mixed-time
primary/secondary subtraction. Several extreme-right targets still have no
Type7 secondary measurement. Type6 row2 sometimes gives very large relative
offsets despite passing magnitude/fit checks; do not enable it as a fallback.

Next implementation experiment, if pursued: D6-only Type7-row1 fallback for
tilt, preserving primary event cadence, preferring valid direct Type6 tilt,
requiring group/age/window/proximity validity, finite geometry and a physically
plausible normalized transmitter separation. Cache a same-report relative
vector, never combine old secondary position with new primary position. Clear
on lift/invalid data, retain r28 neutral fallback, and keep TipDistance0. Add
exact helper tests for expiration, wrap, window changes, invalid data and lift
before a package build. Validate actual tilt/recovery with the user afterward.
This is separate from coordinate correction: more tilt samples alone cannot
fix edge accuracy while tip compensation remains disabled.

Phone remains r28; no new package built or deployed during this survey. No
build-server usage, calibration changes, service restarts or capture prompts.

### r29 experimental Type7 tilt fallback

User requested a live trial. Added0023 and `d6-secondary-tilt.hpp` in isolated
pmaports worktree, package3.1.0-r29. Relative primary/secondary displacement is
computed within Type7, normalized using the existing physical dimensions and
transmitter separation. Reject nonfinite vectors and normalized length>1.
At the next Type6 event, use only preceding group, same two-axis window origin,
age0..25ms; valid direct Type6 tilt takes precedence. Clear on lift and each
new Type7 before validation. Other devices, coordinates, pressure/button logic,
event cadence and TipDistance unchanged. This is an experimental tilt-reporting
change, not an edge-position correction.

Exact helper test `scripts/test-d6-secondary-tilt.cpp` passes under UBSan:
expiry/boundary age, backwards clock, group gap/wrap, window mismatch, absent
groups, invalid vectors and reset/recovery. Extended exact primary tilt-block
test confirms fallback selection, direct precedence and neutral after cache
loss, plus previous threshold/invalid-fit/non-D6 tests. Full package build
started on idle tux@192.168.1.250 (`duo2-iptsd-r29-build`); remote APKBUILD
matched local r28 before changes. Updated only recipe/new patch/new helper.
Deployment and physical validation pending.

Initial build failed because the new checksum entries were placed before the
source archive entry (abuild requires source order). Corrected ordering without
changing any expected source digest; retry `duo2-iptsd-r29-build-retry` completed
successfully. APK SHA256
`df1a0ede72f3b4e3c9095e7731c631d4e7518a7272123f08be56f36c8d0a59a8`.
Offline APK simulation showed only IPTSD upgrade. Installed via
`artifacts/phase30-iptsd-r29-install.sh`, stopping pen worker and restarting via
EXIT trap. Install unit completed successfully; r29 installed, all three input
workers and GDM active. No reboot/calibration changes. r28 rollback APK verified
on phone. Physical tilt test pending user readiness; no capture or browser
test started yet. Planned `?pen&tilt`18-target test plus middle contact recovery,
with raw/evdev captures started and checked before opening the browser page.

### r29 live tilt trial: fallback exercised, edge gaps remain

Started and verified both capture units before opening the18-target `?pen&tilt`
page. User completed test. Stopped captures before retrieval; saved
`artifacts/duo2-r29-tilt-{raw,events}-20260919.*` and browser
`artifacts/duo2-pen-edges-2026-09-19T16-16-00.155Z.json`. All18 targets completed;
GDM and pen worker active afterward. No calibration changes.

Added `scripts/summarize-pen-tilt-capture.py` (SYN_REPORT reconstruction,
initial tilt assumed zero following worker restart).5310 events over83.41s,
54 proximity pairs,25 contact pairs, no side-button/eraser events. Nonzero tilt
650/1219 proximity frames (53.3%), versus100/1901 (5.3%) in r28 contact capture.
These are event-frame proportions across different physical motions/durations,
not controlled accuracy measurements or time-weighted availability. Tilt-axis
updates1440 versus250 previously; more updates alone do not establish quality.

Middle nonzero frames246/332left,199/249right; edge114/398left,91/240right.
After final target, extra middle taps produce54left/77right nonzero frames,
plus28left/6right neutral frames. Recovery exercised on both panels. Browser
first-contact horizontal tilt signs follow left/right lean prompts where
signal exists; targets2,11,16,18 report neutral and raw Type7 row1 is also absent
within100ms of those contacts. Upright prompts are not measured ground truth:
there are nonzero vertical/horizontal offsets in some upright samples.

Raw survey:126 valid direct Type6row1 fits out of1220 primary-eligible frames,
686 Type7row1 fits,543 additional previous-group/same-window candidates before
physical-vector rejection. Same-group vector disagreement median0.034 and
p95 0.185 antenna-index units over123 pairs. Live nonzero coverage well above
direct-only eligibility supports that the fallback is being exercised, but
this is not a sample-by-sample full-decoder replay. Proximity pair counts differ
from earlier capture; cannot infer a tracking regression from unconstrained
motion alone. No subjective unexpected-click/jump feedback supplied with done.

Retain r29 provisionally for further work: tilt availability and recovery
improved, but continuous edge tilt and nonlinear edge coordinate accuracy remain
open. TipDistance stays0; do not claim this trial corrected coordinates or use
zero fallback values as measured upright angles for fitting compensation.

### Next: repeated upright edge targets, no compensation yet

Reviewed r28/r29 browser first-down errors against tilt prompts. r29 left
middle lean-left/right horizontal errors -9/+8 CSSpx with tilt -20/+20deg;
right middle errors0/+2px with tilt -11/+20deg. Right97% errors+1.66/-6.84/
+3.66px for upright/left/right, but first and third have unavailable tilt.
Uncontrolled aiming and angle variation prevent fitting one reliable correction
from these18 samples. Do not enable TipDistance or recalibrate on this evidence.

Prepared `?pen&edgeprecision` mode in `scripts/touch-edge-capture.html`:24
upright taps (3 repeats at localX .5/.92/.97/.99, middleY, each panel), white
background,12px red crosshair, landscape guard. Aim at target, not cursor.
JS mock-start test verifies24 in-bounds targets,12 per panel, none in hinge.
Copied to `/var/tmp/pen-edgeprecision-r29-20260919.html` but did not open page
or start capture: await user ready, then record raw/evdev before opening it.
Purpose is repeatability and edge-geometry assessment, not automatic calibration.
Phone still r29 with unchanged GNOME area and TipDistance0.

### r29 repeated upright edge capture: repeatable extrapolation overshoot

User completed24 targets. Stopped both units before copying
`artifacts/duo2-r29-edgeprecision-{raw,events}-20260919.*` and browser
`artifacts/duo2-pen-edges-2026-09-19T16-29-56.796Z.json`. Geometry1344x946,
DPR2;24 pointerup rows. Pen worker/GDM active. No subjective report with done.

First-down horizontal errors in CSSpx, median of3 taps (range in parentheses):

| Local target X | Left panel | Right panel |
| --- | ---: | ---: |
| 50% | +4.50 (4.50) | +3.50 (2.50) |
| 92% | +0.26 (3.00) | +1.76 (2.00) |
| 97% | +4.66 (3.00) | +4.66 (4.00) |
| 99% | +6.22 (0.00) | +6.22 (2.50) |

Five of six99% first taps land at panel right edge minus0.5CSSpx. Raw nearest
Type7 fit confirms extrapolation overshoot: right-truncated fit delta1.633..1.800
versus target1.29, exceeding current1.5 interpolation clamp. At97%, delta
0.975..1.099 versus target0.87. Receipt offsets are within3.5ms but nearest
Type7 is not exact full-pipeline alignment. This supports a decoder boundary
issue, not solely global desktop calibration or imprecise aiming. The upright
prompt is not angle ground truth; reported tilt around92% is sometimes34deg,
so do not derive physical tip compensation from this run alone.

Compared right-truncated nearest-report fits across5 recordings. Median
absolute **unclamped** horizontal error for exponents -0.7 / -0.8 / -0.9:

| Capture | n | -0.7 | -0.8 | -0.9 |
| --- | ---: | ---: | ---: | ---: |
| r29 repeated upright | 12 | 9.14 | 2.75 | 1.27 |
| r29 tilt | 6 | 3.20 | 2.32 | 3.70 |
| r28 contact | 6 | 2.79 | 2.53 | 2.58 |
| r27 corrected tilt | 12 | 3.58 | 2.80 | 4.94 |
| r27 neutral-area | 12 | 8.38 | 3.43 | 1.19 |

Do not compare these unclamped errors directly with browser error or call this
full replay. -0.9 overfits upright tests and worsens tilted tests. A conservative
-0.8 **right-truncated horizontal primary-only** experiment is the next
candidate, preserving interior/vertical fits, secondary tilt fits and reachability.
Must check transition continuity and exact interpolation tests before deployment;
the r29 tilt run's worst fit worsens6.42->7.15px even with -0.8. No candidate
deployed yet; r29/calibration remain unchanged.

### r30 boundary-coordinate experiment prepared

Added0024 in isolated IPTSD worktree, pkgrel30. Optional coordinate-only
interpolation path changes exponent from configured value to value-0.1
(default -0.7 to -0.8) only for right-truncated horizontal primary fits.
Smoothstep blend starts at original extrapolation delta0.5, reaches full weight
at1.0, then retains existing half-cell clamp. Type6 recalculates horizontal
coordinate after tilt; Type7 boundary-position cache uses the same correction.
Both transmitter fits for Type6/Type7 tilt remain unchanged. No extra smoothing,
calibration, pressure/button changes or vertical correction.

Exact extracted C++ interpolation test under UBSan passes old cases plus
unaffected left/interior/vertical fits, finite monotonic synthetic sweep across
window transition (<.03 antenna-unit step per .01 input), and outer half-cell
reachability. These synthetic tests are not a hardware guarantee. Exact primary
tilt-block tests still pass. Idle build server checked; remote r29 recipe hash
matched local baseline. Started `duo2-iptsd-r30-build`, physical trial pending.

Extended nearest-Type7 diagnostic with actual tapered correction and clamps.
Median absolute modeled CSSpx error baseline -> candidate (right-truncated only):
r29 upright6.72->2.75; r29 tilt3.20->2.09; r28contact2.79->2.38;
r27tiltrepeat3.58->2.59; r27neutral6.72->3.43. Some individual errors worsen:
r27tiltrepeat maximum12.14->14.49px. Not full replay: omits cache/event alignment,
temporal smoothing, compositor rounding/calibration; contact aiming is unverified.
This justifies a reversible live trial, not claiming precision solved.

r30 build completed successfully. APK SHA256
`08181a603c6d477ddef46c866c3380f06566e235bc2e0ec26204f59a74b76557`.
Simulation confirmed only IPTSD upgrade; installed using
`artifacts/phase30-iptsd-r30-install.sh` with pen stop/EXIT restart. Install unit
inactive/Result success, installed r30, all three input workers and GDM active.
GNOME area remains [0,0,-0.0063425004482269287,0]. r29 rollback retained/verified.
Await user ready to repeat24 upright targets. Start new raw/evdev captures
before opening `/var/tmp/pen-edgeprecision-r29-20260919.html?pen&edgeprecision`
(page filename denotes its creation, not the installed driver version).

### r30 upright validation: less overshoot, no boundary-clipped first taps

Started raw/evdev captures and verified active before opening the24-target page.
User completed test. Stopped captures and saved
`artifacts/duo2-r30-edgeprecision-{raw,events}-20260919.*` plus browser
`artifacts/duo2-pen-edges-2026-09-19T16-41-56.222Z.json`.
24 pointerup rows, same1344x946/DPR2 geometry. GDM/pen active afterward.

Median first-down X errors in CSSpx, r29 -> r30 (three taps per cell):

| Panel / target | r29 | r30 |
| --- | ---: | ---: |
| Left50% | +4.50 | +2.00 |
| Left92% | +0.26 | +1.26 |
| Left97% | +4.66 | +2.66 |
| Left99% | +6.22 | +2.72 |
| Right50% | +3.50 | +2.50 |
| Right92% | +1.76 | +2.76 |
| Right97% | +4.66 | +4.16 |
| Right99% | +6.22 | +5.22 |

Across12 edge targets (97/99%), median absolute error6.19->3.44px and maximum
8.16->5.72px.99% first-downs at right boundary minus0.5CSSpx:5/6->0/6.
Improvement is stronger on left; right residual remains. Interior differences
show physical repeat variability: this code does not alter interior fits.
No claim of controlled statistical significance, full tilt robustness or solved
precision. User supplied done without subjective feedback.

Evdev6447 events over27.79s of activity,5 proximity pairs,26 contacts; no
side-button/eraser events. Nonzero tilt712/1626 proximity frames; r29 tilt path
retained. Keep r30 provisionally. Next validate tilted contacts (existing18-target
tilt page), because offline comparison showed some tilted samples can worsen.
No additional code, calibration or tip-compensation changes in this turn.

### r30 tilted-contact validation

Collected `artifacts/duo2-r30-tilt-{raw,events}-20260919.*` and browser
`artifacts/duo2-pen-edges-2026-09-19T16-48-27.267Z.json` after stopping captures.
All18 targets completed with pointerup, unchanged1344x946/DPR2 geometry.
GDM/pen worker active.6133 evdev events over61.06s,28 proximity pairs,20 contacts,
no side-button or eraser events. Tilt nonzero658/1575 proximity frames; some
edge contacts still neutral. No extra post-test middle taps requested/performed.

At97% targets (six taps covering both panels and three angle prompts), median
absolute first-down horizontal error r29 4.16 -> r30 3.00 CSSpx, max6.84->6.34.
Left panel upright/left/right errors +2.16/-6.34/+0.66; right panel
-0.34/-5.84/-3.84. Some individual targets worsened (notably left lean-left),
so this is not universal improvement. Interior median absolute error3.75->5.25
despite unchanged interior math, demonstrating uncontrolled physical variation.
Do not interpret comparison as a controlled statistical regression test.

Retain r30 provisionally: upright edge improvement and reduced clipping remain
supported; this tilted run does not show aggregate worsening at tested97%
positions, but angle-dependent offsets and more extreme tilted edges remain
unresolved. User supplied done without subjective assessment. No calibration
changes or additional package deployment. Next work should target remaining
edge bias without assuming tilt values are reliable physical ground truth.

### Pending r30 height/corner validation

Before further coordinate changes, prepared `?pen&rightedge&corners` mode:
30 upright taps, localX .50/.85/.92/.97/.99 at Y .03/.50/.97 on each panel.
Includes interior/transition controls and top/bottom-right targets, unlike the
recent mid-height-only trials. Existing rightedge mode without corners retains
its old .20/.50/.80 rows. Saved mode flag in JSON. JS mocked start verifies30
in-bounds targets,15 per panel, correct heights and no hinge target.
Page copied to `/var/tmp/pen-edgeheights-r30-20260919.html`; await user ready
before capture and page launch. Phone r30, GDM/pen active, calibration unchanged.
No new build or build-server access. This is a validation/diagnostic capture,
not automatic calibration; do not infer physical accuracy solely from tilt.

### r30 height test results: bottom-right vertical offset to investigate

Collected `artifacts/duo2-r30-edgeheights-{raw,events}-20260919.*` and browser
`artifacts/duo2-pen-edges-2026-09-19T17-21-35.043Z.json` after stopping captures.
30 pointerup rows,1344x946/DPR2. GDM/pen active.10779 events over55.90s of
activity,21 proximity pairs,33 contact pairs; no side-button/eraser events.
User supplied done without subjective jitter/missed-tap feedback.

Signed first-down median X/Y error (CSSpx over five X positions per row):
left top -1.78/-0.38, middle+4.26/-1.50, bottom-1.34/+9.38;
right top+1.30/-2.38, middle+1.26/+1.50, bottom+2.50/+6.38.
Horizontal97/99% results vary: left middle97% outlier+9.16px, but top and
bottom corner horizontal errors mostly small. Cannot fit a global X correction
from one sample per target. No first-down99% target sits at the right boundary.

Distinct remaining pattern: bottom centre Y errors+1.88left/+0.38right, versus
bottom85..99% X targets +8.88..10.38left and+5.38..8.38right. Nearest valid
Type6/Type7 primary vertical estimates, normalized and mapped through current
GNOME top-area correction, already show those errors within roughly0.8CSSpx
of browser first-down. Receipt lag <5ms. These rows have first=24 and both
adjacent vertical components present: not the truncated vertical fallback or
corner-filter branch at these sample positions. r30 does not modify vertical
interpolation. This is not evidence of a new r30 vertical regression.

Raw agreement localizes the estimate before GNOME, but does NOT distinguish
sensor distortion from physical tip angle/aiming. Need repeated upright bottom
targets before fitting any cross-axis or vertical correction. Do not undo the
bottom-area=0 reachability fix. No code/calibration changes after this capture;
retain r30, precision task remains open.

### Pending repeated bottom-row capture

Prepared `?pen&bottomprecision`:24 upright taps,3 repeats at localX
.50/.85/.97/.99 and Y .97 on each panel. Centre is control for the previous
bottom-right offset; repeats measure consistency before fitting anything.
Small red crosshairs/white background, landscape guard and bottomPrecisionMode
saved in JSON. Mocked JS start verifies24 targets,3 repeats/location, no hinge.
Copied `/var/tmp/pen-bottomprecision-r30-20260919.html`; not opened and no capture
started until user ready. Verified r30 installed, GDM/pen active. No driver or
calibration changes, no build-server use. Ask user to keep device stationary
and pen perpendicular to the screen in both axes; aim at cross rather than
cursor. Physical uprightness remains a user-controlled condition, not inferred
from reported tilt.

### r30 repeated bottom row: bias includes the centre, not only corners

Stopped captures and saved `artifacts/duo2-r30-bottomprecision-{raw,events}-20260919.*`
and browser `artifacts/duo2-pen-edges-2026-09-19T17-29-39.326Z.json`.
24 pointerup targets, same1344x946/DPR2. GDM/pen active.6821 evdev events over
50.43s activity,14 proximity pairs,28 contact pairs, no side-button/eraser events.
User supplied done without subjective feedback. No calibration/driver changes.

Median Y error in CSSpx over3 repeats at localX .50/.85/.97/.99:
left +6.38/+7.38/+8.88/+7.38; right +8.88/+10.38/+10.38/+9.38.
Within-location Y ranges: left6.5/2.5/7.5/2.0; right4.0/1.5/3.0/1.0.
All24 first-down Y errors positive (+2.88..12.88). Horizontal97/99 medians
left+3.16/+3.22, right+2.16/+0.22; no first-down99% right-boundary clipping.

Important revision to previous hypothesis: centre controls now show substantial
downward bias too, unlike single samples in the height sweep (+1.88/+0.38).
Therefore do NOT infer a stable corner-only/cross-axis distortion or fit an
X-dependent Y correction from the previous capture. The bottom-row offset is
repeatable within this run but its magnitude changes between runs, consistent
with unmeasured physical-angle/aiming variation as well as possible edge-model
bias. Tilt remains missing for many right-panel bottom samples; neutral cannot
be used as physical upright ground truth. Keep bottom-area0 reachability fix
and r30. Next investigation should compare raw vertical response across heights
and runs before attempting a bottom-local correction, preserving exact endpoint.

### Vertical model survey and pending height profile

Added read-only `scripts/analyze-d6-vertical-bias.py`: nearest valid Type6 row0,
peak-phase vertical interpolation, existing /29 normalization and known GNOME
top-area correction. Reports per-target fits/receipt lags and per-height error
summaries. Not full filter/event replay. Alternate exponent applies to all
vertical fits for diagnostic purposes only; no live changes.

Height-sweep median signed modeled errors at Y .03/.50/.97: baseline
-0.47/+0.78/+8.69 CSSpx. Exponent-.5 changes bottom only to+8.17; -.9 worsens
it to+9.18. Repeated bottom baseline+9.35, -.5 still+8.88. Thus changing this
exponent cannot explain/correct the observed bias. Alternative (v+.5)/30
normalization gives top+14.46 and bottom-6.32 in height sweep: reject a direct
global cell-centre swap with current calibration. Old r27 neutral-area capture
baseline atY .20/.50/.80: -2.71/+0.67/+2.88. Evidence favours investigating
lower-height-dependent bias, but does not establish physical distortion versus
aiming/tilt; avoid fitting correction based solely on one97% row.

Prepared `?pen&verticalprofile` mode:40 taps,2 repeats at localX .50/.97,
Y .80/.90/.94/.97/.99 on both panels. White background/small red crosshairs,
upright prompts, landscape guard. JS start test verifies40 targets and bounds.
Copied `/var/tmp/pen-verticalprofile-r30-20260919.html`; await ready before
recording/opening. No driver/calibration changes or build-server use.

### Vertical profile recorded; target JSON retrieval interrupted

User ready: started/verified raw+evdev units before opening page. User done:
stopped both units, confirmed GDM/pen active, listed completed browser download
`/home/felix/Downloads/duo2-pen-edges-2026-09-19T19-05-25.996Z.json` (73249bytes).
Copied raw/events successfully to `artifacts/duo2-r30-verticalprofile-{raw,events}-20260919.*`
(47860470/667309bytes).12558 evdev events over74.78s activity,37 proximity pairs,
57 contact pairs, no side-button/eraser events. Contact count alone is not
target count or evidence of false presses.

Phone then became unreachable before target JSON copied: Wi-Fi192.168.1.146
No route to host, USB172.16.42.1 connection timeout. Cause not established.
Target analysis could not run (missing local JSON); do not infer target accuracy
or completion count from evdev alone. Need user wake/reconnect, then copy the
exact browser download above and run vertical-bias analysis. No need to repeat
physical taps if file remains available. Driver/calibration unchanged at r30.

### September20: vertical-profile results recovered

Device returned on Wi-Fi; copied exact saved JSON successfully.40 pointerup
rows,1344x946/DPR2; GDM/pen active and installed r30. Browser median signed Y
errors by height (.80/.90/.94/.97/.99), pooled over8 taps each:
+8.20/+6.35/+8.51/+7.63/+8.96CSSpx. Per-panel/column differences matter:
left centre at80/90% is+1.95/+2.35, right centre+9.70/+7.60; not a single
smooth universal error curve. All eight99%-height first taps land at945.5px,
the bottom browser boundary. No physical retest needed for retrieval.

Extended vertical survey with --type6/7 (default6) to inspect alternate raw
positions without claiming cache replay. At99%, Type6 has truncated rows
first25/middle3 and some unbounded deltas>1 (clamped to1). Two nearer Type6
estimates would fall distinctly above the bottom, unlike browser output.
Nearest Type7 estimates explain a plausible source:7/8 deltas>1, remaining
0.9948, so almost all already saturate at the bottom before cache/smoothing.
Type7 positions are not necessarily the previous-group samples actually used;
nearest reports alone cannot establish exact causal event alignment. Inspect
group-aligned vertical cache selection before changing it or fitting a curve.

This separates likely endpoint saturation from broader variable lower-screen
bias. Do not apply post-clamp offset (would sacrifice endpoint reachability),
global normalization swap (already rejected), or assume cache itself is broken.
No driver/calibration changes. r30 retained; next work can use existing raw
and evdev recordings to compare exact selected primary/alternate estimates.

### Group trace and r31 bottom-extrapolation experiment

Added `scripts/trace-d6-vertical-cache.py`: decoded group/window/age selection
and corner EMA model. Uses Python interpolation and raw receipt time, not the
exact daemon clock/full pipeline. At99% target events the selected Type7 is
from the preceding group, age12.16..12.91ms. Seven selected estimates saturate,
one nearly saturates; modeled corner EMA adds no error at those contacts.
At97%, vertical cache and corner EMA are not active. Of32 model frames within
30ms of99% contacts, primary saturates24, selected29. Cache removes occasional
lower primary excursions, but primary itself is mostly saturated. No evidence
of stale-age/window misuse; do not disable the jitter-reducing cache blindly.

Offline tapered bottom exponent -.9 gives modeled99% median/max absolute error
5.35/6.15 CSSpx versus9.46/9.46 baseline. -.8 gives8.05/8.75.97% modeled errors
unchanged (median8.10, max11.30). These are target-nearest model outputs, not
physical accuracy proof, and not a fix for the broader lower-screen bias.

Prepared package r31 patch0025: bottom-truncated coordinate-only fit with
configured exponent-0.2 (default-.9), smoothstep transition over original
delta.5..1. Both Type6 post-tilt coordinates and Type7 vertical cache use it;
tilt transmitters, horizontal correction, cache rules and corner filter unchanged.
Existing /29 normalization and endpoint clamp retained, no post-clamp inset.
Exact extracted C++ interpolation tests under UBSan pass monotonic bottom
window transition, unchanged top/interior/horizontal cases, NaN handling and
synthetic reachability of endpoint29. Physical last-row reach still needs user
validation. Exact tilt-block test passes. Server idle and remote recipe matched
r30 hash before updating only APKBUILD/new patch; `duo2-iptsd-r31-build` started.

r31 build completed successfully. APK SHA256
`cce82ee606385cc910975509a58932aab2aa4c4b8c5897e69f898dcc91f530f8`.
Offline simulation showed only IPTSD upgrade. Installed with pen stop/EXIT
restart wrapper `artifacts/phase30-iptsd-r31-install.sh`. Install unit inactive,
Result success; r31 installed, GDM and all three input workers active. GNOME
area remains [0,0,-0.0063425004482269287,0]. r30 rollback retained/verified.
Await user ready for repeat40-target vertical profile, then check physical
bottom-edge reachability. Use existing page `/var/tmp/pen-verticalprofile-r30-20260919.html?pen&verticalprofile`
(filename predates driver update). No capture/page opened before readiness.

### r31 vertical-profile validation: clipping reduced, bias remains

Stopped recordings and collected `artifacts/duo2-r31-verticalprofile-{raw,events}-20260920.*`
and browser `artifacts/duo2-pen-edges-2026-09-20T09-00-24.833Z.json`.
All40 targets pointerup; unchanged1344x946/DPR2. GDM/pen worker active.
14341 evdev events over88.34s activity,41 proximity pairs,52 contacts; no
side-button/eraser events. Contact totals are not target counts/false-click proof.

At99% height, clipped first-downs8/8 on r30 ->0/8 on r31. Median absolute
Y error8.96->6.21CSSpx; r31 eight errors+2.96..+6.96. Improvement on both
panels, with residual downward bias. Median signed errors by other heights
.80/.90/.94/.97: r30+8.20/+6.35/+8.51/+7.63 versus
r31+7.20/+8.85/+9.01/+8.63. These fits are normally outside the modified
bottom-truncated branch; varying physical angle/aim remains a confounder.
Do not claim global accuracy improvement or solved lower-screen bias.

Keep r31 provisionally. Need explicit physical bottom-endpoint reachability
check (99% targets are not the actual endpoint), including both panels, before
declaring this correction validated. No additional package/calibration changes.
User supplied done without subjective feedback. No new capture started yet.

### September20: precision accepted for now; panel handoff is blocking

User completed bottom-endpoint check: lower edge reachable, but jumpy. User
accepts current precision and explicitly requests fixing panel switching next,
then returning to touch precision. Defer pen edge/tilt refinement; retain r31.
Saved `artifacts/duo2-r31-bottomreach-{raw,events}-20260920.*`. Capture units
had expired/been collected by retrieval (stop reported not loaded); files copied,
GDM/pen active.9483 events over68.07s,136 proximity pairs,56 contact pairs.
ABS_Y reached7200 on each panel, corroborating endpoint reachability.

New report: rapid right-to-left pen transfer yields dots/delayed tracking for
seconds. Hand on right while drawing on left causes left/right oscillation and
long connecting lines. Existing endpoint evdev capture contains62 changes of
panel half between adjacent in-proximity SYN frames;34 also keep BTN_TOUCH
asserted on both frames. These are event transitions, not34 independent user
actions, and X-half classification is not raw source identity.

Code inspection: pen worker accepts all six DFT report families, feeding one
Parser (shared DFT metadata) and one DftStylus (shared pressure/contact, group,
tilt and coordinate-filter state) in generic Application. Raw source panel is
not propagated to process_dft. Thus independent panel streams can overwrite
each other's state; no explicit handoff ownership or inter-panel stroke lift.
Cross-worker palm lock only suppresses touchscreen output, not competing DFT
pen reports. Shared state is a concrete design risk, but palm-induced raw
signal selection still needs controlled reproduction before tuning arbitration.

Next user interaction: short intentional right->left drawing transfer without
palm, then left-panel drawing with right-palm contact, raw+evdev capture. Prompt
and wait for ready before recording. Implement per-panel parsing/decoding and
explicit handoff/release policy based on source evidence, with regressions for
inactive-panel lifts, stale pressure/contact and oscillation. Do not change
precision coefficients or start touch tuning until handoff validated.

### Controlled handoff capture and r32 candidate

Saved `artifacts/duo2-r31-panelhandoff-{raw,events}-20260920.*` after stopping
captures. User completed prompted hands-off transfers then left drawing with
hand on right; supplied done without phase-specific symptom notes. Evdev has40
adjacent in-proximity panel-half crossings,28 maintaining contact on both sides.
Raw Type6 survey finds strong primary estimates around90k..160k minimum-axis
magnitude and intermittent opposite receiver estimates around2.5k..12k while
left reports remain strong. Source identification uses HID report family, not
coordinate-half guesses. Some intervals have strong right-side reports too;
do not label every right report a palm ghost without physical phase timestamps.

r32 patch0026 separates Parser metadata and DftStylus instances by physical
receiver in the D6 pen worker only (left3d/3f/4c, right0b/0d/1a). Pressure,
contact, tilt, group counters and coordinate caches no longer cross receivers.
Primary gap>50ms resets that receiver's decoder to prevent stale contact reuse.
Nonprimary updates remain local; only primary reports publish output.

`d6-pen-owner.hpp` chooses one receiver: inactive lifts ignored; current receiver
continues until explicit lift or absence>50ms. A competing receiver can take
over after two primary reports within30ms exceeding4x owner's most recent
strength. Every ownership change emits a separate empty/lift sample before
new-panel coordinates. Thresholds are conservative experimental arbitration,
not protocol guarantees. No coordinate coefficients, touch workers, virtual
device identity or kernel changes. Cross-worker palm rejection remains enabled.

UBSan helper tests pass inactive-lift isolation, weak-peer rejection, prompt
post-lift acquisition, timeout, two-frame strong takeover/stale challenge, and
10000 synthetic transitions with invariant: no emitted cross-panel contact
without intervening release. Not full hardware replay. Idle server verified,
remote recipe matched r31; started `duo2-iptsd-r32-build` after updating only
IPTSD recipe/new patch/new helper. r31 rollback verified on phone. Build and
live regression still pending; don't mark handoff fixed until user tests.

r32 build passed. APK SHA256
`800409d0632c41d95d22930152b6e9270e5e833ec73e036180abc5020f00514e`.
Simulation showed only IPTSD update; installed via pen-stop/EXIT-restart wrapper
`artifacts/phase30-iptsd-r32-install.sh`. Unit inactive/Result success; r32
installed, all3 input workers and GDM active, pen reconnected without startup
errors in inspected log tail. No reboot/precision calibration changes. r31
rollback available. Await ready for same hands-off transfer then opposite-palm
drawing capture; validate delay/dots and connecting strokes before touch work.

### r32 handoff validation; r33 light writing smoothing

Saved `artifacts/duo2-r32-panelhandoff-{raw,events}-20260920.*` after stopping
captures. User reports handoff issue seems fixed, requests light smoothing
for residual writing jitter. Adjacent in-proximity panel-half transitions0,
contact-preserving transitions0 (r31 controlled capture40/28). GDM/pen active.
Together with user report, sufficient to close focused handoff bug provisionally;
not exhaustive multi-pen/suspend/long-term validation. Touch precision follows
the requested small writing-smoothing change, not further pen calibration.

r33 patch0027 adds `D6WritingFilter` after panel arbitration, to selected D6 pen
coordinates only. Contact-only EMA alpha=dt/(dt+8ms); first contact passes
unchanged, hover resets/passes unchanged. Reset on release/handoff, panel/tool
change, nonpositive time, gap>40ms or invalid coordinates. Pressure, buttons,
tilt and event cadence unchanged. At constant cadence adds about8ms steady-ramp
lag, in addition to existing edge/corner filtering; user needs to assess feel.
No deadband, calibration offset, sample buffering or touchscreen changes.

Exact helper UBSan tests pass response, hover/first-contact invariance,
panel/tool/gap/time/lift resets, invalid input and convergence to endpoint.
Owner tests still pass. Idle server verified, recipe matched r32; started
`duo2-iptsd-r33-build` after updating only recipe/new patch/helper. Deployment
and subjective writing/lag regression pending.

r33 build and installation passed. APK SHA256
`122dd6fb5a21af87422c1965942a11174bcd9e27d85e7164f65e3533ba801cff`.
Offline simulation changed only IPTSD; installed using
`artifacts/phase30-iptsd-r33-install.sh` (pen stop / EXIT restart).
Install unit inactive/Result success, r33 installed; pen, both touch workers
and GDM active. No reboot. Verified r32 rollback APK on phone. Await user ready
for short handwriting/circles on both panels and quick handoff/opposite-palm
regression; subjective jitter/lag is not yet validated. Then touch precision.

September 20 user follow-up: writing is "much better"; user explicitly accepts
the smoothing and asks to check it off for now. r33 is the accepted live pen
baseline. No additional controlled capture was performed for this feedback;
do not claim exhaustive latency or handoff regression coverage. Handoff and
writing smoothing are checked off; further nonlinear pen edge refinement stays
deferred. Next work is the still-open touchscreen edge/small-target precision.

### September 20: resume touch; unchanged r33 baseline

Phone confirms r33 and all three input workers active. Live touch settings still
use boundary centroids, activation16/deactivation12, and existing calibration.
No touch or pen configuration changes made. New diagnostic
`scripts/analyze-d6-touch-boundary-thresholds.py` compares whole-frame centroid
medians at thresholds0/3/6/12 using the September11 inset capture; this is NOT
full IPTSD cluster/tracker replay and does not establish a safe replacement.
At left-panel right-edge targets95/97/99%, threshold12 gives19.5 throughout;
threshold0 yields approximately19.415–19.452 with overlapping95/97% repeats.
Weak signal retains some information, but removing the threshold alone does
not demonstrate sufficient precision. Do not blindly fit another edge curve.

Prepared `touch-edge-capture.html?touchupper`:36 contacts, both panels, local
X=.50/.92/.97 and Y=.04/.10/.20, two repeats. Center-column controls distinguish
top-edge from right-edge error; physical landscape/TILE required. Staged as
`/var/tmp/touch-upper-r33-20260920.html` with event lifetime recorder. Await
user ready before starting concurrent raw/evdev recording and opening browser.
After candidate fixes, still require real GNOME Quick Settings and maximize/
close tests because this page disables native gesture handling.

### r33 touch-upper test interrupted by GPU hang

September20 18:37:42 device time: user reports apparent crash. SSH remained
available, uptime7h53m; GDM and all input workers still active. Kernel logs show
GMU GPU_SET OOB timeout, Adreno660 GPU fault and hangcheck recovery, naming
Firefox's Renderer for the touch-upper page as the offending task. Translation
fault reads IOVA0. GNOME Shell PID924 is in D state waiting in
`dma_fence_default_wait`. This identifies a GPU/compositor stall, not a whole
device reboot; the underlying cause is not yet established. Available memory
~4.6GiB, swap unused. No touch driver changes were deployed for this test.

Stopped both capture units and saved raw capture
`artifacts/duo2-r33-touchupper-raw-20260920.bin` and journal (including touch
lifetime records) `artifacts/duo2-r33-touchupper-incident-20260920.log`.
Do not treat this interrupted run as a completed precision test. Recover the
desktop before retrying; consider a separate software-rendered browser test
profile to avoid this rendering path without changing the user's main profile.

September21: phone reachable over USB172.16.42.1 after reboot, r33 installed,
GDM and all three input workers active. USB's saved host key was stale; current
ED25519 fingerprint matches trusted192.168.1.146, so connect with
`-o HostKeyAlias=192.168.1.146` without disabling host verification.
Prepared isolated Firefox profile
`/var/tmp/duo2-touch-software-20260921.DFnPEl` with
`artifacts/touch-test-firefox-user.js`: software WebRender requested, hardware
layers acceleration and WebGL disabled. Not yet launched or renderer-verified;
GNOME still uses GPU, so this is not a guarantee against another GPU hang.
Await ready before starting fresh captures and launching with `--no-remote
--profile` pointed at this profile. Normal Firefox profile unchanged.

### September21 software-browser touch-upper baseline completed

Stopped capture units before copying. Saved
`artifacts/duo2-r33-touchupper-sw-raw-20260921.bin` (1438 heatmaps),
`artifacts/duo2-r33-touchupper-sw-events-20260921.log`, and browser result
`artifacts/duo2-touch-edges-2026-09-21T11-31-25.564Z.json`.
Viewport1344x946 DPR2. All36 browser contacts ended pointerup, none multitouch
or pointercancel. Maximum within-contact displacement13.51 logical pixels.
No kernel error entries during the run; GDM and touch workers remained active.
Software rendering was requested, not independently verified via about:support.

Every rightmost target (localX=.97;12 contacts) initially landed9.66 logical
pixels too far right, across both panels and all three heights. Top-row
Y residual median-14.34px, range-14.34..-3.84px. All contacts have nearby raw
frames. Repeated borders remain: left1438/right1403/top1216/bottom1438 frames.
Existing exploratory analysis confirms thresholded boundary centroids near
19.5(horizontal) and0.5(vertical); current curve maps these to the observed
plateaus. Free Gaussian fits still produce unstable edge extrapolations.
This supports reconstruction/calibration error, not a demonstrated lost-tap
failure in this controlled page. Native application gesture rejection remains
untested. Do not apply a constant9.66/-14.34 correction fitted to one inset.

Next: replay the actual detector with cluster-local weak-signal retention,
checking all saved inset distances and both panels before deploying a candidate.
The old temporary r33 source directory disappeared; source archive remains in
`out/iptsd-touch/iptsd-3.1.0.tar.gz`, but its adjacent extracted tree is older
and must not be mistaken for the patched live source. No driver change made.

### September21 actual detector replay: weak-signal-only change rejected

Added `scripts/replay-d6-touch-detector.cpp` and
`scripts/summarize-d6-touch-replay.py`. Extracted original3.1.0 archive into
`out/iptsd-touch-replay`, applied patch0007 (the only detector modification),
compiled locally using Eigen3.4.1, fmt headers and GSL4.2.0 verified against
the source wrap SHA256. Independent detector per panel, normalized heatmaps,
activation16/deactivation12 and neutral mode backoff16. Replay intentionally
excludes tracking, stabilization, validity and uinput/compositor stages.
Summarizer applies existing touch coordinate curves, excludes multiple-contact
frames rather than selecting a contact by proximity to the known target.

Offline-only compile-time experiment `D6_REPLAY_CENTROID_THRESHOLD=0` retains
weak signal within the detected cluster for centroid weights without altering
cluster thresholds. Contact counts remain unchanged. Upper-grid median absolute
XY errors baseline7.12/3.96px versus candidate6.90/3.46px; individual97%-X taps
move roughly15px too far inward, so aggregate improvement is insufficient.
Old inset comparison13.44/11.87px versus12.17/11.87px; last three contacts have
no matched single-contact replay frames and are excluded. These are detector
median residuals, NOT actual first-tap errors or complete live pipeline replay.
Saved detailed results in `artifacts/touch-replay-comparison-20260921.txt` and
`artifacts/touch-insets-replay-comparison-20260921.txt` with frame outputs beside
them. No package or phone settings changed; r33 remains accepted pen baseline.

Next investigation: align first-contact evolution with tracking/stabilization
and emitted coordinates. Some baseline detector medians recover inward while
browser initial taps remain at the boundary plateau; distinguish early weak
finger signal from retained initial positions before changing centroid curves.
Do not claim that tracking is already proven responsible or that precision is
fixed. No new physical capture needed yet.

### September21 positional-stabilization sensitivity replay

Extended the detector harness with optional normalized positional deadband,
using actual IPTSD Tracker and Stabilizer, independent per panel. This is a
sensitivity experiment only: size/orientation stabilization, validity, uinput,
and compositor are still excluded; live metadata-derived physical diagonal
has not been established. Do not call it a full live configuration replay.
Tested deadbands0/.002/.004 with maximum movement threshold2 (effectively
disabled for normalized positions). Upper-grid median absolute XY errors:
7.12/3.96,6.86/3.89,7.61/4.17px. Stronger deadband freezes some contacts at
their initial plateau, but removing it leaves the main edge bias present.
Therefore reducing stabilization alone is not a demonstrated precision fix.
Frame outputs and comparison saved as `artifacts/touch-replay-position-*`.
Live configuration read-only check confirms16/12 detection thresholds and
size0.3–2.1cm/aspect1–1.8 overrides. No phone settings or packages changed.
Remaining task is boundary reconstruction and early-contact geometry, with
full event-path validation required before choosing a deployable candidate.

### September21 constrained edge-fit sensitivity; hold test prepared

Added `scripts/analyze-d6-constrained-edge-fit.py`: fits marginal center and
amplitude with fixed sigma0.6/0.8/1.0, omitting duplicated outermost samples.
Targets are scoring-only, not fit inputs; no live calibration applied. This
is a shape-sensitivity diagnostic, not detector replay. Saved upper/inset
results as `artifacts/touch-constrained-{upper,insets}-20260921.txt`.
Several edge estimates vary20–40px across these widths, and some reach search
bounds. No evidence that a single fixed finger width is safe. Candidate not
deployed; underlying sensor geometry and usable edge information remain open.

Prepared `?touchhold` mode:16 one-second stationary fingertip holds across
both panels, localX=.50/.92/.95/.98 at Y=.04/.15. It records all contacts
(including short/cancelled holds) without enforcing a duration, so analysis
must check duration and reject unsuitable rows explicitly. Goal is early vs
settled heatmap evolution, not another target-fitted calibration curve.
Staged `/var/tmp/touch-hold-r33-20260921.html`; wait for user ready before
fresh recordings and launch in the existing isolated software-browser profile.

Hold run1 saved: `duo2-r33-touchhold-raw-20260921.bin`, events log, browser
`duo2-touch-edges-2026-09-21T12-32-54.839Z.json` in artifacts. User reported
native long-press context menus and extra dismiss/retry taps.14/16 rows end
pointercancel at~500ms; only2 pointerup. Do not use this run for target scoring
or calibration: target alignment is potentially contaminated. No kernel errors
during test. Both capture services stopped before copying.

Test-page fix only: prevent contextmenu, suppress native touchstart action
during hold measurements (non-passive handler), disable text selection, keep
cancelled/multitouch/<650ms holds in separate `rejected` array without advancing
the cross. Syntax checked; browser behavior awaits repeat. Staged
`/var/tmp/touch-hold-v2-r33-20260921.html`. No driver or calibration change.

### September21 corrected hold test completed

Saved `artifacts/duo2-r33-touchhold-v2-raw-20260921.bin`, corresponding events
log, and `duo2-touch-edges-2026-09-21T12-46-02.914Z.json`. All16 accepted holds
end pointerup, rejected0, durations1112–3067ms. No kernel error entries during
test. Stopped captures before copying. Context-menu fix worked in this run.

Added `scripts/analyze-d6-touch-holds.py`, comparing first browser position,
last known position at500ms (events are sparse, so don't average event counts),
and detector-only median/spread300–900ms after contact. Saved frame replay and
`artifacts/touch-hold-v2-comparison-20260921.txt`. At98%-X all four holds have
exactly zero settled detector X spread and normalizedX=.985 (3.36px target
residual before compositor rounding). Right-panel95%-X/top hold also stays at
the same .985 plateau, producing23.52px residual. A first-contact delay cannot
recover this collapsed information. Some other contacts settle significantly,
and some browser positions remain held while detector coordinates move; full
size/orientation stability and emitted-event path still need examination.

Center controls show20–30px rightward residual in this run, unlike the earlier
short-tap grid. This may involve finger placement/contact geometry and must
not be silently absorbed into a universal correction. No driver/calibration
changes made. Next: distinguish downstream held-coordinate behavior from
detector plateau, including size/orientation stability gates; retain these
clean raw holds for reconstruction experiments, no immediate repeat required.

### September21 stability gates and raw evdev recorder

Read-only HID descriptor identifies metadata feature06 length120. GET returns
physical dimensions8521/12020 in0.01mm (8.521/12.020cm). Extended replay with
live-default size thresholds.1/.5cm, position.04/2cm and orientation1/15degrees
using that diagonal. Across hold capture2708 contact samples, full stability
gates reject14; removing orientation rejects0; removing size rejects52 (size
stabilization also affects orientation aspect logic). Settled windows pass
59–60/60 samples for all holds. These gates do not explain persistent freezing.
Saved `touch-hold-gated-{full,noorientation,nosize}-20260921.{txt,stats}`.
Still not complete validity/uinput replay; phone unchanged.

Old capture-touch-events.py resets coordinates on each tracking ID and waits
for new position events. Linux may omit unchanged coordinates across contacts;
its printed(0,0) rows are therefore unreliable, not evidence of real zero
positions. Added `scripts/capture-d6-touch-evdev.py`: raw dual-device events,
initial ABS slot and EVIOCGMTSLOTS snapshots, exclusive output, bounded runtime,
graceful stop, no grabs/writes. One-second phone smoke test passed both devices
(17 slots). Future analysis must handle SYN_DROPPED and maintain slot state.

Prepared four-hold `?touchtrace` page: localX=.5/.95,Y=.15 on both panels,
same fixed long-press handling. Staged `/var/tmp/touch-trace-r33-20260921.html`.
Await ready for synchronized raw heatmap + full evdev + browser comparison;
this is needed to locate detector-to-browser discrepancies without relying on
the old lifetime summaries. No driver or calibration changes.

### September21 four-hold full-evdev comparison: edge bias precedes GNOME

Stopped capture units and saved `duo2-r33-touchtrace-{raw,evdev}-20260921.*`
and browser `duo2-touch-edges-2026-09-21T14-12-49.462Z.json` in artifacts.
Four accepted pointerup holds, durations2024–3195ms; one rejected contact
retained separately by page. No kernel errors during run. Raw event capture
has no SYN_DROPPED. New `scripts/compare-d6-touch-pipeline.py` restores initial
slot state, updates it at SYN_REPORT and compares last-known browser/evdev
positions at100/500/900ms. Uses receipt-time alignment, not latency metrology.
Saved pipeline/replay comparisons under `artifacts/touchtrace-*-comparison-20260921.txt`.

Decisive hold4: physical target localX=.95 on right panel; evdev reports
normalizedX=.985 throughout, +23.52 logical pixels. Browser residual+23.10,
within0.42px of evdev. Actual detector plus stability-gate replay matches
+23.52 and zero settled X spread. Thus this plateau originates before GNOME,
not a display/TILE mapping error or browser hold-test artefact.
Hold2(left edge) settles inward: at500ms browser+8.10 versus evdev+8.54px;
at900ms+1.10 versus+1.47. Hold1(center) browser retains ~6px of displacement
relative to moving evdev coordinates; downstream filtering exists but does not
explain the major edge bias. Do not attribute a specific library/filter without
further evidence. Center targeting residuals remain variable across tests.

No phone package/settings changes. Next reconstruction work can focus on the
D6 centroid/saturated edge signal, retaining current pen and display mappings.
No need to repeat these holds merely to investigate Mutter. Any future edge
correction must cover multiple inset distances, preserve reachability, and
not trade95%-target improvement for worse99%-target behavior unnoticed.

### September21 disjoint calibration validation; stock geometry lead

Added `scripts/test-d6-touch-edge-generalization.py`. Trains separate monotone
weak-centroid X curves per panel using September11 inset medians only; interior
knots retained. Evaluates newer upper-grid and hold captures without fitting
to them. Upper-grid median/max absolute X residual12.30/22.94px, median/max
within-contact p90-p10 spread2.77/16.65px. Hold residual7.23/21.32px and
spread3.29/21.46px. Saved `touch-edge-generalization-{upper,holds}-20260921.txt`.
This simple panel-specific calibration does not generalize sufficiently; no
candidate deployed. Right-panel old training lacks matched outermost contacts,
so do not interpret this as proof that every calibrated estimator must fail.

Reviewed existing Phase10 results: direct firmware reports40/42 have not been
observed in normal heatmap mode, and stock Android itself uses raw heatmaps
plus middleware. No controller mode changes or Android restore attempted.
Read-only symbol/disassembly inspection of locally extracted stock
`libsurfacetouch_c1.so`: `DetectedArray::ConvertPositionFromAntennaToMmAndFlip`
at0x5ba000 includes a configuration-conditional +0.5 coordinate adjustment and
piecewise conversion with separately loaded interior/edge scale factors. A
uniform branch also exists. `ReportInformation::StretchToBorder` is a further
configurable transformation. These are structural observations, not recovered
Duo2 settings or proof that either branch is enabled on this device. Do not
equate them with known electrode geometry yet. No proprietary code/data copied
to packages. Next useful investigation: identify the actual initialization
parameters/geometry rather than another target-fitted centroid curve. Preserve
r33 and the current input/display mapping until an open implementation passes
the existing disjoint datasets and real-application tests.

### September21 stock project geometry located

Traced `DetectedArray::Init` (0x5b95e4) storing CommonTrackingCfg at object+40,
`ProjectTuningMngr::InitCommonTrackingCfg` (0x5bdc20), and
`SurfaceHeatProcessorLogic::PrepareTouchInputStructure` (0x332e24). The latter
reads the current ConfigurationDataBase record (GOT c2df90 -> d1a200).
The database selects PS_CFG_DATA_* records via AllProjectsInfos; its initializer
reads project ID at record+6. Added read-only ELF inspector
`scripts/inspect-stock-touch-geometry.py`, result
`artifacts/stock-touch-geometry-records-20260921.txt`.

Matching record: PS_CFG_DATA_Zeta at0xc59d94, project ID3101=0x0c1d, sensor
counts21x30. At offsets40/42 edge counts are BOTH ZERO and edge scale64 is0.
Thus the stock stored record does NOT enable the special edge-pitch/+0.5 branch
previously identified. No runtime dump was taken; later overrides are not ruled
out. This is a strong static match by both product ID and grid geometry.
Raw dimension fields54..60 are8115,11767,8518,12020 (converted by the stock
initializer using0.01 to physical units). The last pair closely matches HID
sensor metadata8521/12020; distinct sensor/display extents and offset/cropping
need tracing together. Do not deploy scale-only correction or claim this fixes
the saturation. Existing empirical curve cannot be combined blindly with it.

Tooling incident: GNU objcopy --dump-section unexpectedly rewrote the extracted
analysis ELF, corrupting its Android packed relocation section interpretation.
Restored the exact library from preserved vendor.img using debugfs; restored
file and separate `artifacts/duo2-stock-touch-pristine.so` SHA256 both
`bd74deec006f9e20104585ebf5a44228c924593f38218c3e8718001ef4f3ad17`.
Phone and vendor image unaffected. Use the pristine copy and read-only tools;
never objcopy an input without explicit distinct output. Extracted mini debug
ELF has no symbols. Full valid disassembly saved in artifacts locally only;
no proprietary code or config blobs added to pmaports. No live input changes.

### September21 centered geometry replay: not a fix

Further read-only tracing resolves the offset sign. FixOffsetAndRotation at
0x5d5450 subtracts the configured XY offset. DetectedArray::Init constructs
half of (CommonTrackingCfg+28 minus +18), adding any pre-existing offset.
InitCommonTrackingCfg uses the first dimension pair (8115/11767) for uniform
pitch, whereas the second pair (8518/12020) supplies the crop limits.
Do not label the larger pair an electrode span just because it resembles HID
metadata: the field uses are now established more precisely. Zeta topologies
0 and 1 share these dimensions; topology2 has doubled horizontal counts and
different horizontal spans. The read-only inspector now prints those fields.

ProcessDetectedBlobs calls antenna conversion, aspect-ratio conversion,
offset/rotation, optional stretching, then crop/drop. FixCropDrop clamps XY to
the configured rectangle and can reject out-of-bounds contacts under additional
configuration. Thus geometry alone is NOT a replay of the whole stock pipeline;
runtime selection, aspect-ratio state, stretching and prior offsets remain
unverified.

Added --mapping geometry to summarize-d6-touch-replay.py. This independently
tests centered affine scaling `(p - 0.5) * span_ratio + 0.5`, ratios8115/8518
and11767/12020, REPLACING rather than composing the existing empirical curves.
No target fitting. Detector-only capture results (median absolute XY pixels):

| Capture | Existing threshold centroid + geometry | Weak-signal centroid + geometry |
| --- | --- | --- |
| Sep21 upper grid, 36 taps | 9.16 / 4.68 | 9.67 / 3.27 |
| Sep21 valid holds, 16 holds | 14.74 / 4.81 | 13.80 / 5.62 |
| Sep11 insets, 29 matched contacts | 11.74 / 8.96 | 13.79 / 8.96 |

The upper-grid current-mapping baseline is7.12/3.96px. Geometry-only maps the
existing right-edge centroid plateau to about0.95253: it helps some0.95 targets
but produces -18.46px error at0.98 holds, and still collapses distinct positions.
Reject as a standalone fix; no phone/package/pen changes or new capture needed.

Next bounded lead: TouchDetection::BlobPadding (0x5df788) conditionally calls
RecalculateComWithPadding (0x5e28c0), which expands the blob sampling bounds,
conditionally clips them to the map, and recalculates position. This is an
earlier detector-level operation, distinct from the later coordinate transform.
Its full weighting and enable conditions are NOT yet established; do not infer
that simply duplicating or extrapolating border pixels reproduces stock behavior.

### September22 padding trace and remaining edge information

Read-only disassembly of RecalculateComWithPadding through0x5e2e84 shows a
weighted center over the expanded sampling rectangle, with component-label
checks and temporary0xff markers for qualifying adjacent samples. It subtracts
a lookup-derived baseline from lookup-derived sample values, accumulates mass
and first moments, and divides by total mass. This is not evidence of a model
extrapolating a missing finger lobe outside the sensor. The calling path in
TouchDetectionPostProcess around0x5dae38 conditions execution on track fields:
state at track+f41c in1/2, nonzero flag+f427, history state in{0,2,4}, and
counter+f40e<=29. Names/semantics of these fields and runtime activation remain
unverified; do not turn numeric predicates into guessed finger/palm semantics.

The lookup initializer at0x5d942c..5d950c builds entries0..239 as an affine
function of sample code (1 minus approximately0.6 plus code*0.00222 inside the
subtraction); remaining entries use separately loaded constants. No mysterious
nonlinear edge-coordinate lookup was found in this routine. The current IPTSD
detector already expands cluster bounds by one sample before fitting/centroid
calculation. Thus blindly adding the same halo is not a justified new patch.
Stock component-specific inclusion/threshold handling still differs, so this
does not prove the two detectors equivalent.

Added offline diagnostic scripts/inspect-d6-edge-information.py. It measures
background-subtracted edge strength and inward-row mass ratios on isolated
contacts, without estimating coordinates or fitting targets. Holds use the
settled300..900ms window; taps use the contact duration. Artifacts:
touch-edge-information-{holds,insets}-20260922.txt. This whole-frame diagnostic
is not a multi-contact detector or replay of the firmware neutral algorithm.

All examined hold edge frames have identical outermost/next rows. Weak inward
tails distinguish some otherwise collapsed contacts, but not uniformly:
right panel atY=.15, targetsX=.95/.98 give first inward-tail/edge ratios.278/.267,
with overlapping p10..p90 ranges.2521..2987 and.2264..2936. The second inward
tail differs (.0783 versus0), and peak strength differs (87.5 versus43), so
the FULL raw observations are not identical. AtY=.04 the same target pair has
ratios.1124/.009. Earlier inset contacts also show overlapping ratios for
.95/.97. Do not claim firmware irreversibly lost all position information, or
use absolute amplitude as position without accounting for pressure/contact size.

Next useful offline candidate should use contact shape/orthogonal extent to
constrain the missing edge lobe, explicitly report poorly constrained fits,
and validate on separate captures. Fixed-width extrapolation and a single
centroid remapping were already rejected. No package, device, build-server,
pen configuration, or browser session changed in this investigation.

### September22 shape-constrained extrapolation: rejected for deployment

Added scripts/test-d6-shape-edge-fit.py, an independent offline feasibility
experiment, not a stock-code reproduction or full IPTSD replay. It omits
duplicated border rows/columns when forming both signal marginals, fits the
visible orthogonal Gaussian width, converts by physical electrode pitch, and
uses that width to fit edge center/amplitude. Approximate circular contact is
an assumption, not a measured property. Tests width factors0.75/1/1.25 to
expose this uncertainty; it abstains at corners where neither axis supplies a
clearly interior peak. Targets are only used AFTER fitting for error scoring.
No target fitting, calibration training, empirical mapping or stock centered
geometry transform is applied. Coordinates are normalized by grid-size minus1.

Predefined confidence checks: successful orthogonal fit with relative residual
<.15 and width away from bounds; all three edge fits have residual<.15, center
away from bounds, and width-sensitivity span<.25 electrode. This threshold is
a diagnostic criterion, not a tuned or validated production confidence model.
Synthetic tests pass for known Gaussian center, corner abstention, and
amplitude-scale invariance. These do not establish real-contact accuracy.

Unchanged algorithm evaluated against three captures, saved in
artifacts/touch-shape-fit-{upper,insets,holds}-20260922.txt:

| Capture | Fitted axis-frames / confidence-passing | Corner abstentions | Median/max absolute residual px | Median/max within-contact p90-p10 spread px |
| --- | --- | --- | --- | --- |
| Upper grid | 143 / 17 | 322 | 2.69 / 22.35 | 3.13 / 18.10 |
| Earlier insets | 233 / 29 | 0 | 8.95 / 25.58 | 6.00 / 19.23 |
| Settled holds | 480 / 0 | 720 | 12.54 / 24.70 | 5.34 / 10.58 |

Residual/spread summaries include ALL fitted contact-axis groups, not just
confidence-passing frames. The selected subset differs from earlier full-grid
metrics: the apparently better upper-grid median is NOT evidence of an overall
improvement. Holds use300..900ms; short taps use their complete contact window.
At several hold edges the +/-25% width assumption shifts fitted center by more
than one electrode (~33.6px horizontally). Thus visible orthogonal width does
not sufficiently constrain the missing lobe under this model. Reject standalone
deployment; do not silently fall back to arbitrary width at corners or discard
uncertain frames as a supposed improvement in tap acceptance.

No phone/package/pen changes. Remaining possibilities include a better
measurement model or additional controller information; this test does not
prove the raw data fundamentally cannot support better edge localization.

### September22 continue-until-solution: pressure ambiguity needs controlled data

Added test-d6-edge-feature-calibration.py: contact-balanced regularized linear
models trained only on28 matched Sep11 inset contacts, independently evaluated
on Sep21 upper/hold/trace contacts. Predict distance from measured edge, with
small predefined feature sets (weak centroid, peak strength, orthogonal width,
two inward-tail ratios). No target input at prediction time. Results saved in
touch-edge-feature-calibration-20260922.txt. Strength reduces training residual
but produces median within-tap spreads around16..19px in training and10..11px
on newer upper taps. Adding shape improves training error to~3.8px but worsens
held-out error. Reject: amplitude/shape learned this way confounds pressure
with position and does not generalize. No fitted coefficients deployed.

Read-only report audit: declared heatmap bounds are full-grid0..20/0..29,
not an ignored inner validity rectangle. Auxiliary metadata has not yielded
an additional coordinate channel. Existing Phase10 direct-pointer reports40/42
remain unobserved in heatmap mode. No speculative feature writes or report-mode
changes performed.

USB phone reachable with r33 touch services active. Prepared (NOT STARTED)
new `?touchpressure` capture mode in touch-edge-capture.html, staged at
/var/tmp/touch-pressure-r33-20260922.html. Eight guided contacts, localX
.50/.90/.96/.99 atY=.4 on each panel. Same fingertip and fixed physical spot;
light2s, gently firmer3s, light2s, then lift. Phase timestamps recorded in
contact.guidance; these are requested actions, NOT measured physical pressure.
Premature release/cancel/multitouch rejects and repeats the target. Native
context menus suppressed as in validated hold mode. Purpose: separate
within-position pressure variation from between-position variation before
attempting further inference. Existing captures cannot supply that control.
JS syntax and Python compile checks passed. Await explicit ready before starting
raw+evdev recorders and opening the test; no interaction requested mid-run.

### September22 guided pressure capture and native-report test prepared

Completed eight accepted pressure holds, one rejected. Files:
duo2-r33-touchpressure-{raw,evdev}-20260922.bin/.jsonl and
duo2-touch-edges-2026-09-22T06-12-03.318Z.json. Full evdev parser found no
SYN_DROPPED. Phone briefly stopped responding during transfer, then returned;
transfer completed. Raw SHA2569ea6cb7a417f2c8ad168bae8338053d307b3fbbc424eb0a062c9ffe3cee142f1;
evdev SHA256bc71dea206fdd0747fd2fcdf1c4f97bc9caa1db8c41e3918c1cb0e23a1f1087a.

analyze-d6-pressure-capture.py summarizes middle portions of requested pressure
phases, artifact touch-pressure-analysis-20260922.txt. For right-panel targets
.96/.99, threshold12 centroid repeatedly equals.975; evdev/browser positions
are correspondingly identical. Far-right peak strength ranges62..81 over the
requested phases while weak centroid changes only~.11px; left far-right peak
39..55 with weak-centroid range~.23px. This is evidence AGAINST amplitude-only
position correction, not proof of perfectly stationary physical finger position
or a force measurement. Weak tails retain some discrimination.

Tested a pooled monotone mapping and slope-limited mappings on actual weak
IPTSD replay. Training old insets+Sep21 holds; pressure and upper-grid sessions
held out. Bounded curve gain2: pressure median/max absoluteX9.09/17.91px,
upper10.88/22.68px. Gain3: pressure5.69/15.10px, upper11.10/25.01px; jitter
up to9.71px in holds. Not a consistent improvement over the deployed mapping;
not deployed. Scripts test-d6-bounded-edge-curve.py and updated
test-d6-edge-feature-calibration.py; artifacts touch-bounded-edge-curves-20260922.txt
and touch-edge-feature-pressure-validation-20260922.txt.

New static lead: the ACTUAL patched Project Mu SurfaceTouchHidDxeV2 binary
(QcomPkg/PatchedBinaries, selected by QcomPkg.dsc.inc line68) differs from the
stock ship-disabled Zeta binary. Its callback0x1aa8 reads6bytes, requires
transport input type1 and reportID0x40 (0x1ae0..1af4), then forwards5 payload
bytes with coordinate bit shifts. This establishes a processed simple-pointer
path in that driver, not proof of precision or multitouch support. Reset/flush
path located, no vendor feature-mode enable command identified yet. Local
disassemblies duo2-mu-touch-hid{,-patched}-disassembly.txt and
duo2-mu-touch-init-disassembly.txt are research artifacts only.

Live Linux binding confirmed hid-multitouch. That driver sets InputMode during
probe; hid-generic avoids that specific initialization. Prepared bounded test
scripts/probe-d6-native-reports.py, staged /var/tmp on phone. Preflight ONLY
passed: spi0.0 uses spi_hid, D6 is045e:0c1d, HID policy0, all three IPTSD workers
enabled+active. No controller reset or binding change executed yet.

On explicit ready: run helper with --run under a sleep inhibitor and a transient
systemd unit, RuntimeMaxSec140, TimeoutStopSec90, ExecStopPost invoking --recover
with the same output path /var/tmp/duo2-native-reports-20260922.bin. Helper masks
the three workers at runtime, stops them, selects generic HID only during D6
SPI re-enumeration, restores global HID policy immediately, grabs D6 native
evdev nodes to avoid clicking desktop, captures all raw reports for90seconds,
then restores hid-multitouch and workers. Recovery state is separate JSON with
an idempotent restored flag. No vendor feature writes or firmware changes.
Verify CAPTURING log before prompting user to tap/slide on both panels. Touch
and pen intentionally unavailable for the bounded probe. A failure to restore
must be reported and repaired before any further testing. Native0x40/42 are
only a possible alternative/reference; do not claim this is a solution yet.

### September22 native-report experiment: no coordinate reports

The first 90-second window elapsed before the interaction prompt. Do not treat
that window as a physical touch test. Repeated with the user ready, verified
CAPTURING before prompting, and received the user's done confirmation.
The second transient unit was `duo2-native-report-probe-20260922b`;
capture ran 08:58:47–09:00:17 in the phone journal. Local artifact:
`artifacts/duo2-native-reports-20260922b.bin`.

Both windows produced exactly the same report counts:

| Report ID | Length | Count |
| --- | ---: | ---: |
| 0x31 | 255 | 2 |
| 0xfe | 3 | 90 |
| 0x2e | 16 | 18 |

No 0x40/0x42 coordinates or raw heatmaps appeared. This rules out simply
resetting into hid-generic as a sufficient way to obtain native coordinates
on the current device. It does not prove that the firmware lacks a native
path, or establish which additional initialization Project Mu might require.
Do not repeat this identical test or treat it as a precision measurement.

Recovery completed at 09:00:20: hid-multitouch restored, all three IPTSD
workers active, and ExecStopPost confirmed the already-restored state.
The accepted r33 pen code and touch configuration were not changed.

Further read-only Mu tracing: TouchControllerInitDxe entry path calls 0x1b28,
which configures GPIO8/reset and GPIO84/IRQ through TLMM and registers an
event. Patched SurfaceTouchHidDxeV2 callback registration at 0x16f8 calls
reset at 0x2fe0 before starting polling. No concrete feature-mode enable
sequence has been established from these paths. Native-pointer investigation
needs that missing evidence; speculative vendor commands are not justified.
Touch edge precision remains OPEN.

### September22 Android border processing and isolated binary replay

User requested further investigation of the Android touch driver. Stock IDC
only selects internal touchscreen behavior; coordinate reconstruction lives in
libsurfacetouch_c1.so, not the SPI transport. Further static tracing:

- SurfaceHeatProcessorLogic::Init 0x330f68..0x3310ac obtains the selected
  project record and passes record+0x870 as TouchPostProcessingCfg.
- DetectedArray constructor 0x5ba100 selects cfg+0x22c as StretchingConfig;
  PerformStretchingForAllBlobs checks that structure's byte+0x4c.
  The stored Zeta value is **1**. Runtime overrides remain possible.
- RunStretching 0x5d5578 uses ReportInformation+0x10, populated from the track
  radius (CopyBlobToFingerInput 0x5e0400..0x5e0408), for border compensation.
  For distance d from an edge, threshold T=radius+edge_parameter and shift
  S=0.4247*radius-0.0316+edge_offset, its active branch computes
  T*(d-S)/(T-S). This is contact-size-dependent, not a fixed XY curve.
- Zeta stored edge pairs are (-.11,.60) for native axis0 and (.11,.98) for
  native axis1, identical for both regions. Native axis0 is the LONG axis:
  PrepareTouchInputStructure swaps dimensions/counts. Physical horizontal
  replay must use native axis1 parameters, not axis0.
- SetBlobOnBorderFlags 0x5dbb4c distinguishes individual edges and corners.
  SetBlobRadius 0x5dbca4 uses line sum/peak equivalent width and pitch, with
  stored gain .85; corners can use 4.5mm. SetTrackRadius 0x5e7cf8 contains
  history/edge-transition logic and radius smoothing (stored coefficient .1).
  This history is NOT reproduced by the current offline experiments.
- AspectRatio::Init clears its active-adjustment mask; later SMC updates may
  enable it. Its runtime state is unknown. Stored prior offset XY is zero.

Extended inspect-stock-touch-geometry.py to expose these fields. Added
test-d6-radius-stretch.py, a diagnostic with no target fitting, using isolated
raw centroids plus stored geometry and size-dependent stretching. Approximate
profile radius and fixed4.5mm do not consistently improve held-out captures.
Discarding duplicated border samples worsens reach substantially; rejected.

Added d6-stock-radius-oracle.py. It loads ONLY the hash-verified local stock
library into Unicorn's ARM64 emulator; no ELF constructors, Android services,
device access, or firmware writes. It runs actual stock CCL, blob merge,
border classification, radius, and optional RecalculateComWithPadding code.
Only audited internal PLT calls and memset are resolved. Synthetic tests pass
for rectangle symmetry, three amplitudes, optional padding, corner radius,
and an empty frame. Unresolved calls/errors or execution limits abort.
Library bytes are not copied into source or pmaports packages.

IMPORTANT LIMITS: this is NOT the full Android pipeline. No track history,
classifier, palm rejection, temporal radius smoothing, or runtime topology /
aspect-ratio state is reconstructed. Padding is exercised unconditionally as
a diagnostic in the non-virtual-touchpad case, rather than claiming to
reproduce its actual track-state gate. Only single-blob frames are scored;
some contacts are absent, so summary populations differ from the baseline.

With stock CCL + radius + padding + geometry/stretching, isolated replay gives:

| Dataset | Matched contacts | Median absolute X/Y error, CSS px | Maximum X/Y error |
| --- | ---: | --- | --- |
| Sep21 upper grid | 35/36 | 8.42 / 4.10 | 21.39 / 12.95 |
| Sep21 holds | 15/16 | 12.30 / 6.25 | 19.85 / 10.23 |
| Sep22 pressure | 7/8 | 11.63 / 5.94 | 26.53 / 12.25 |

These results do NOT validate a replacement. No deployment, kernel change,
pen change, or pmaports change was made. Phone remains on the accepted r33.

Reproduce the isolated checks:

```sh
uv run --with unicorn --with numpy python scripts/d6-stock-radius-oracle.py artifacts/duo2-stock-touch-pristine.so
uv run --with unicorn --with numpy --with scipy python scripts/test-d6-radius-stretch.py --stock-radius artifacts/duo2-stock-touch-pristine.so artifacts/duo2-r33-touchupper-sw-raw-20260921.bin artifacts/duo2-touch-edges-2026-09-21T11-31-25.564Z.json
```

Recommended reference experiment: capture raw reports and processed touch
coordinates together under working stock Android, plus runtime configuration
where accessible. This would test the reconstructed stages against a real
reference. A temporary Android restore is a separate, potentially destructive
workflow and requires explicit approval and verified pmOS backups; it has NOT
been attempted. Further offline reconstruction remains possible, but the
partial replay must not be presented as Android-equivalent or a touch fix.
