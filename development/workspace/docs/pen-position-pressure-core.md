# Pen position and analog pressure reconstruction

The processing reconstruction below is validated against existing private
recordings. Corrected magnitude replay passes all eight captures (156,820 frames,
141,948 calls). Whole processing and composed integration batches pass all seven
eligible captures (142,327 frames). The old interpolation-pause recording retains
its out-of-range DFT selector exclusion.

The first magnitude/processing runs found an infinity-to-integer exception in
multiedge. Saturating before conversion matches ARM FCVTZS on 20,013 tested
float32 bit patterns. The failed runs remain preserved; corrected batch 02 and
composed batches 09/10 pass. The expanded pen suite passes 226 tests, with both
initially skipped private-libm checks subsequently passing separately.

Manager reconstruction and the new standalone data-only replay are documented in
[pen manager and runtime reconstruction](pen-manager-runtime.md). That document
is the current status; the detailed sections below retain the development
sequence and its earlier checkpoints. Private initialization/model/calibration
fixtures, host-math conventions and live Linux validation limits still apply.

| Stage | Synthetic oracle evidence | Recording replay |
| --- | --- | --- |
| Five-antenna hover centroid | 16,000 complete-memory cases pass | All eight captures, 156,820 frames and 94,168 calls pass |
| Retained PUC status | 16,000 complete-memory cases pass | All eight captures, 156,820 frames and 94,180 calls pass |
| Antenna-to-sensor conversion | 24,000 complete-memory and return-value cases pass | All eight captures, 156,820 frames and 375,616 calls pass |
| Pressure neighbor-bin selection and pressure index | 24,000 complete-memory cases pass | All eight captures, 156,820 frames and 69,420 calls pass |
| Model presence lookup | 6,000 complete-memory cases pass | All eight captures, 156,820 frames and 188,348 calls pass |
| Seam centroid correction | 16,000 complete-memory cases pass | All eight captures, 156,820 frames and 93,640 calls pass |

Evidence prefixes are `pen-hover-com`, `pen-puc`, `pen-ant-convert`,
`pen-pressure-index`, `pen-model-presence`, and `pen-seam-com`, with
`-tests-20261109-01.log` and `-batch-20261109-01.log` suffixes.

Hover processing preserves binary32 square-root rounding, truncates magnitudes,
subtracts the minimum signal, and applies signed eight-bit antenna offsets. Flat
signals mark both position statuses as six and preserve the caller's coordinates.
PUC processing retains per-axis countdowns and modifies only the native input flags
and status transitions. Antenna conversion preserves the native order of binary64
operations, signed conversion saturation, unsigned region-offset overflow, seam
flag retention, and region selection. Its bounded topology supports up to three
regions, two axes, and 16 DFT windows where applicable.

Pressure processing preserves native neighbor tie-breaking and uses the captured
120-byte pressure calibration table. The index computation uses separate
binary32 operations followed by binary64 addition of 0.5 before signed truncation.
It preserves prior pressure when either primary or secondary power is zero. The
new code does not remove the dependency on private calibration data.

Model lookup covers initialized nested maps. Mid-screen lookup sets its flag when
a vendor model exists and preserves it otherwise. An absent outer model-zero entry
is rejected because the native routine would insert a map node; map construction
is outside this adapter's scope. Border lookup respects its global enable flag
and allows a missing model-four entry.

Seam correction preserves the assembly operation order for its binary32
polynomial and binary64 weighted centroid. Its synthetic and replay comparisons
use the same host `math.pow` implementation as the existing replay harness; this
is not an independent bit-exact Android `pow`/`powf` validation. Non-finite power
inputs remain outside that bounded harness contract.

The complete position solver, ink/tilt orchestration, remaining
beacon/pressure orchestration, magnitude-to-bits and analog zero-force processing
still need reconstruction. These individual substitutions do not establish a
standalone pen implementation or resolve the older Android projection differences.

Border-corruption history (`next-pen-border-history-20261109`) passes 24,000
complete-memory and return-register cases, including resets, countdown underflow,
reused position history and asymmetric axis updates. Its full recording batch is
running. High-frequency hover indication (`next-pen-highfreq-hover-20261109`)
passes 16,000 complete-memory cases, including retained thresholds, identity/time
resets, hysteresis and shared database writes; its recording batch is running.

Position auxiliary-state creation and storage pass 16,000 complete-memory cases
(`pen-ls-transfer-tests-20261109-01.log`). The implementation preserves padding,
per-axis conditional writes, error counters, ring history, raw DFT transfer and
optional result fields. Stitched-region power cropping passes 16,000 complete-memory
cases (`pen-stitched-crop-tests-20261109-01.log`), including secondary-region lookup
and missing-region handling. Their individual recording batches are running.

The next pre-solver signal-trend stage passes 16,000 complete-memory and return
comparisons (`pen-signal-trend-tests-20261109-01.log`). It preserves near-edge
bypass, missing-region behavior, amplitude thresholds, failure counters and status
updates. Its recording batch is running separately; it is not included in the
66-component batch.

The `border_history` batch now passes all eight recordings: 156,820 frames and 118,732 calls, with unchanged source hashes.

The `highfreq_hover` batch now passes all eight recordings: 156,820 frames and 93,645 calls, with unchanged source hashes.

The ten staged integration tests pass in 202.399 seconds
(`pen-position-integrated-tests-20261109-01.log`).

Phase criteria pass 16,000 complete-memory/return cases after a NaN comparison
correction (`pen-phase-criteria-tests-20261109-02.log`). Failed run `01` exposed
the decompiler ambiguity; native `B.GT` does not reject unordered comparisons.
The model uses the already reconstructed stock bearing approximation, not libm
atan2. Amplitude criteria pass 24,000 complete-memory/return cases
(`pen-amplitude-criteria-tests-20261109-01.log`), preserving unsigned differences,
correction order, counters, squared-power overflow and flag-gated writes.

The complete per-axis and two-axis pre-solver wrappers and ring validation pass
18,000 complete-memory/return cases (`pen-prels-tests-20261109-01.log`). They
compose owned signal-trend, amplitude and phase logic, including history flags
and last-failing-axis return selection. Their eight-recording batch is running.
These later criteria/wrappers are not yet in the 66-component combined batch.

Completed `ls_transfer` replay: 8 recordings, 156,820 frames, 144,030 calls; batch source hashes unchanged.

Completed `stitched_crop` replay: 8 recordings, 156,820 frames, 188,336 calls; batch source hashes unchanged.

Completed `signal_trend` replay: 8 recordings, 156,820 frames, 100,772 calls; batch source hashes unchanged.

Completed `prels` replay: 8 recordings, 156,820 frames, 99,122 calls; batch source hashes unchanged.

Completed `pen_composed` replay: 7 recordings, 142,327 frames, 4,285,728 calls; batch source hashes unchanged.

Auxiliary signal cleaning passes 18,000 complete-memory/return cases (`pen-signal-clean-tests-20261109-01.log`). The complete two-axis tip/ring cleaning flow also passes 18,000 cases (`pen-clean-flow-tests-20261109-01.log`); its recording batch is running. Three/five-antenna ring centroid selection passes 24,000 complete-memory cases (`pen-ring-centroid-tests-20261109-01.log`), including edge windows, signed center conversion and flat signals. These stages are not yet in the combined batch.

Prediction dispatch (`67f750`) passes 2,400 complete-memory cases using all 24
reconstructed predictor programs and initialized model-map fixtures
(`pen-predict-dispatch-tests-20261109-01.log`). The bridge preserves partial-word
feature sentinels, per-axis categories, history features, model dispatch and
coarse/fine combination. Vendor-derived programs/constants remain private inputs;
missing map entries fail closed rather than attempting native insertion.

Centroid tilt/azimuth (`680458`) passes 18,000 complete-memory cases
(`pen-centroid-tilt-tests-20261109-01.log`). It owns the three/five-antenna centroid
calls, border gates, tilt and azimuth writes. Stock bearing remains independently
reconstructed; asin uses the same host-libm convention as the oracle harness and
is not independent Android-libm verification. Ring-distance prediction (`67fee8`)
passes 2,400 complete-memory/return cases in 40.667 seconds
(`pen-ring-distance-tests-20261109-01.log`).

The 71-component combined batch `pen-composed-batch-20261109-07.log` passed all seven eligible recordings (142,327 frames)
from formatted staging directory `pen-integration-staging-20261109-05` (42 Python
files; Ruff F checks pass). It adds pre-solver/ring validation, auxiliary cleaning,
ring centroids, prediction dispatch and centroid tilt to the 66-component batch.
Ring-distance and the full tilt-selection wrapper are not in this batch.

Auxiliary cleaning recording replay completed: 8 recordings, 156,820 frames and 50,386 calls; source hashes unchanged.

Ring-centroid replay validates seven recordings and 1,482 calls. Perimeter made
zero calls and has equal recorded frames/counts, but is explicitly unexercised.
The batch verifier refused a false coverage claim; completion audit
`pen-ring-centroid-completion-audit-20261109-01.json` verifies all pinned hashes.

Full tilt-selection (`6702a4`) passes 6,000 complete-memory cases in 38.443 seconds
(`pen-tilt-flow-tests-20261109-03.log`). Run 01 stopped at an unimplemented test
harness atan2 import. Run 02 exposed native FCVTAS rounding and an 80-degree cap
omitted by decompilation. Run 03 corrects both; the centroid branch separately
uses FCVTZS truncation. Host asin/atan2 are shared oracle conventions, not an
independent Android libm claim. Its eight-recording batch passed with unchanged source hashes.

Whole edge feature construction (`672d00`) passes 12,000 complete-memory cases
in 32.890 seconds (`pen-edge-feature-flow-tests-20261109-01.log`), composing
voltage normalization, region/gate selection, edge samples/ratios, coefficient
mapping, shifted tip normalization and feature writes. Whole model feature
preparation (`671d38`) passes 12,000 cases in 37.928 seconds
(`pen-feature-flow-tests-20261109-02.log`); run 01 lacked the test harness atan2
callback. Pow/sincos/atan2 use the existing host-libm replay convention. Whole feature preparation passed all eight recordings. Edge feature construction
matched all eight, with 19,616 calls across four exercised captures; the other
four are explicitly unexercised. See its completion audit. Neither is in the
71-component combined batch.

Prediction dispatch completed all 8 recordings: 156,820 frames and 63,521 calls, unchanged source hashes.

Centroid tilt replay validates seven recordings and 741 calls. Perimeter has
zero calls and equal output only; completion audit
`pen-centroid-tilt-completion-audit-20261109-01.json` verifies pinned sources.
The edge-feature batch also encountered unexercised recordings; resume batch
`02` completed the remaining captures without treating zero calls as coverage.

Whole prediction orchestration (`66f72c`) passes 3,000 complete-memory cases
in 43.288 seconds (`pen-xgboost-flow-tests-20261109-02.log`), composing ring-history,
feature preparation, model selection, owned inference and coarse/fine combination.
Run 01 rejected the synthetic fixture's uninitialized border-position doubles;
run 02 initializes those caller inputs. No model data ownership claim changes.
Whole ring centroid processing (`66d0cc`) passes 18,000 complete-memory cases
in 18.276 seconds (`pen-ring-centroids-flow-tests-20261109-01.log`), preserving
sliding-window tie behavior, shifted peaks, edge fallback and untouched outputs.

Physical-border centroid (`670dd0`) passes 24,000 complete-memory/return cases
in 26.249 seconds (`pen-border-com-tests-20261109-02.log`). Run 01 exposed native
B.LE unordered handling: zero-signal NaNs pass through, rather than being clipped.
Near-border model availability (`66c404`) passes 6,000 initialized-map cases in
4.202 seconds (`pen-near-model-presence-tests-20261109-01.log`). Recording batches
for whole prediction, ring centroids, border centroids and near-border availability
all passed eight recordings with unchanged source hashes.

Complete ink-flow (`668290`) audit 02 passed 128 whole-call memory comparisons
and all 12,321 speed-pause frames with native execution retained. Audit 01
exposed a missing auxiliary-cleaning flag and a diagnostic output offset; both
were corrected before audit 02. Whole-position (`663f50`) audit 01 passed the
same 128-call/12,321-frame checks. Full substitution of each flow across all
eight recordings is running; these stages are not integrated into the main CLI.

Beacon transfer and initialized vendor/voltage getters pass 18,000 complete-memory
cases in 36.353 seconds (`pen-beacon-transfer-tests-20261109-01.log`).
Whole beacon (`662ee0`), analog pressure (`684e20`) and pressure orchestration
(`682520`) are now reconstructed in isolated staging directories and under
whole-call memory audit. They are not yet validated. Magnitude-to-bits, analog
zero-force and outer processing remain native algorithm dependencies.

`tilt_flow`: 156,820 recorded frames, 93,644 replacement calls across eight captures.

`feature_flow`: 156,820 recorded frames, 50,384 replacement calls across eight captures.

`xgboost_flow`: 156,820 recorded frames, 50,384 replacement calls across eight captures.

`ring_centroids_flow`: 156,820 recorded frames, 97,462 replacement calls across eight captures.

`border_com`: 156,820 recorded frames, 188,336 replacement calls across eight captures.

`near_model_presence`: 156,820 recorded frames, 94,168 replacement calls across eight captures.

Whole ink substitution completed all eight recordings with unchanged source hashes: 156,820 frames and 94,168 calls.

Whole beacon, analog-pressure and pressure-orchestration audits each passed
128 complete-memory comparisons and 12,321 speed-pause frames. Their all-eight
substitution batches are running. Analog zero-force vendor selection, antenna
copy, border regression, border handling and signal preparation pass 18,000
complete-memory/return cases in 8.010 seconds; its recording batch is running.

Whole magnitude-to-bits (`68de68`) audit 01 passed 128 complete-memory comparisons
and 12,321 speed-pause frames; all-eight substitution is running. Its twelve
lookup, noise and signal-access helpers pass 18,000 cases (14.096 seconds).
Threshold and K compensation pass 12,000 cases (17.038 seconds, run 02); run 01
exposed unsigned FCVTZU conversion omitted by decompilation. Free-axis search
and decisions pass 12,000 cases (53.956 seconds), and blocked-axis search and
decisions pass 6,000 cases (10.878 seconds).

Analog zero-force moments, features and quadratic expansion pass 12,000 cases
(9.761 seconds, run 04). Runs 01–03 exposed decompiler reassociation and signaling
NaNs in untouched output fields. Voltage regression and the calibrated proximity
network pass 2,400 memory/return cases (10.098 seconds). Whole analog zero-force
audit 01 passes 128 memory checks and 12,321 speed-pause frames; full substitution
is running. The network uses private calibration and the existing host expf
replay convention; no independent Android libm claim is made.

Complete processing orchestration (`680d2c`) passed its 128-call whole-memory audit. Full corpus substitution is still under validation.
The private ABI bridge preserves the native ephemeral zero-force output address
(SP minus 0x190) because the native object retains a pointer into that slot.

`position_flow` completed all eight captures: 156,820 frames and 94,180 replacement calls, unchanged source hashes.

`beacon_flow` completed all eight captures: 156,820 frames and 76,959 replacement calls, unchanged source hashes.

`analog_pressure` completed all eight captures: 156,820 frames and 25,575 replacement calls, unchanged source hashes.

`pressure_flow` completed all eight captures: 156,820 frames and 25,575 replacement calls, unchanged source hashes.

`analog_zero_signals` completed all eight captures: 156,820 frames and 98,304 replacement calls, unchanged source hashes.

`analog_zero_flow` completed all eight captures: 156,820 frames and 50,817 replacement calls. Batch 01 verified unchanged source hashes.

`analog_zero_calculators` completed all eight captures: 156,820 frames and 34,516 replacement calls. Batch 01 verified unchanged source hashes.

`mag_helpers` completed all eight captures: 156,820 frames and 362,042 replacement calls. Batch 01 verified unchanged source hashes.

Manager output, identity and runtime follow-up evidence is maintained in [pen manager reconstruction](pen-manager-runtime.md).
