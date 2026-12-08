# Open pen/touch library replacement

Current direction (2026-11-09): Linux needs to be flashed again. Finish pen work
using existing recordings before restoring Linux; no fresh physical test is
currently requested. See [pen interpolation reconstruction](pen-interpolation-flow.md)
for the new full interpolation flow, combined-stage validation and retained
negative evidence. Earlier readiness prompts below are historical.

User objective, 2026-10-23: reverse-engineer the Android middleware sufficiently
to build an independently implemented, open-source drop-in replacement.
**Pen first; touch afterward.** Neither is complete. The vendor currently puts
both in `libsurfacetouch_c1.so`; this sequence names functional workstreams,
not two already identified independent vendor libraries.

2026-11-03 priority update: user requests touch reverse-engineering on stock
Android before returning to Linux. Pen work is checkpointed, not declared
complete. Retain Android and avoid live library replacement while establishing
the touch oracle. Sequence:

1. Paired Android HID/evdev ingestion and stock touch replay, including auxiliary
   reports; preserve explicit unsupported-path failures.
2. Read-only live alignment/topology/configuration and host output/state mapping.
3. Paired single-finger baseline, then edges/corners, taps/drags, close multitouch,
   palm/grip and combined pen/touch tests, each with explicit user readiness.
4. Reconstruct and oracle-test preprocessing, blob separation/classification,
   radius/border compensation, tracking/filtering and rejection state machines.
5. Validate independent substitutions across the corpus before Linux integration;
   keep learned parameter provenance and ABI/lifecycle limitations explicit.

2026-11-08 touch checkpoint: all 244 tests pass. The complete standalone
packet-to-host pipeline matches all 19 saved touch recordings: 178,432 complete
frames and 270,499 contact records. Its own tracker generates all 16 detector
handoffs. The reproducible archive passes isolated Python replay without loading
a vendor library, emulator or handoff sidecar; source hashes remain unchanged.

This is exact native-replay output agreement for the explicit paired, flat,
inactive-pen context and private external profiles. It is not complete Android
live-stack equivalence or a deployed Linux precision fix. The older substitution
harness still uses native orchestration; the new frontend bypasses it.

Next is saved-data replay and runtime validation on the Duo under Linux, without
changing input services. The device currently runs Android 12 without Python
available through its ADB shell, so Linux readiness requires user input. No new
touch capture is needed. Linux input integration, posture changes and live
precision remain open. See [touch-independent-core.md](touch-independent-core.md)
and [the standalone replay guide](touch-standalone-input.md).

## Compatibility target

First target is this Duo 2, stock 2023.501.541, AArch64 ABI and observed pens.
Do not promise compatibility with unobserved devices, pens or library versions.
Keep two layers distinct:

- Portable algorithm/state core, usable by Linux without Android dependencies.
- Android ABI adapter: factory, object/vtable contracts, callbacks, configuration
  and lifecycle expected by the existing vendor host.

A pen-only core is not yet a complete drop-in for the combined vendor library.
Do not replace the live library until required host interfaces and the impact
on touch are covered. An eventual complete library must preserve both paths.

## Pen milestones

Latest offline checkpoint (2026-11-03): retained interpolation correction now
has an independent scalar core and standalone replay substitution. 6,000
synthetic oracle cases pass; two complete replays preserve 30,294 frames across
14,790 calls. Both numeric triangle-correction overloads also match 12,000
synthetic oracle calls, but their surrounding selector/history/statistics remain
stock-dependent. The older intermittent Android/replay mismatch remains open.
See `input-android-roundtrip.md` for artifacts and coverage limits. None of this
replaces the live Android library or resolves model-weight provenance.

1. **Loss-accounted reference inputs:** preserve descriptor-defined reports
   inside hidraw bundles, initial evdev state, monotonic timestamps, physical
   panel labels, posture, firmware/pen identities and configuration. Distinguish
   missing transitions from already active slot state. No password recordings.
2. **ABI and lifecycle specification:** inventory every host-called method and
   callback, argument layout, ownership, units, errors and state transitions.
   Include attach/reset/detach, display/rotation/hinge/handedness and suspend.
   Mark each claim observed, inferred or unresolved, with evidence locations.
3. **Stock pen oracle:** extend isolated replay beyond the existing touch-only
   harness. Correctly initialize pen state, feed all relevant reports and
   configuration changes, collect pen callbacks and compare against Android.
   Fail on unsupported layouts/imports instead of guessing.
4. **Independent pen implementation:** decode framing/DFT, pen identification,
   position and edge compensation, tilt, pressure, hover/contact, buttons and
   eraser, temporal filters, panel transitions and pen-driven palm state.
   Implement incrementally with oracle comparisons and explicit tolerances.
5. **Validation:** separate held-out captures for center/edges/corners, tilt,
   light pressure, hover false presses, fast panel crossings, eraser, posture
   changes and cold/resume lifecycle. Evaluate error, jitter, latency and false
   events separately. Freehand smoke captures cannot measure target accuracy.
6. **Adapter/integration:** test ABI adapter in isolation, then a reversible
   device deployment with known-good input recovery. No Android runtime or
   proprietary library dependency in the portable Linux core.

## Touch workstream (active since 2026-11-03)

2026-11-05: the flat-open stock touch oracle matches defined complete-contact
projections on edge, two-finger and three-finger/palm-guided recordings.
Independent coordinate conversion, active blob-radius estimation and
radius-dependent stretching now preserve 18,586 complete replay frame objects
across those recordings (29,849 independent blob-radius calls). A separately
implemented radius-history leaf passes synthetic tests but is not reached in
those replays. See [touch-independent-core.md](touch-independent-core.md) for
counts, boundaries, artifacts and reproduction. This is not yet an independent
detector/tracker, Linux deployment or Android drop-in.

2026-11-06 held-out finger rolling adds 5,605 exactly preserved replay frames,
bringing active-stage coverage to 24,191 frames and 35,344 blob-radius calls.
Native replay also matches Android's 5,323 full-geometry state changes in this
capture. User reports normal behavior and no accidental contacts noticed.
This strengthens the numerical-stage evidence, not classification completeness.

Further 2026-11-06 work substitutes border flags and quadratic scoring across
the same 24,191 frames, and a thumb score override across the 11,126 palm/rolling
frames, all exactly preserved. Forty focused tests pass. Feature extraction,
full tree orchestration and tracking remain native; caller-supplied model
parameters are still needed. See the independent-core checkpoint for details.

Classifier feature assembly and tree ordering are now independently substituted
as well: 33,168 full replay frames preserved across five recordings, 44 focused
tests passing. Tree includes independent thumb math. Native blob detection,
feature extraction, the outer classification loop and tracking remain; this
does not yet constitute an Android drop-in or standalone Linux touch pipeline.

Blob creation/addition/merged moments, label equivalence resolution and
short-saddle peak suppression are now substituted as well, preserving 19,016
frames across close-finger, palm and edge recordings. 51 focused tests pass.
This smaller corpus is the coverage for the newly added components; do not
conflate it with broader earlier classifier-only coverage.

2026-11-07: long-saddle suppression is also independently substituted, preserving
33,970 full frame objects across close-finger, vertical-finger, palm and edge
recordings. Its suppression branch clears 339 flags in palm-three; no flags
are cleared by this stage in the other three recordings. Per-cell peak selection
and its four-neighbor/plateau rules are independently implemented too, with
6,000 randomized oracle cases. Combined replay preserves all 33,970 frames
across 452,030 peak-selection calls. All 57 focused tests pass. CCL adjacency,
topography orchestration, remaining features and tracking still execute stock
code; no complete independent detector or Android ABI replacement is claimed.

Prospective diagonal/rotation validation adds 17,081 exact full frames and
272,807 independent peak-selection calls. Latest combined coverage is now
51,051 frames across five recordings. Native replay matches the new Android
capture's 16,731 geometry-state changes; user reports normal behavior and no
known accidental touches. Next offline target: CCL junction/adjacency decisions.

Subsequent 2026-11-07 work reconstructs CCL junction decisions, inclusive raster
scan and three-level topography orchestration. Independent blob arithmetic and
label merging are used internally, not native callbacks. 6,000 grouping,
2,000 scan and 1,200 full-object topography oracle cases pass; 64 focused tests
pass overall. Grouping-only and scan-only replays each preserve 26,502 frames
across edge, palm and diagonal recordings. Full combined scan/topography replay
preserves **51,051 frames across five recordings**, exercising 51,035 main scans
and 264,732 internal topography scans with no scan/merge errors. All jobs finished;
see `touch-independent-core.md` for precise scope and nested-hook counts.
No live touch library replacement or Linux deployment has been performed.
Prospective three-finger approach/separation and individual-lift validation is
now complete:16,725 additional full frames match exactly, extending latest-stage
coverage to **67,776 frames across six recordings**. Android's16,185 geometry
state changes also match the native replay. User reports normal behavior, no
palm contact and one canvas-repositioning finger interaction, retained in the
test. Long-saddle suppression clears10 flags in this capture; no physical-cause
attribution is made. All jobs finished. Next offline work: halo/shape features
and tracker/report state machines. No live implementation was changed.

Recover configuration and processing of heatmaps, baseline/noise handling,
blob detection/splitting, boundary compensation, contact classification,
tracking, taps/drags, close multitouch, stitching, grip/palm rejection and
reporting. Reuse the existing partial touch oracle, but replace its neutral
alignment and zero-pen assumptions with verified state. Validate independently
and in combination with the pen. Do not mark touch finished from pen success.

## Evidence and publication boundaries

See `input-android-roundtrip.md` for live capture hashes and stock/restoration
provenance, and `android-touchscreen-stack.md` for reconstructed interfaces.
Private artifacts, decompiler exports, firmware, factory calibration, pen IDs
and vendor binaries stay outside public source releases. Publish original
implementation/specifications and synthetic tests only after provenance review;
do not copy decompiler output or assume firmware/model blobs are redistributable.
This is behavioral reconstruction, not a claim to recover original source.

## Current pen checkpoint

2026-11-03 update: two prospective geometry captures match Android on all13,024
and8,333 fixed projected XY/pressure/tool changes, respectively. Their live-mode
audits match6,207 and4,546 transitions. The first also validates14,536 independent
predictor calls preserving18,984 frames (two central Keyphus entries exercised).
Earlier slow/fast and interpolation-pause discrepancies remain unresolved; saved
history, estimator-state and tracking-feedback experiments did not fix them.
Geometry fields historically labelled previous/current are not purely temporal:
the first pair also receives ring-centroid data. No production deployment or
complete drop-in claim. The dated chronological log has capture/test details.

Latest validated milestone (2026-10-30): prospective multi-edge and tilted-tip
captures match Android on all 10,323 and 4,705 fixed projected XY/pressure/tool
changes respectively. Tilted replay required admitting three recorded 0x39
control reports previously skipped, not changing coordinate algorithms. The
nine-stage independent signal/edge pipeline preserves 59,627 frames across
multi-edge and older perimeter recordings; the tilted central-stroke test
separately validates 21,818 independent power-window calls. The larger independent
tip/ring power assembly now also passes, and its combined signal/edge pipeline
preserves 87,069 frames across multi-edge, perimeter and mixed tip/eraser runs.
Independent execution of the24 vendor-derived predictor programs now also passes
isolated tests; saved-capture substitutions preserve80,728 frames over67,727
actual calls. A fresh slow/fast recording adds17,776 identical substitution
frames /4,442 calls, still with no delta-model execution. Its stock replay has
a separate short Android mismatch:37 of5,201 projected coordinate changes,
localized to correction generation between interpolation and smoothing entry.
This remains unresolved; do not claim complete Android parity for this capture.
Only the exercised Keyphus paths have live-recording coverage.
This is bounded reconstruction, not a standalone library: raw parsing, remaining
preprocessing and parts of lifecycle/ABI still use stock code, and model data
remains vendor-derived rather than independently trained. App-obscured bottom
edges and the incomplete left top-edge run are not
validated. No phone replacement has been deployed. The chronological notes below
include superseded early checkpoints; see the dated tail for current work.

- Linux backup was restored, fully readback-verified and booted before Android.
- Stock Android boot and unrooted paired touch/pen smoke captures exist.
- Temporary Magisk boot gives root while preserving the stock kernel/boot_a.
- Controlled left/right pen captures both use the 0x0b/0x0d/0x1a family;
  Android correctly maps each to its respective half.
- HID reads can bundle reports: the extra 17 bytes on some pen reads form a
  separate descriptor-defined report 0x22. Treating the whole read as one DFT
  report hid those reports in the initial summaries.
- `tools/touch-re/hid_bundles.py` strictly splits descriptor-defined reports;
  synthetic tests cover boundaries, malformed input, global push/pop and
  distinct collections sharing a usage. All four completed reference captures
  split without framing errors. This does not prove no raw HID queue overruns.
- Next: identify report0x22 handling, reconstruct pen callback ABI, then connect
  normalized pen inputs to the stock pen replay. No replacement algorithm or
  live library substitution is claimed yet.

Progress: report0x22 host identification handling and pen callback ABI are now
documented. A stock-executed synthetic adaptor probe passes 0/1/2/9-report
batches and validates field copies. The next boundary is the upstream reporter
and region/state selection, followed by correct manager initialization and
actual pen reconstruction. This is still a partial oracle, not complete replay.

Region checkpoint (2026-10-23): `probe-pen-region.py` executes the stock region
routine and its real getters against 720 synthetic cases. It verifies threshold
equality, odd/even gaps, stitched/unstitched state, coordinate-localization
enablement, swapped region identities, and all bytes of the report and bounded
manager buffer. All pass with no imported calls. This is controlled field-level
state, not a claim to reproduce Android initialization or live configuration.

Manager initialization is now statically mapped: timer/storage ownership and
alignment precede common pen utilities, postprocessing, signal processing and
history initialization. Next is reconstructing these dependencies and feeding
normalized real reports into a correctly initialized pen oracle. The existing
output and region probes do not yet validate DFT reconstruction, edge correction,
pressure, filtering or lifecycle equivalence. Touch remains queued after pen.

Initialization checkpoint (2026-10-23): `probe-pen-init.py` now executes the
complete stock manager Init entry point successfully with declared synthetic
dependencies. It verifies storage-request order, configuration pointer wiring,
the absent pressure-curve pointer and topology selection. Two fresh runs produce
identical manager buffers. This is not Android-equivalent state: stored Zeta
configuration, neutral alignment, a synthetic existing fast-host ID, missing
optional persistent settings and non-owning reference fixtures are used. Bounded
host math hooks unblock numerical initialization but are not a bit-exact Bionic
math validation. Next: connect parser pen-process structures to processing flow,
then replay the normalized captures with verified runtime configuration.

Raw replay checkpoint (2026-10-23): `probe-pen-replay.py` now connects captured
auxiliary sections to the stock parser and optionally the stock processing flow.
The complete controlled left capture parses 5,705 selected pen reports into
7,987 ready windows; right parses 10,890 into 15,246, with no parser errors.
Other report families are explicitly skipped, including pen-identification
0x22, so this is not complete host-dispatch replay. The first 20 left reports
also execute 28 processing windows successfully, retaining intermediate records
privately. These records have not been validated against Android output events.

Longer processing remains blocked in the harness: the left run stops on
acosf(1.0000001192092896) in phase-difference calculation after 48 completed
windows; the right run reaches its execution bound after 29. Do not clamp the
acos input, bypass processing or count parser success as algorithm parity.
Next: resolve C/Bionic math-domain behavior and trace the right-side bounded
execution failure, then validate configuration, timestamps, feedback and output
alignment against paired events. A successful bounded prefix is not a complete
pen oracle. No production algorithm or phone configuration changed.

Replay-harness correction (2026-10-23): both blockers above are now understood.
The manager must be obtained through its stock singleton construction path
(0x2f6c14), not merely zero-allocated before Init. The missing embedded list
sentinels caused traversal to loop in speed-history feature extraction. Earlier
successful Init/pointer checks did not establish valid C++ container state.
`probe-pen-init.py` now executes that construction path.

The acosf exception was Python behavior, not Android behavior. A read-only copy
of the phone's libm is hash-pinned by `stock_acosf.py`; an isolated emulator runs
the original leaf routine, preserving FPCR/FPSR. The out-of-domain input returns
NaN and raises the FP invalid flag, without clamping. Four optional private-binary
regression tests pass. Other host math hooks still lack bit-exact validation.

With those corrections, processing reaches 3,357 completed windows on the left
and 1,397 on the right. Recorded clocks and in-emulator-only recent-pen storage
are modeled explicitly. Both now stop on an uninitialized telemetry counter
backend in PenStudyStats/StatsBase, not the earlier failures. Next: reconstruct
that dependency without bypassing processing, finish full replay, then compare
output to Android. No replacement pen algorithm or complete parity is claimed.

Complete selected-report replay checkpoint (2026-10-23): both captures now reach
end_of_capture with every selected window processed: left 5,705 reports / 7,987
windows; right 10,890 reports / 15,246 windows. Private results are
`pen-left-stats-ordered-20261023.json` and
`pen-right-stats-ordered-20261023-v2.json` under artifacts/touch-re-work.

The counter dependency was an ordering problem as well as missing allocation:
the pen manager caches PenStudyStats during Init, so counters must exist first.
`stock_stats_fixture.py` uses stock construction, group-metadata setup and
counter-allocation prefixes, then original derived initializers. It explicitly
omits C++ version-string formatting, telemetry sinks and manager scheduling;
CPU clock samples are zero. This is a partial counter fixture, NOT complete
StatsManager initialization. Counter updates and pen processing remain original
code. The fixture verifies all 24 groups' vector dimensions, and tests exercise
the original counter update and cached pointer. Host powf support was also needed
later in the right capture; it remains non-bit-exact host math.

Sanity only: intermediate outputs total 3,992 left / 7,890 right. Left X spans
1147..7850, Y 2765..11495, pressure 0..54479; right X 8910..17455, Y 631..11751,
pressure 0..65151. Pressure maxima match the Android captures, while coordinates
are close but not identical. This does not establish accuracy or per-event parity.
Next is timestamp-aligned comparison to Android pen-slot events, then replacing
synthetic alignment/persistence and isolating algorithm stages for independent
implementation. Touch remains queued after the pen milestone.

Independent-stage checkpoint (2026-10-23): `pen_output.py` now implements the
recovered intermediate-to-callback field conversion without loading vendor code.
Optional differential tests check every uint16 pressure input (65,536 cases)
against PreparePenReport and all 256 flag values through the original reporter
and adaptor. The two unknown callback prefix bytes must be supplied explicitly;
their meaning is not invented. `pen_pressure.py` implements the bounded pressure
IIR/hold stage independently, including binary32 rounding and state-1 reset.
9,150 synthetic sequence steps across six alpha values and five thresholds match
the stock routine. The suite currently has 27 passing tests with private oracles.
These are reference components, NOT a complete library or Android replacement.

`compare-pen-replay.py` reconstructs initial evdev slot state and selects mutually
unique nonzero pressure/tool matches within 50 ms. It rejects SYN_DROPPED and
does not spatially fit the results. Left has 696 anchors, right 3,707. Median
coordinate deltas are small (-8/+1 and -6/+1 raw units), but right Y differences
reach 944 units during motion. Equal pressure/time is not proof of sample identity;
hover and ambiguous matches are excluded. Five synthetic comparator tests cover
initial state, lift, missing events, hover and matching ambiguity.

The saved 24-byte factory record must not be treated as six offsets. The stock
full-UEFI reader requests persistence key 3, reads its final two float32 fields,
scales them by 0.001, and assigns them according to the initial region. Three
isolated stock-reader tests verify scaling/order, missing storage and range
rejection. The direct offset-pointer getter exposes two floats. A sensitivity
replay using 0.1268 for both offsets shifts Y about -13 units but does not remove
the dynamic discrepancy; this is NOT a validated live-calibration correction.

Next: compare running configuration to stored Zeta defaults, inspect position
smoothing and timing around the right-side discrepancy, and continue independent
stage implementations. Do not tune a spatial fit to conceal lifecycle/config
differences. `snapshot-pen-config.py` is a narrow, read-only rooted-service probe;
its output is private and is neither an atomic snapshot nor capture-time state.

Live check completed: Zeta's full 41,088 bytes match stored defaults exactly;
active alignment is two zeros. Do not replace those zeros with the factory
file's nonzero offsets just because that file exists. Remaining dynamic output
differences need motion-labelled captures and deeper stage tracing, not an
assumed configuration correction.

The new centre-panel slow/fast capture completes 15,022 processing windows.
Its 3,108 pressure/time anchors have maximum absolute dx28/dy47, versus dy944
in the earlier right capture. The user performed the stationary hold at the end.
In the earlier capture, 56 anchors with abs(dy)>100 lie at X8730..9999 (inner
edge), 64 at X16000..17455 (outer edge), and only one elsewhere. This localizes
the next investigation to edge-dependent behavior; it does not yet prove which
stage causes the difference. Next request a controlled inner-edge stroke capture,
keeping pen tilt steady, before changing filter or calibration parameters.

Model-initialization correction (2026-10-23): the inner-edge capture exposed a
missing prerequisite in the oracle. A raw Zeta config pointer does not initialize
ConfigurationDataBase's separate model registry. The harness now runs original
project-metadata initialization, database construction and project3101 selection.
Five predictor categories (24 function pointers) are populated and regression
tested. This substantially reduces edge residuals: new inner-edge max abs(dx/dy)
162/244 becomes 51/21; old right max abs(dy)944 becomes137. Centre-motion matched
samples are now 3,021/3,108 exactly equal in X/Y. None of this establishes full
event/lifecycle parity; unmatched samples, remaining edge residuals, host math,
feedback, persisted pen history and startup state remain unresolved.

The predictor registry points to compiled learned models inside the vendor ELF.
Those models remain private oracle code. Do not copy their decompilation or
assume their constants are redistributable. An open replacement needs independently
implemented signal processing and an appropriate plan for edge-model training/data
or otherwise authorized model distribution. The independent pressure/output
reference stages do not yet replace those models.

Side-button coverage (2026-10-23): a completed120-second controlled hover capture
contains five sustained press/release cycles with no chatter or delivered pen
pressure. Full replay completes16,555 windows and reproduces all10 BTN_STYLUS
edges in order, within0.314 ms of event timestamps. Two earlier attempts are
retained with their limitations (accidental pen contacts reported; truncated
sequence). This closes the deliberate sustained-button capture gap, not general
false-click/tilt/contact reliability. Continue offline pen-stage reconstruction
and residual comparison; touch remains next after the pen milestone.

Adaptive-weight reference (2026-10-23): `pen_position_alpha.py` independently
implements the bounded adaptive position-IIR weight calculation. This is NOT
the complete position filter. Its observed guard requires displacement above
the threshold on BOTH axes for five eligible samples, then retains a limited
weight with a countdown. Special input flags override the weight and clear the
bias; numeric state/flag names remain provisional. Arithmetic explicitly rounds
each operation to binary32. Differential tests cover6,000 sequence steps and
compare output bits, mutable bias, guard state and stored XY deltas against the
original ARM64 leaf at0x64b02c. Synthetic tests cover threshold/expiry and override
priority. The reference rejects unsupported inputs rather than silently guessing
overflow, exceptional floating-point or arbitrary corrupted-state semantics.

Another scoped startup correction runs ELF initializer0x6621c8 for speed-history
weights, count and inverse scale. Live read-only checks confirm count3 and inverse
scale bits0x3d088889. The corrected original-right replay is byte-identical in all
recorded frames to its preceding model-enabled baseline: this startup omission
does NOT explain the residual coordinate differences in that capture. The new
initializer is default; `--legacy-no-speed-history` preserves the older fixture.

`--reference-position-alpha` is an explicit offline experiment replacing just
that stock stage with the independent reference. Results identify the substitution
and count calls. Never describe substituted runs as untouched stock execution or
as proof the whole middleware has been independently implemented.

Substitution validation (2026-10-23): the original-right recording finishes with
4,995 independent alpha calls. All 10,890 recorded frame entries exactly match
the stock-stage baseline with the same speed-history initialization. Both runs
complete 15,246 processing windows. `tools/touch-re/verify_alpha_replay.py`
checks matching capture/library/descriptor/math/configuration metadata, successful
end-of-capture processing, nonzero substitution calls, counters and exact frame
equality. It rejects incomplete runs and does not equate a matching subset with
whole-library parity. Private pair:
`pen-original-right-{speed-history,reference-alpha}-replay-20261023.json`.

The controlled inner-edge recording also passes the same matched comparison:
13,066 independent alpha calls, 16,772 identical recorded frame entries and
23,480 completed processing windows. Private pair:
`pen-inner-edge-right-{speed-history,reference-alpha}-replay-20261023.json`.
The full test suite passes 37 tests with the private stock library/libm supplied.
Together these two recordings exercise 18,061 substituted calls with no observed
frame difference; this claim applies only to those captures and that single stage.

Next position work: reconstruct and independently test the surrounding PositionIIR
state transitions, then the IIR/Kalman selection and transition blending. These
remain stock execution in this experiment. Do not deploy the bounded alpha
reference as though it were a complete pen processor. Existing captured input
is sufficient for this next offline stage; no button-capture repeat is required.

### Independent position filtering (2026-10-23 continuation)

Implemented bounded references for PositionIIR (`pen_position_iir.py`), filter
selection/blending (`pen_filter_selector.py`), adaptive Kalman noise
(`pen_kalman_noise.py`) and four-state position Kalman filtering
(`pen_position_kalman.py`). State/category identifiers and the measurement scalar
retain neutral names; their physical semantics are not assumed.

- PositionIIR: 6,000 sequential differential checks compare output bytes and
  mutable state, including normalized state5/state2, region transition countdown,
  edge gating, overrides and binary32 arithmetic.
- Selector: 6,000 differential checks compare selection, reset/delegate call
  order, countdown and binary64 blended outputs. Child filter results are stubbed
  for this test, explicitly isolating the selector from the Kalman implementation.
- Noise controls: 6,000 measurement and process updates compare exact state and
  coefficient bits. Assembly confirms a lower clamp of0.5 before measurement-noise
  response calculation; decompiled C omitted that FMAX, so do not rely on it alone.
- Complete position Kalman: 1,500 updates compare coordinates within1e-8 and
  covariance entries within1e-12; noise states agree exactly. This uses independent
  ordinary binary64 matrices, not bit-identical Eigen arithmetic. Zero counter
  delta and nonfinite inputs are rejected rather than given guessed semantics.

Explicit `--reference-position-iir` replay replaces IIR alone. Original-right
and controlled-inner-edge results match all recorded frame entries, with5,081
and13,085 calls respectively. `--reference-position-filter` replaces
RunPositionFilter (selector, IIR/alpha, Kalman and blending). Both recordings
again match all recorded frame entries, with7,833 and13,413 calls respectively.
Original-right exercises3,280 Kalman calls and31 resets. These experiments do
not replace raw signal interpretation, vendor edge models, final correction,
jitter handling, tilt/azimuth, contact classification or the full library ABI.

The combined hook owns private Python Kalman state; native matrix objects are
unused during substitution. Do not mix stock Kalman execution into the same run
or claim native state equivalence. Recorded output comparison is the validation
boundary. `verify_alpha_replay.py --stage position` checks the matched pairs.
Full suite at this checkpoint:48 tests passed with private oracle inputs supplied.

### Offset, jitter and angle stages (same continuation)

Added independently written bounded offset correction, jitter restriction and
tilt/azimuth smoothing references. Offset and jitter each pass6,000 sequential
stock comparisons, checking mutable state as well as output. Jitter tests include
long nearly stationary runs and the counter-limit boundary. Angle smoothing
passes6,000 updates including360-degree wrap, median-history expiry and missing
values:79 valid samples in the median history, up to80 missing samples retaining
the last output, plus the state1 invalid-value reset path. Numeric identifiers
remain provisional; these are observations for this exact library.

`--reference-pen-postprocess` explicitly combines independent position filtering,
offset correction, jitter restriction and angle smoothing. It does NOT replace
the surrounding RunSmoothing loop or its inlined pressure smoother, although a
separate pressure reference exists. It bridges native angle-history storage so
stock lifecycle reset remains visible; Kalman matrix state stays experiment-owned.

Matched baseline/substitution results (all normal completion, all recorded frame
entries identical):

| Capture | Recorded entries | Processing windows | Position calls | Offset / jitter calls each | Angle calls |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original right | 10,890 | 15,246 | 7,833 | 7,833 | 15,666 |
| Controlled inner edge | 16,772 | 23,480 | 13,413 | 13,413 | 26,826 |
| Mixed pen/eraser | 16,937 | 23,711 | 12,485 | 12,485 | 24,970 |
| Original left | 5,705 | 7,987 | 3,981 | 3,981 | 7,962 |

Private artifacts: `pen-{original-right,inner-edge-right,mixed,original-left}-reference-postprocess-replay-20261023.json`;
matched baselines end in `-speed-history-replay-20261023.json`.
Verify using `verify_alpha_replay.py BASELINE CANDIDATE --stage postprocess`.
All54 tests pass with the private oracle inputs; new reference modules also pass
Ruff's F checks. No firmware, device library, kernel or package deployment occurred.

Next validation gap: a deliberately labelled left-to-right/right-to-left handoff
capture. Separate-panel recordings and unlabelled mixed motion do not establish
handoff continuity or distinguish accidental contacts from false events. Prompt
the user before recording; no new capture is running. Keep the pen upright, use
tip only, avoid side button/eraser/palm contact, and alternate short strokes on
each panel with an explicit lift across the hinge. This is lifecycle/continuity
coverage, not a target-accuracy calibration or proof of full library parity.
Allow120 seconds, beginning on the left, then alternating at a comfortable pace;
exact stroke counts are not required. Prepare a blank canvas on each panel or
span one drawing app before asking for readiness. Do not collect password entry.

Handoff validation completed after readiness: the new tip-only held-out capture
passes exact recorded-output comparison with the combined independent stages
(16,232 entries,22,724 windows). Both stock Android and the stock replay produce
ten brief eraser-HOVER samples near the hinge despite confirmed tip-only use.
These already enter smoothing as tool3/contact0/track1; do not attribute them to
the replacement filters or describe them as eraser clicks. Earlier classification,
tracking or interpolation remains to be traced. Details and hash are in the
roundtrip log. No immediate repeat capture needed for this observation.

Added `pen_report_flags.py`, an independent bounded reporting conversion validated
against864 state/pressure combinations. This is not a raw-signal classifier.
It establishes source contact bit1 for pen, bit4 for eraser, eraser marker bit3,
and button-state2 mapping to bit2. Fixed the comparison tool's earlier eraser
contact mistake and regression-tested pen/eraser hover/contact separately. Old
mixed-capture anchor counts excluded eraser contact; corrected counts4,771
anchors/2,183 exact XY supersede4,649/2,061. Exact raw substitution comparisons
were unaffected. Full suite now57 tests passed.

User confirmed the controlled panel handoffs felt fine. Mark this capture's
subjective handoff check complete, without claiming general handoff reliability
or full middleware parity. The brief eraser-hover classification remains an
unresolved stock-path observation; no immediate physical repeat is needed.

### Decoded digital/button stages (2026-10-23)

Additional independent bounded references:

- `pen_button_state.py`: neutral digital-button FSM; all 6,144 combinations
  of state, pending flag, byte counter and input enum match the stock leaf.
- `pen_digital_mapping.py`: decoded flag-to-tool mapping (2,048 cases covering
  every selectable mapping byte and detection states 0/1), plus the button
  message mapping and auxiliary-byte passthrough (1,024 cases).
- `pen_legacy_buttons.py`: signed-16-bit component dot-product decision
  (12,000 cases), port/button combination (576 cases), and decision hysteresis
  (6,000 seeded state cases, including counter overflow).

These are leaf/branch comparisons, not a complete decoder substitution. The
legacy decoder inlines several of these operations: testing the exported leaves
does not by itself prove its entire inlined path is equivalent.

Read-only digital tracing narrows the handoff eraser-hover observation. At
50.955919408 s and 53.208077949 s, `ProcessPenData` writes decoded flag bytes
`[1,0]` at output offsets `0xdc/0xdd`, copying the result of legacy digital
processing (write instruction `0x681644`). With configuration mapping `[8,4]`,
the non-Hasta branch sets cached tool state 3; subsequent no-detection handling
propagates it. This precedes the previously observed eraser-hover reports.
No button-FSM or HandleButtonsMessage calls occur in this four-second window;
do not attribute this observation to the independently implemented FSM.

Both `pen-panel-handoff-digital-trace-replay-20261023.json` and
`pen-panel-handoff-digital-writes-replay-20261023.json` complete normally and
have exactly the same recorded frames as the stock baseline. The latter has
526 observed decoded-flag writes, only two nonzero. Memory watches begin when
the source is first encountered within the requested interval; they are not a
complete lifetime write history. All artifacts remain local/private. Nothing
was deployed to Android or Linux.

Follow-up `pen-panel-handoff-legacy-decode-replay-20261023.json` also matches all
baseline recorded frames exactly. It contains 194 legacy decoder calls and
194 pulse decisions in the same window. Both nonzero flag events use mode 2,
not mode 3, so the three-sample mode-3 hysteresis is bypassed. Their magnitude
vectors are `[42452,4381,2920,6410]` and `[8104,698,2281,4325]`; signed button
components are `[25,43,4,206]` and `[-39,-49,-2,-90]`. Both yield a positive
shifted dot product (24 and 27), pulse 1 and port 1. This explains how the
observed decoder input selects the eraser-mapped flag; it does not establish
why the earlier signal acquisition/classification takes those values.

`pen_legacy_pulse.py` independently models weighted pulse selection, ARM64
saturating uint32 conversion, threshold comparison and byte-state transitions.
It passes 8,000 seeded stock comparisons covering uint32 boundaries and all
bounded initial pulse enums. Together with the button references this is still
partial decoder coverage, not an independently implemented `FindDigital` or
complete raw pen processor. Next physical validation: an explicitly labelled
eraser-only handoff capture to contrast genuine eraser use with the tip-only
transients. Existing mixed capture is useful regression coverage, but its
eraser phases are not explicitly time-labelled. Wait for readiness first.

Eraser-only capture now recorded after readiness (hash and protocol in the
roundtrip log). Combined postprocess substitution passes exact frame equality
for all 19,380 entries / 27,132 windows, with 14,065 position calls. This is a
useful held-out stage regression, but the stock replay itself differs from
Android: 728 unique pressure anchors, zero exact XY, one within one unit, and
14,055 replay samples versus 10,649 Android samples. Thus Android eraser replay
fidelity remains an explicit blocker to claiming full-library equivalence.
Investigate baseline initialization/state/timing/eraser path before fitting any
coordinate correction. User feedback on actual behavior and accidental button
use is pending; no new capture is running.

User subsequently confirms normal eraser behavior and does not recall any
button press. Keep the brief BTN_STYLUS event unclassified rather than assuming
accidental side-button use. It is present in offline digitizer replay as well as
the surface_touchscreen event stream, not solely in a Bluetooth shortcut stream.
The top/eraser button's documented Bluetooth shortcut role does not establish
the cause of this event. No immediate repeat capture is required.

### Recent-pen startup state correction (2026-10-23)

The large eraser coordinate mismatch is mostly an initialization issue in the
offline harness. A fresh synthetic history selects default vendor enum 62;
Android's cached history selects enum 16. Supplying its private 241-byte storage
key 1 through normal stock initialization improves exact pressure anchors from
0/728 to 726/728 without coordinate fitting or algorithm changes. Main Zeta,
alignment and filter controls were unchanged. The complete history is supplied,
so do not attribute the improvement exclusively to its vendor byte without
isolating other fields. This snapshot was taken after capture; a pre-capture
snapshot plus held-out tip/eraser transition test remains necessary.

Combined independent stages still exactly match all 19,380 stock replay entries
with that seed. The comparison tool now additionally reports a conservative
ordered XY/pressure/tool projection: after suppressing consecutive unchanged
replay tuples, both sides have 10,649 entries; 10,573 match in all four fields,
all pressure values match, and one tool value differs. Remaining full-sequence
coordinate extrema are dx[-6,17], dy[-21,8]. This projection is not a complete
evdev model and must not silently replace raw or unique-pressure diagnostics.

New `--recent-pens-snapshot` remains explicit and private, with library/header/
content-hash checks. Defaults preserve earlier results. A separate
`--tracking-feedback` experiment restores a missing Core host-loop update but
does not change this capture's outputs. Neither option deploys anything to the
device. Details, artifact names and caveats are in the roundtrip log.

Prospective validation completed with a fresh history snapshot saved BEFORE a
90-second tip → eraser → tip recording (capture SHA256
`3baba9861467c4afb27c742e77feaaa61019217597ad28434a62798027dfafa7`).
All 27,442 recorded entries match exactly between stock and independent bounded
postprocess stages, with 79,828 replacement calls. No coordinate fitting or
post-capture seed selection was performed. Android comparison has 6,108/6,629
exact pressure anchors, 6,195 within one unit, dx[-32,14], dy[-16,13]. Projected
counts differ by one, so ordered index pairing is rejected. This is successful
held-out stage validation, not complete Android output equivalence. The user
confirmed that switching felt normal.

Added independent counter-based XY/pressure interpolation (`pen_interpolation.py`),
with 6,000 differential cases and 81 passing tests across the complete suite.
The extended combined-stage replay matches all 27,442 prospective capture frames
exactly, now including 10,794 interpolation calls (90,622 combined calls).
This leaf uses wrapping report counters and binary32 arithmetic; its surrounding
history/state machine, triangle logic and scheduling still run stock. Remaining
Android-vs-stock-replay differences are not solved by this additional stage.

The 2026-10-24 no-palm tip/eraser/tip capture independently repeats exact
stock/reference equality for 25,727 frames (73,591 combined-stage calls).
Android comparison retains tip-coordinate residuals, while all 398 unique
eraser anchors agree. A conservative consecutive-equal tuple projection has
the same 15,812 samples as Android and identical ordered pressure/tool values;
15,038 complete XY/pressure/tool tuples agree. This is diagnostic support for
focusing next on tip coordinates/state, not proof of full lifecycle equivalence.
User reported normal behavior and no accidental palm/finger input.

OneNote's approximately 2 cm non-drawing top region limits visible ink and
spatial coverage claims; it does not invalidate raw HID/evdev comparisons.
Current freehand recordings are not target-accuracy measurements. Larger
tip residuals also occur in central regions, so an edge-only diagnosis is not
supported by the latest capture.

Independent interpolation mode transitions now pass 12,000 stock differential
cases and full no-palm replay (8,577 calls; 82,168 combined-stage calls).
Full suite: 83 tests pass. Mode transitions include a strict two-second
monotonic timeout; interpolation math itself uses wrapping report counters.
History list management, triangle logic and other surrounding processing
remain stock. Android scheduling parity remains unproven.

Earlier-estimator progress: an independent five-sample tail centroid passes
6,000 synthetic oracle cases; full suite is now 86 tests. It has not yet been
substituted in capture replay. Read-only FindPosition tracing preserves all
recorded outputs and exposes a separate stateful polynomial tip-offset stage
using displacement/tilt/azimuth history. Reconstruct and audit that stage next;
do not confuse it with the already replaced postprocessing offset corrector or
claim it explains the residuals before validation.

Polynomial tip-offset correction is now independently implemented, including
its two approximate angle helpers. Synthetic checks: 12,000 per helper and
6,000 stateful correction cases. Full held-out no-palm replay passes exact
frame equality with 5,226 tip-offset replacements; suite is now 91 tests.
Coefficients remain caller-provided, not copied into public code or fitted to
captures. Earlier learned position models and full lifecycle/state acquisition
remain unresolved. Current read-only live control/weight checks match replay;
the next labelled tilt capture will save expanded tip history beforehand.

2026-10-25 follow-up: prospective upright/tilted capture saved that partial
history before recording. Independent tip-offset replacement preserves all
14,345 frames with 5,427 calls. Android-vs-stock-replay residuals remain:
125 of 127 nonexact unique-pressure anchors cluster at 55.983..57.402 seconds;
two occur at 28.222 seconds. User reported normal pen behavior and brief finger
contact during the upright phase. No finger events were exposed on the
captured evdev node, which does not rule out upstream suppression.

Tail-centroid now has an explicit replay bridge and verifier support, but the
new capture never executes that leaf. The verifier rejects zero-call evidence;
real-capture coverage is still outstanding. All 92 tests pass, including bridge
checks. Next investigate the active earlier position-estimation path/state;
do not treat freehand residuals as calibration targets. Nothing has been
deployed to the phone and this is still not a complete drop-in replacement.

Active-path follow-up: all 9,934 position calls in the latest capture execute
CalculateCentroids (0x66ccd4); many also execute ring-centroid processing and
RunXgBoostLogic. Read-only instrumentation preserves every recorded frame.
The active centroid routine has inline math not covered by hooking the separate
tail leaf, so that leaf's zero-call result must not be generalized to the
algorithm. Next independently reconstruct the active centroid routine, verify
against stock, then inspect model selection/features/history. The late mismatch
cluster does not exhibit a unique top-level call path. Full suite: 93 tests.

Active centroid reconstruction is now validated. `pen_active_centroid.py`
implements three-sample power-weighted and inline five-sample modes with
explicit caller-supplied coefficients. Assembly verification corrected the
decompiler's addition order. 6,000 synthetic cases pass exact finite-output
comparison (NaN class checked separately), including both source arrays,
branch selection and invalid peak indices. Shared host pow in those tests
isolates stage arithmetic, not Android libm equivalence.

Full upright/tilted replay preserves 14,345 frames with 9,934 three-sample
replacements. Independent mixed tip/eraser replay preserves 25,727 frames with
12,298 replacements: 9,953 three-sample and 2,345 five-sample calls. Thus both
branches now have real-capture coverage. Separate pinned Android pow replay
executes 151,982 calls with zero differences from host pow and identical frames;
this excludes pow as the cause of residuals in that capture, not all math/library
differences universally. Full suite: 96 tests. No device deployment performed.

Controlled 120-second lift/re-entry capture confirms normal behavior by user.
Active-centroid substitution preserves all 23,365 frames with 18,197 calls.
Android comparison: all 639 unique-pressure anchors after re-entry match;
55/447 first-contact anchors differ, only within its first ~0.4 seconds.
Prioritize initial replay state/history audit, without claiming causality or
full sequence parity (projected sample counts differ). No new user capture
needed for that audit.

Partial initialization audit completed: seeding the saved position profile,
counter/history, coordinates and entry state into replay leaves every re-entry
capture frame unchanged. Parameter-only and coordinate-only runs likewise
unchanged. These captured fields therefore do not explain the first-contact
transient. Full suite: 97 tests. Next controlled test proposed is first pen
contact after restarting Android's `vendor.touchpen_hal` through init; user
readiness required because touch/pen will temporarily disconnect. No restart
or other device changes performed yet.

Fresh-service test performed with user readiness: restarted only Android
`vendor.touchpen_hal`, verified new process/input node and saved initial state
before first pen contact. User reports normal drawing and no finger/palm input.
All captured position-state fields match initialized replay; all 1,357 unique
contact-pressure anchors match Android exact XY, including first contact.
This supports uncaptured warm runtime state as a remaining explanation for
earlier residuals, but does not identify the missing state or prove causality.
Projected event counts still differ (8,137 vs 8,247); full stream/lifecycle
equivalence remains open. Broader fresh-service coverage across both panels,
tilt and motion is the next requested physical validation.

Broader fresh-service test completed: user reports normal drawing with one
brief finger contact of unknown timing. After an explicit bounded emulator
heap extension, independent active-centroid replacement preserves all 31,613
frames with 24,662 calls. Android comparison has 12,559/12,654 exact-pressure
XY anchors; the 95 residuals cluster at ~72–74 seconds. Projected counts differ
(24,575 vs 24,589), so this is not full stream parity and the smaller fresh
test's all-exact result does not generalize. Earlier failed 32-MiB replays are
retained and excluded; completed prefixes match the new 64-MiB replay exactly.

Two user-reported spontaneous Android reboots remain unexplained; the second
occurred after capture completion with the pen put down. No active test or
device changes were running then. No retained crash evidence identifies a
cause. Offline allocator limits are unrelated evidence and must not be used
to explain phone reboots. Current unrooted stock boot is left untouched.

Ring-history/recovery is now independently modeled (`pen_ring_history.py`).
12,000 synthetic transitions validate nine methods and their replay bridge.
Broad dual-panel replay preserves every frame with 49,888 substitutions;
reset has zero real-capture calls and remains synthetic coverage only.
Full suite: 102 tests. This does not replace learned models, ring-signal
extraction, full host dispatch, or the Android ABI adapter.

Broad capture residuals begin ~26ms after first right-panel contact following
left-panel drawing. Read-only tracing finds the same model branch around and
during residuals; Android pow also leaves every frame unchanged. Next
discriminating physical test is fresh-service RIGHT-first drawing, followed by
left, to separate panel-specific behavior from handoff-carried state. User
readiness/root-restoration coordination required; no capture started yet.

Independent mixed tip/eraser replay also validates ring-history replacement:
25,727 identical frames, 23,200 calls. Both real-capture checks pass the strict
stage verifier; all artifacts remain private and no phone code was changed.

Right-first control recorded with user-confirmed normal behavior/no accidental
taps. Stock replay completes 27,369 reports/38,317 windows. Comparison:
7,450/7,835 unique-pressure anchors exact,7,772 within one unit. Residuals
cluster at first right contact11.442..13.037s, first left contact44.566..45.529s,
and return-right66.851..67.808s, with smaller later one-unit residuals.
Thus the discrepancy is not exclusive to right-panel input or left-to-right
handoff. Prioritize contact-entry/transition state; this remains a hypothesis,
not proof of a particular missing field or bug. Projected counts20,268 vs20,281
still preclude full ordered equivalence. No repeat physical capture needed yet.

Another later full Android reboot occurred after pen was put down, confirmed
by fresh uptime/root loss. Recorded input was already saved and hash-verified.
Generic reboot reason/no accessible crash evidence; left stock boot untouched.

User confirms pen was away from the phone before that reboot. This excludes
charging attachment/screen contact at that time, not delayed or unrelated
causes. Right-first ring-history substitution also preserves all27,369 frames
with42,786 calls. No further physical test or root restoration has started.

Reboot clarification: user meant shortly after capture-complete notification,
not a causal pen-down event. Recorder/ADB-stream teardown is now an explicit
diagnostic hypothesis. Recorder closes evdev/hidraw on exit despite issuing
no device writes; read-only intent does not exclude driver release bugs.
Separate stop-recording, descriptor close and process/ADB exit in a controlled
test before assigning causality. Full audit/timing caveats are in the roundtrip
log. No such test has been started and no reboot fix is claimed.

Idle staged teardown control subsequently completed:180s both handles open,
evdev close/180s hidraw-only, hidraw close/180s process alive, normal exit.
No reboot for >142s after exit, unchanged boot-started touch-service PID and
root retained. No service restart or drawing requested. This narrows the
reproduction conditions but does NOT clear the original file-writing recorder,
active-pen state, tail cleanup or intermittent driver faults. Detailed private
kernel/system/stage logs and timeline are recorded in the roundtrip document.

Original recorder idle control with OneNote foreground also completed without
reboot:100s recording,269 HID reads,zero evdev events; >262s post-capture and
>120s after separately terminating leftover remote tail. Root and service PID
retained. Active-pen volume/state and prior service-restart effects remain
unisolated. Next proposed control is logged active drawing without restarting
the service; no new drawing test has started.

Active drawing without service restart subsequently completed; user reports
normal behavior. No reboot through >370s after capture end; boot/service PID
unchanged. User requested returning to reversing, so crash investigation is
parked without a causal conclusion. Logs/capture safely retained; no further
device tests running.

New independent position-estimation components:

- `pen_border.py`: antenna-border classification with caller-supplied topology,
  stitched-region lookup, flip/swap, boundary equality and overlap semantics.
  8,000 synthetic differential cases pass. Mixed tip/eraser replay preserves
  all25,727 frames with785 replacements,170 stitched lookups. Broad fresh-dual
  replay executes zero calls, so is explicitly NOT validation evidence.
- `pen_position_combine.py`: coarse/fine arithmetic and candidate-row mutations,
  including asymmetric subtractive-border behavior.8,000 finite synthetic
  cases match stock bit-exact outputs/rows. Model predictions and border
  classification supplied by caller; real-replay bridge remains next work.

No vendor-trained models copied into either implementation. Learned estimator,
feature construction, full host lifecycle/dispatch and ABI adapter remain open.
No changes deployed to Android or Linux.

Checkpoint validation: full107-test suite passes; Ruff F checks pass for the
new/modified Python modules. Next: integrate the coarse/fine component into
bounded replay, composing with the independent border classifier, then validate
on saved captures before investigating remaining learned-model features.

Subsequent offline checkpoint: coarse/fine bridge is now validated on both
mixed tip/eraser (25,727 frames;5,935 calls) and broad dual-panel (31,613 frames;
12,419 calls) captures. All recorded frames unchanged; broad capture only
exercises model0, while mixed capture includes models0/2/3/4 and stitched borders.

Additional independent cores:

- `pen_ring_features.py`: square-root ring amplitudes, axis normalization,
  alternate-source selection and the extra unnormalized trailing write.
  6,000 synthetic cases match whole auxiliary buffers. Mixed replay preserves
  all25,727 frames with5,639 calls, including4 silent axes returning NaNs.
- `pen_model_area.py`: interior/near-edge/edge selector with caller-supplied
  topology;12,000 synthetic cases match stock and private bridge. Real-replay
  checks are still pending at this checkpoint.

Learned predictions remain stock in these replays. No whole-library parity,
Android ABI drop-in, phone deployment or touch replacement is claimed.

Model-area full-replay checks subsequently pass:25,727 mixed frames unchanged
with5,647 calls across all three areas, and31,613 broad dual-panel frames with
12,419 interior calls. Broad ring-normalization replay also preserves31,613
frames,12,419 calls including4 silent axes.

Near-edge model/border selection passes12,000 synthetic cases and the mixed
capture's148 calls (all25,727 frames unchanged). Observed borders0/1/2 only;
border3/defaultborder4 remain synthetic-only coverage. Priority is axis0
current/reference before axis1 current/reference, with flip/swap applied.

Tip-normalizer state/history reconstruction passes8,000 stateful synthetic
cases; full replays pending. It uses caller-provided amplitudes, per-identity
two-value history and explicit phase, including the older-value fallback.
This is not yet an explanation of Android/replay entry-transition residuals.

Final batch checkpoint: tip-normalizer replays preserve all25,727 mixed frames
(5,911 calls) and31,613 broad frames (12,419 calls). Neither capture executes
the older-history fallback. Upright/tilted near-edge replay preserves14,345
frames with183 calls, still only borders0/2. Real border3 coverage remains
missing; synthetic tests alone are not a physical edge-accuracy measurement.
Full117-test suite and Ruff F pass. All replay jobs finished; phone untouched.

Next requested interaction is a tip-only perimeter/corner capture on both
panels, upright then tilted, respecting OneNote's non-drawing toolbar area.
Wait for explicit readiness; no service restart or capture started. This is
additional edge/fallback coverage, not a claim that offline reversing is done.

2026-10-27 perimeter checkpoint: user believes all four left/right prompts
were reversed; physical order remains tentative. Curved fold edge limited
tracing. Capture is hash-verified withzero framing errors/SYN_DROPPED.
Full41,860-report baseline processes58,604 windows. Near-edge substitution
preserves every frame with4,830 calls, including3,459 border3 cases—the missing
real border is now covered. Tip-normalizer substitution also preserves every
frame with30,350 calls, but stillnever uses older-history fallback.

Independent `pen_cross_features.py` computes18 antisymmetric tip/ring features
without learned coefficients.6,000 synthetic cases plus32,120 perimeter calls
match stock buffers/output; all41,860 replay frames unchanged. Whole120-test
suite passes, Ruff F passes. Model predictions and remaining feature/lifecycle
logic are still stock; no live replacement deployed.

Stock replay vs Android remains incomplete:9,521/12,379 pressure/time anchors
matchXY exactly;10,131withinoneunit. Projected counts31,016vs30,890 differ.
The largest discrepancies around40.740s/51.377s are under read-only trace.
These are subset diagnostics, not proof of Android errors or physical accuracy.
Asked user whether drawing visibly behaved normally; no fresh capture started.

User reports stopping near/beyond the active area, with inward movement or
lifting restoring drawing. One residual cluster follows an Android contact
restart; same edge model4/method7/history0 runs before/after. A separate51.377s
outlier lacks an immediate pressure-zero transition and must remain distinct.
Read-only trace leaves all frames unchanged. Legacy partial-state seeding also
leaves all41,860 frames unchanged; no causal explanation established.

Prepared explicit version1 pointer-free estimator snapshot/replay subset for
the next capture (histories, amplitudes, selectors, methods and flags). Old
snapshots fail rather than being silently zero-filled. No new snapshot/capture
started. Next interactive comparison: centre lift/re-contact versus edge
exit/re-entry on one panel, with per-section prompts and expanded initial state.

The single-right-panel centre/edge capture is complete and user-confirmed;
inward re-entry restored drawing. Expanded estimator seeding and host tracking
feedback each leave the7,610-frame replay unchanged. Early centre27/27 anchors
match exactly; edge discrepancies remain. Read-only tracing identifies the
large tangential plateau inside `SmartCropAndDrop`, after smoothing: its segment
intersection can reuse a previous boundary point when the next coordinate lies
outside. This amplifies a small perpendicular mismatch; it does not establish
an Android bug or explain the original mismatch.

Independent `pen_boundary_crop.py` reconstructs that bounded intersection/drop
stage, including signed integer arithmetic and state gates.8,000 synthetic
oracle cases pass; full-capture substitution makes5,140 calls (240 coordinate
changes) with all7,610 frames exactly unchanged. Forward/backward prediction,
full lifecycle and learned-model replacement remain unfinished. Saved config
and scalar controls match initialized replay, so a simple config mismatch was
not found. All changes in this batch are offline tools/docs; no device deploy.

Further localization corrects the coarse-bin inference: first nonexact anchor
is36.590506104s at interior right-panel contact entry (Android13294,4636 versus
replay13282,4625), after the preceding contact ended31.838455104s. Model0/method3,
tip-offset correction and filter-mode transition are active there; boundary
cropping does not alter these points. Thus it amplifies, rather than originates,
the mismatch. Android intermediate processing values remain unavailable.

Independent per-axis model features (`pen_model_features.py`, private bridge
0x672a00) now cover directional moments, ring-gradient energy, periodic inputs
and antenna metadata.6,000 synthetic oracle cases include silent/NaN amplitudes,
both axes, signed selectors, shifts-2..2 and auxiliary-contained destinations.
Full centre-edge replay substitutes4,878 calls (2,439 per axis; shifts0/-1/+1)
while preserving all7,610 frames. Unwritten slots remain intact. Trig uses the
existing replay host convention, not independently verified Android libm parity.
Learned predictions, coarse tilt-feature construction and full host lifecycle
are still not replaced. No new capture or device mutation was performed.

Subsequent Android-libm audit substitutes 39,994 double-trig calls: 1,392 differ
from host math but no frame changes in the centre/edge replay. Independent coarse
tilt/azimuth construction now passes 6,000 synthetic cases and all 2,439 real
replay substitutions, preserving all 7,610 output frames. Learned predictions
and full host lifecycle remain stock; this is not a complete replacement.

Prepared bounded live intermediate tracing at position-filter, offset and
jitter entry. Disabled uprobe registration/cleanup succeeds on stock Android
without restarting the service; no probes have been enabled. Next capture needs
explicit user readiness and tests runtime data readability/overhead as well as
the coordinate divergence. See `input-android-roundtrip.md` for private artifact
names and caveats. No Linux driver changes or flash operations in this batch.

2026-10-30 live intermediate capture succeeded; user reported normal drawing
without known finger contact. Comparison with explicit recording-specific
counter/tick offsets aligns579 reports per stage. The first divergence is
already present before RunPositionFilter (including correction coordinates),
after two matching reports. This directs investigation upstream to position
construction/interpolation and host state, not solely downstream filtering or
boundary clipping. No fix claimed; independent replacement work remains partial.

2026-10-30 gate tracing identifies a replay lifecycle omission: Android enters
centroid recovery at contact start; replay retains zero/old ring history and
invokes learned prediction instead. Initialization clears the position object;
the separate lift-reset path restores invalid-history sentinels. An opt-in
experiment calling stock ResetOnPenLift initially and after500ms input gaps
matches all observed stages in the tested re-entry window (509 interpolation
inputs,489 filter/correction reports,243 model predictions). This is strong
causal evidence, not full parity or a Linux fix. Actual Android reset timing
still needs measurement; do not adopt the gap heuristic as production behavior
or a stage-parity baseline.142 tests pass; v5 disabled reset probes validated.

Actual reset timing is now measured: firmware control report0x07 drives the
stock parser's pen-lift flag and subsequent manager reset, while input continues.
Replay previously skipped these reports. Opt-in `--include-pen-control` restores
this path without a timer or manually injected reset. Three post-reset drawing
segments match every compared live intermediate report within trace coverage.
143 tests pass, including a guard against mixing control-report policies during
substitution verification. This is a replay lifecycle correction, not a deployed
Linux fix or a complete replacement.

Replaying the older centre/edge capture fixes its centre re-entry but leaves
edge discrepancies: exact pressure/time anchors improve172→462 of1,445; the
large edge residuals remain. Next: trace Android intermediate stages during
outer-edge approaches to distinguish remaining position-model/state differences
from boundary amplification. No new physical capture started; readiness needed.

Outer-edge trace now captured with user-confirmed normal drawing and no accidental
finger/palm contact or jumps. No trace loss/service restart. Matching model-entry
metadata but differing combination inputs localizes residuals to edge prediction
values (not merely downstream clipping). They also differ after a recorded lift
reset. Model0/method3 matches at first divergence; model4/method7 and2/method6 do
not. Prepared optional raw predictor-feature tracing to distinguish feature from
predictor differences; disabled probes validated/cleaned.144 tests pass, plus an
expanded emulator test verifies both25-entry raw feature arrays. Another short
user-ready edge capture is required; no capture running or Linux fix deployed.

Feature capture completed with normal user-reported behavior and no trace loss.
Two active edge features have a substantial scale mismatch. Their construction
uses the stored average pen voltage and gain normalization. Read-only gain audit
agrees with replay to at most one float ULP; the changing average-voltage state
is now the narrower hypothesis. Opposite-axis unused features and missing-tag
payload bits must not be mistaken for causal differences.146 tests passed;
prepared/validated disabled voltage-entry probe for direct confirmation in the
next explicitly user-ready edge capture. No production fix claimed or deployed.

Direct voltage tracing confirms warm-average divergence. Diagnostic replay
seeding the EWMA accumulator from each capture's own saved average (once after
matching pen identity) makes317/317 traced voltage values bit-exact and all
2,660 matched coordinate anchors exact. Independent older centre/edge capture
also becomes1,445/1,445 exact, resolving its large edge residuals. These are
subset comparisons, not full stream parity: projected counts still differ by
one in the new recording. No coordinate fitting, model-weight changes or phone
patches. Reconstructed `pen_voltage_average.py` passes1,000 stock-oracle cases;
151 total tests pass. Exact prospective warm-state initialization and learned
prediction replacement remain to do; no repeat needed for this localization.

Exact partial voltage snapshot fixture is now implemented/validated synthetically
and against pinned initialization; prospective capture still needed. It restores
actual accumulator/count/average only after identity matching, without inferred
warm-up count. Further audit finds8,216/8,216 shared XY/pressure/tool tuples exact
under a fixed symmetric duplicate-removal projection. Two replay-only trailing
samples come from the final HID report just before the capture deadline; no
subsequence search or spatial fit. Other evdev/lifecycle fields remain outside
this projection.154 full tests plus the new projection test pass. No phone patch.

Prospective exact-voltage-state capture now replayed:223/223 inspected voltage
pairs match Android exactly, but full coordinate anchors are1,444/1,503 exact;
small residuals remain, so full parity is not established. Actual lift reports
are used despite shorter user pauses early in the recording. Android math-library
rounding is under audit. Independently reconstructed voltage normalization passes
1,000 stock-oracle cases and1,555 full-replay substitutions without changing any
of12,884 recorded frames.157 tests pass. No learned weights published, no phone
deployment, no further physical input requested yet.

Pinned Android trig/pow audit leaves all frames unchanged. The remaining lead is
66 x-axis predictions whose extended feature slots8–24 retain nonzero Android
values versus replay zeros; coarse_x differs in those same66 combine calls.
Investigate auxiliary feature lifetime and predictor consumption next. This is
not yet a proven cause or a correction suitable for deployment.

Extended-feature provenance now localized: position+0x5d0/+0x658 stores17 doubles
per axis, copied into the stack-local auxiliary object and saved back. Edge gates
skip recomputation for the middle x antenna while model4 can still read the cache.
At first/last discrepant counters, replacing only slots8–24 reproduces Android's
x prediction exactly in the stock leaf. The old snapshot omitted this cache.
New explicit cache snapshot/replay fixture is tested, including stock lift-reset
retention. Current read-only cache agrees with recorded live values, but is not
a legitimate pre-capture seed for that earlier recording. Fresh prospective
capture is the next test; no Linux deployment or independent model claim.

Fresh capture now validated: edge-cache seeding alone makes no output difference
on this recording. Remaining discrepancies are startup-only. Restoring the
captured25-byte ring-history state alone eliminates them: all1,572 coordinate
anchors and all6,034 fixed symmetric XY/pressure/tool changes match exactly.
The warm service has invalid-history sentinel(3,3); replay initialization has
(0,0), incorrectly usable as history for this mid-session capture. The broader
estimator seed and ring-only seed produce identical frames. Retain explicit
capture-time restoration, not an unconditional reset or coordinate correction.
No full-event parity, learned-model replacement, or production deployment claim.

Independent extended edge-ratio arithmetic is now implemented and tested:
2,000 synthetic stock-block comparisons and2,715 substitutions across two full
captures leave all22,438 frame records unchanged. Covers17 cached ratio/signal
features, without learned weights. Antenna selection and edge-position conversion
are not included; FPSR exception flags are outside the private bridge's contract.
No production deployment or new user interaction needed for this stage.

Added independent resolved-boundary refresh gating and edge-position conversion.
Each passes4,000 synthetic stock comparisons. Replay substitution preserves
9,554 frames for2,590 gate decisions and22,438 frames across634 conversion calls
in two recordings. Conversion selects caller-provided calibration and clamps
the correction; no private coefficients/weights are embedded in independent code.
Generic coefficient selection is synthetic-tested, not observed in these captures.
Physical region/raw sample selection and combined-stage validation are next;
this is still research infrastructure, not a finished drop-in library.

Physical antenna-to-region lookup is now independently implemented with
caller-provided topology: 2,000 synthetic comparisons and 64,211 full-replay
calls preserve all 9,554 frames. Raw-signal sample index construction remains
stock. The four reconstructed edge stages also pass a composed replay:
voltage normalization + refresh gate + extended ratios + edge-position
conversion, 5,388 executed calls with all 9,554 frames unchanged. Validation
requires each component to actually execute, not merely be installed. No new
device interaction or production deployment; learned prediction and complete
lifecycle/event semantics remain unfinished.

Second-recording composition validation also passes: 6,511 calls and 12,884
unchanged frames. Across both recordings, the composed stages preserve 22,438
frames over 11,899 calls. All 169 regression tests and Ruff F pass. These are
comparisons against each matched stock replay, not a new full Android-parity
claim. Next: reconstruct raw antenna sample selection feeding the ratios.

Raw edge sample-index arithmetic is now reconstructed in `pen_edge_samples.py`.
2,000 synthetic stock-block comparisons cover both axes/edges. A read-only
full-replay audit confirms 2,715 exact selections across the two recordings,
with all 22,438 frame records unchanged. Captured calls cover only axis 1's
upper-edge path; other paths are synthetic-tested only. This audit leaves stock
instructions running, so it is not yet a sample-selection substitution result.
Next: integrate selection with the independent edge pipeline, preserving its
live-register contract. Source-window construction and learned prediction are
still unfinished. No phone changes or new user input needed.

Sample selection now has an actual replacement bridge, validated synthetically
on 2,000 cases and by 1,495 standalone substitutions preserving 12,884 frames.
The new five-stage edge pipeline also passes: 6,608 calls, all 9,554 frames
unchanged. All 172 tests pass. The old four-stage pipeline remains distinct.
Physical source-window construction, learned models and full lifecycle semantics
are still stock; this is not a complete drop-in replacement.

Expanded coverage: the complete older perimeter recording also passes the
five-stage replacement, 77,865 component calls and all 41,860 frames unchanged.
Its 14,825 sample selections cover both axes and lower/upper directions.
Next physical validation needs a new prospective multi-edge recording with
exact pre-capture voltage/ring/cache state; the older perimeter snapshot lacks
those later fields. This separates substitution correctness from live Android
equivalence. No capture active; await explicit readiness.

Fresh prospective multi-edge capture now validates the captured strokes against
Android: 4,203/4,203 unique coordinate anchors and 10,323/10,323 fixed projected
XY/pressure/tool changes match, without spatial fitting. Five-stage replacement
preserves all 17,767 replay frames over 29,393 calls. Real sample selection
coverage includes both axes and both edge directions. User reports normal
drawing, but left top edge was incomplete and navigation bars blocked bottom
drawing areas; do not claim those regions tested. Timing/full event lifecycle,
tilt and complete middleware remain outside this result. No active recording.

Post-gate physical boundary resolution is now independent too: 2,000 stock and
replacement synthetic cases pass; full multi-edge replay preserves all 17,767
frames over 5,454 calls, including 1,428 second-region lookups. Invalid-region
handling has synthetic coverage only. Earlier gate-input bounds resolution and
source-window construction still run stock. All 175 tests and Ruff F pass;
no phone changes or new interaction required.

Earlier bounds resolution and two upstream DFT helpers are now independent:
complex-bin peak selection and bounded nine-bin power-window reconstruction,
including ROI extrapolation. The combined nine-stage signal/edge pipeline
preserves 59,627 frames across the fresh multi-edge and older perimeter recordings
over 384,449 executed calls. All182 tests pass. Unsupported/sentinel-adjacent
window layouts fail closed; no hidden stock fallback in these substitutions.
Learned predictors, raw report parsing, other preprocessing and lifecycle still
run stock. Next physical validation: tilted-tip/hover/re-contact with a fresh
partial-state snapshot. No recording active; await readiness.

That prospective tilted-tip/hover/re-contact capture is now complete; user reports
normal drawing. Initial residuals came from three recorded 0x39 control envelopes
omitted by replay. Opt-in `--include-pen-recontact-control` feeds their original
payload through the stock parser (requires `--include-pen-control`); historical
policy remains reproducible and verifier rejects mismatched policies. Corrected
replay matches all 1,740 coordinate anchors and 4,705 fixed projected changes.
The independent DFT power-window replacement preserves all 11,756 frames over
21,818 calls. Seven edge components never execute on these central strokes, so
the strict nine-stage coverage check correctly rejects that claim. Full timing,
tilt, lifecycle and standalone replacement remain unproven. All 183 tests and
Ruff F pass. No active capture or live library change; continue offline with
remaining stock-dependent stages before requesting more physical interaction.

The next larger preprocessing stage is now independent: tip/ring power assembly,
including per-axis window construction, first-maximum consistency checks and
physical-end indication. One thousand synthetic differential cases compare
complete output/object blocks, return values and untouched inputs. Standalone
replacement preserves the tilted and multi-edge frames over19,953 calls.
The distinct `power_signal_pipeline` substitutes this larger stage instead of
the nested DFT-window hook; all components execute in three regression captures,
341,636 calls /87,069 unchanged frames. Historical options remain unchanged.
No private weights/configuration are embedded in the portable implementation.

Fresh mixed-tool validation is now the next interaction: tip/eraser/tip with a
new expanded pre-capture state snapshot and recorded control reports. Older
mixed data lacks these state fields and remains a substitution-regression test,
not proof of complete Android equivalence. Await explicit ready; no capture is
active and no code was deployed to the phone. Learned predictors, raw parsing
and remaining ABI/lifecycle still prevent a standalone replacement claim.
Final full suite:187 tests pass; Ruff F passes.

Fresh mixed-tool capture is now validated with its own expanded snapshot and
recorded controls. User reports normal behavior. All2,807 coordinate anchors
(2,741 tip,66 eraser) match Android, and its11,059 projected changes are an exact
prefix of replay's11,061. The two unmatched final changes come from a HID read
only0.087709ms before recorder end: plausible endpoint censoring, not full-sequence
equality or proof of timing/lifecycle equivalence. Untrimmed evidence is retained.
Standalone power assembly passes10,017 substitutions with all21,101 frames
unchanged. Full composition coverage is intentionally rejected on these central
strokes because seven edge stages never execute. No live changes or new physical
input needed for this milestone; next work remains the stock-dependent learned
predictors, raw parsing and host lifecycle/ABI.

### Learned predictor execution checkpoint (2026-10-30)

The pinned Zeta registry has24 compiled predictors. Added an independent bounded
decision-program executor and private lowering with static constant-address
proofs. This removes native predictor execution for selected models; it does
**not** replace their learned vendor parameters with independently trained data.
Extracted constants/programs remain private and in memory. Open-source/drop-in
status still depends on resolving model-data provenance as well as remaining
middleware paths. Do not describe this as an open replacement for the weights.

Four small Nabu models additionally have decision-graph extraction with ordered
binary64 leaf sums and strict missing-tag/NaN behavior. Full path expansion does
not scale to larger Keyphus models, so that extractor deliberately remains limited.
The shared-control-flow program representation handles larger models without
exponential expansion. Isolated tests caught pre-index feature-load writeback;
both address analysis and execution now reproduce it.

Eight-model near-border substitution passes4,782 calls /17,767 multi-edge frames.
The18-model position/near/outer-border subset passes17,839 calls /17,767 frames
on multi-edge,7,898 calls /21,101 frames on fresh mixed-tool, and41,990 calls /
41,860 frames on older perimeter. All frame data remains identical to matched
stock replay; live coverage is the Keyphus functions used by this pen, not every
registered model. The other variants have isolated oracle-test coverage.
Six larger delta predictors are currently under extended isolated validation;
their callee-save stack frames are explicit and bounded, not ignored.

Delta-model isolated checks now pass too, including randomized incoming callee
registers and preservation checks. All24-model-installed replay runs pass:
17,839 calls /17,767 multi-edge frames;7,898 calls /21,101 mixed-tool frames;
41,990 calls /41,860 perimeter frames. Total67,727 calls /80,728 unchanged frames.
No delta entries execute in these recordings; do not inflate the live-coverage
claim. See `pen-predictor-execution.md` for formats, limits and provenance.

Next requested physical test is fresh slow/fast strokes with a new partial-state
snapshot. The phone is currently absent from both ADB and fastboot; cause unknown.
No phone reboot, power command, flash or service restart was sent. Reconnect/wake
and wait for explicit readiness/start prompts before another capture. No capture
is active. The final whole-suite run is still completing locally.

Final validation is complete:195 tests and Ruff F pass. No tests or replays are
left running. Await device reconnection and explicit readiness for the next
capture; no further pen interaction has been started.
