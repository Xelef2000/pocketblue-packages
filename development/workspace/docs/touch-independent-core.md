# Independent touch math checkpoint — 2026-11-07

This is an incremental behavioral reconstruction, not a finished touch driver
or Android ABI replacement. Android stays unchanged. Private vendor binaries,
configuration dumps and decompiler exports are not incorporated into portable
source. Callers supply geometry/tuning; publication still needs provenance review.

## Current checkpoint (2026-11-08)

The complete standalone replay matches all **19 saved touch recordings**:
178,432 complete frame objects and 270,499 contact records. It runs from raw
packets through owned detector/tracker state to visible host contacts, without
loading the vendor library, an emulator or recorded handoff decisions. The
tracker generates all 16 handoffs. Validation used the reproducible portable
archive with isolated Python (`-I -S`); source hashes remained unchanged.

All **244 tests pass in 594.041 seconds** with the private native oracle enabled
(`touch-owned-standalone-full-tests-20261108-01.log`). Corpus evidence and source
hashes are in `owned-touch-archive-batch-20261108-01.log`,
`owned-touch-archive-sources-20261108-01.json` and
`owned-touch-checkpoint-20261108-01.json`, under `artifacts/touch-re-work/`.

The scope is the explicit paired, flat topology and inactive-pen context, with
private external tuning profiles. These results establish exact saved native
replay outputs, not complete equivalence to Android's live stack. Native
internal-state audits additionally cover the five development recordings and
the baseline/corner cases described at the end of this log. Split-gap behavior
still has synthetic-only coverage. No device software changed.

Next: boot the Duo into Linux and validate this archive's ARM64 replay outputs
and runtime using saved captures, without changing input services. Linux input
integration, changing posture, live precision and cold/suspend lifecycle remain
outstanding. The device currently runs Android 12; no Python interpreter was
found in its ADB shell path. See [the standalone guide](touch-standalone-input.md).

The remaining sections are chronological evidence; older “next step” statements
are historical. The last combined 113-substitution checkpoint remains
`owned-matching-frontend-20261108-01`: 37,562 exact frames and 209 tests at that
revision. That older harness retains native orchestration; the standalone
frontend bypasses it. Replacement-flag counts are not completion percentages.

## Implemented boundaries

| Independent module under `tools/touch-re/` | Stock boundary | Validation |
| --- | --- | --- |
| `touch_geometry.py` | `DetectedArray::ConvertPositionFromAntennaToMmAndFlip`, `0x5ba000` | 6,000 bit-exact synthetic calls; real-sequence substitution |
| `touch_stretch.py` | `ReportInformation::RunStretching`, `0x5d5578`, including numeric region selection | 6,000 bit-exact synthetic calls; real-sequence substitution |
| `touch_blob_radius.py` | `TouchDetection::SetBlobRadius`, `0x5dbca4` | 4,000 bit-exact synthetic calls; active-path replay validation |
| `touch_radius_history.py` | `TouchDetection::SetTrackRadius`, `0x5e7cf8` | 6,000 stateful synthetic calls only; zero entry calls in current three replays |
| `touch_border.py` | `TouchDetection::SetBlobOnBorderFlags`, `0x5dbb4c` | 6,000 synthetic calls; four complete recording substitutions |
| `touch_likelihood.py` | `TouchDetection::CalculateLlr`, `0x5dc604` | 2,000 randomized four-model calls; four complete recording substitutions |
| `touch_thumb.py` | `TouchDetection::ThumbsHeuristicsUpdate`, `0x5e4924` | 3,000 synthetic calls; see live-path validation below |
| `touch_classifier_input.py` | `TouchDetection::ClassifierInit`, `0x5dc450` | 3,000 synthetic calls; feature order, masks, sentinel |
| `touch_classifier_tree.py` | `TouchDetection::TreeClassifierHeuristics`, `0x5ddb68` | 5,000 synthetic calls; includes independent thumb and virtual-area predicates |
| `touch_blob_moments.py` + private layout adapter | `AddNewJunction`, `CalcNewParamsForMergedBlobs`, `CreateNewBlob` | 4,000 add + 4,000 merge + 3,000 creation synthetic calls |
| `touch_blob_labels.py` + private layout adapter | `MergeSameBlobsData`, `0x5db720` | 2,000 full-memory synthetic cases |
| `touch_peak_saddle.py` | `MergePeaksByShortSaddle`, `0x5e3830` | 4,000 randomized heat/peak cases |
| `touch_long_saddle.py` | `MergePeaksByLongSaddle`, `0x5e3a18` | 4,000 randomized heat/peak cases; four full recordings |
| `touch_peak_detection.py` | `DetectPeakPerJunction`, `0x5dbf58`, including `GetNeighborsDataForPeak`, `0x5e3468` | 6,000 randomized full-blob oracle cases; replay results below |
| `touch_cell_grouping.py` + private layout adapter | `RunCclForSpecificJunction`, `0x5e3fa4` | 6,000 full-memory oracle cases, including altered neighbor state and errors |
| `touch_ccl_scan.py` + private layout adapter | `RunCcl`, `0x5db5cc` | 2,000 randomized rectangle/full-memory oracle cases |
| `touch_topography.py` + private layout adapter | `RunTopographySegmentationFeature`, `0x5e3d28` | 1,200 complete-object/blob oracle cases; explicit error and partial-output tests |
| `touch_halo.py` + private layout adapter | `HaloFeatureCalculation`, `0x5dc264`, including its three helpers | 3,000 randomized whole-blob oracle comparisons; three recordings |
| `touch_shape.py` + private interior-block adapter | ellipse block `0x5da4f8` through `0x5da830` inside `FeatureExtraction` | 6,000 partial-native whole-blob comparisons; two recordings; host-libm atan caveat |
| `touch_report.py` + private layout adapter | `Reporter::FillTouchReport`, `0x392bf8` | 6,000 whole-record oracle cases, including exceptional floats; corner replay |
| `touch_track_lifecycle.py` + private layout adapter | `SetTrackStatus`, `0x5c96f4`; `IsTrackedFingerClosed`, `0x5ca864`; `IrregularEventHistoryHandling`, `0x5c1984` | 12,000 closure cases; 3,000 status and 3,000 history cases; 21,445 exact full replay frames |
| `touch_track_filters.py` + private layout adapter | `UpdateBlobSize`, `0x5c8330`; movement rectangle, `0x5c83c0`; `DoIIR`, `0x5c9070`; distance bucket, `0x5c84f8` | 4,000 leaf and 4,000 inline comparisons per routine; active replays below |
| `touch_track_filter_selection.py` + private layout adapter | separation status, `0x5c8604`; IIR parameters, `0x5c86a4` | 6,000 leaf and 6,000 inline comparisons per routine; active replays below |
| `touch_match_limit.py` + private layout adapter | `UpdateMatchLimit`, `0x5c8dec` | 10,000 whole-object oracle comparisons; 20,519 exact replay frames |
| `touch_jitter.py` + private interior adapter | `JitterRestrictor` after region routing, `0x5c90f4..0x5c93fc` | 12,000 whole-object state-sequence comparisons; 20,519 exact replay frames |
| `touch_velocity.py` + private layout adapter | prediction error `0x5c8414`, speed `0x5c847c`, active inline block `0x5c75cc`–`0x5c763c`, reported update `0x5c8748` | 34,000 oracle comparisons; replay validation below |
| `touch_kalman.py` + private layout adapter | velocity bucket `0x5c99e4`, velocity/SNR selection `0x5c9bd8`, per-axis covariance/gains `0x5c9e94` | 24,000 oracle comparisons; replay validation below |
| `touch_kalman_setup.py` + private interior adapter | regional SNR `0x5c955c`–`0x5c95f4`, covariance seed `0x5c960c`–`0x5c96b0` | 16,000 partial-native oracle cases; replay validation below |
| `touch_forward_prediction.py` + private adapter | `IsForwardPrediction`, `0x5ca2bc` | 14,000 whole-object/output oracle cases; replay validation below |

The `reference_touch_*_hook.py` adapters read private native layouts and
skip the replaced function bodies in Unicorn. They are research ABI bridges,
not Linux drivers. The portable modules use standard Python only.

### Coordinate conversion

Coordinates are antenna units converted to physical units using caller-supplied
pitches. The optional edge-pitch path divides an axis into near-edge, interior
and far-edge portions. If **either** axis has edge cells, both axes receive
the half-cell shift. The stitched second-panel override and axis flip happen
after conversion. No final screen clipping occurs at this boundary.
Binary32 intermediate rounding and binary64 edge-pitch multiplication are
explicit. Non-finite inputs and unsupported geometry are rejected.

### Edge stretching

This stage takes an already estimated radius. Each axis uses near-edge
correction first, or far-edge correction if applicable; the interior is left
unchanged. The correction depends on radius and per-edge extent/shift tuning.
It is not equivalent to a single affine calibration matrix. For stitched
panels, it temporarily localizes the second panel, then restores the origin;
a correction crossing panel ownership is pinned to the seam.

The independent core accepts all coefficients, including radius gain and
offset, as parameters. The private adapter reads those from the user's pinned
binary. No claim that this removes all device tuning dependencies. Tests cover
both axes, both panels, seam equality, flips, edges, extrapolated coordinates,
and no-write invariants outside the output fields. Singular stretching inputs
are rejected instead of silently clipped or divided by zero.

### Radius history coverage caveat

The recovered leaf conditionally takes the measured radius, blends it with the
previous radius, or retains the previous radius. The byte flags' wider
classification meaning is not established; source names preserve that
uncertainty. State tests exercise 100 sequences of 60 updates, including
noncanonical flag values. **Zero calls occurred in all three actual replay
substitutions.** Output equality therefore does not validate this leaf on the
device's active path, and it must not be advertised as recovered live smoothing.

### Active blob-radius estimator

A 1,500-frame prefix trace of the edge recording calls `SetBlobRadius` 916
times and `CopyBlobToFingerInput` 856 times, but neither `SetTrackRadius` nor
the separately exported `CalculateBlobRadius`. The active `SetBlobRadius`
contains the profile calculation internally. Artifact:
`touch-edges-radius-stage-trace-20261105-01.json`.

The independent estimator operates on caller-provided inclusive blob bounds.
For each selected row or column it computes binary32 signal sum divided by
peak signal, takes the maximum profile width, then scales by half the antenna
pitch and radius gain. Numeric border codes select the row or column path;
code 5 and a specific override flag use the 4.5 fallback. Other unrecognized
codes preserve the previous radius. No blob finding, lookup derivation or
classification is reconstructed here. Signal lookup and gain remain inputs
read from native state by the private adapter. Zero-peak profiles fail closed;
NaN/Inf behavior is outside this bounded reference domain.

The 4,000 standalone cases test both profile orientations, bounds/single-pixel
profiles, border/fallback codes, override flags and untouched blob bytes.
They use synthetic positive signal tables; a separate unit test covers signed
weights with a positive peak. No claim of all possible pathological inputs.

## End-to-end substitution checks

### Border and classification scoring (2026-11-06)

The independent border stage derives numeric side/corner codes from inclusive
blob bounds and antenna dimensions. It also handles the optional stitched
seam intersection and a near-edge position margin. Flag bytes not explicitly
set by this function retain their incoming values; clearing them would change
stock behavior. Numeric codes are not palm classifications. Real recordings
exercise codes 0–5, but not the special side/seam intersection flag.

The likelihood stage evaluates four caller-supplied quadratic models over ten
features. Masked features have zero centered residual; upper-triangular matrix
products and squared energy use separate binary32 operations, without fused
multiply-add. A class-specific count limit can force the -9999 score. Class
names and upstream feature meanings are not yet established. The independent
module includes no model coefficients; the private hook reads current native
tuning, bias and mode-dependent priors. This is scoring, not the full classifier.

All five active substitutions together preserve **24,191 complete frames**
across edges, two-finger, three-finger/palm and finger rolling. Border calls:
2,171 / 15,856 / 11,822 / 5,495 (35,344 total). Likelihood calls:
2,171 / 15,856 / 13,340 / 5,495 (36,862 total). The larger palm likelihood
count must not be interpreted as a count of physical touches.
Artifacts: `touch-{edges,multifinger,palm-three,finger-roll}-reference-five-20261106-01.json`
and corresponding `reference-five-verification` files in `artifacts/touch-re-work/`.

The separate thumb heuristic tests inclusive ranges of three features, signal
strength and a numeric kind byte. On a match it overrides four scores using
caller-provided class biases and an optional edge penalty. It is neither
the complete tree heuristic nor a final contact acceptance decision. Tests
cover matched/unmatched paths, noncanonical mode bytes, large signed biases,
return value and all blob bytes. INT_MIN bias is outside the reference domain.

Six-stage substitution (adding thumb override) exactly preserves all 11,126
frames of palm/three-finger and rolling. The heuristic is called 9,943 times
with 7 matches in the palm-guided capture, and 6,876 times with 1,295 matches
in rolling. Thus its name must not be interpreted as identifying physical
thumbs. Artifacts: `touch-{palm-three,finger-roll}-reference-six-20261106-01.json`
and matching `reference-six-verification` files. Forty focused tests including
private oracles pass, as does Ruff F. All jobs completed; no phone changes.

The subsequent deliberate thumb-tip/pad capture adds 8,977 exactly preserved
six-stage frames, with 8,254 thumb calls and 532 overrides. User reports normal
behavior and no other contacts. Native replay matches all 8,079 Android geometry
state changes. All numeric border codes are zero; this is center coverage.
The final contact is incomplete at the recording boundary. Artifacts:
`touch-thumb-{native,reference-six,complete-states,reference-six-verification}-20261106-01.json`.
Six-stage coverage now totals **20,103 frames** across palm, rolling and thumb;
five-stage coverage (including these six-stage checks) totals **33,168 frames**.
Neither prompts nor output flags alone establish physical gesture identity.

Private analysis exports: `touch-classification-20261106`,
`touch-classifier-leaves-20261106`, `touch-thumb-20261106`. Remaining stock
dependencies include connected-component detection, feature extraction,
classifier initialization and tree orchestration, tracking and host lifecycle.

### Classifier input and tree ordering (2026-11-06)

Classifier input assembly preserves the integer-feature permutation, converts
unsigned counts/categories to floats, copies three continuous features and
combines byte masks as `base | (mode_mask & mode)`. A continuous value exactly
100 overrides the final ignore mask to one. Wider feature meanings are still
unresolved; this is not upstream heatmap feature extraction.

The independent tree applies the primary/kind penalty first, then (only in
mode zero) a small-blob score override and corner → edge → general thumb
override priority, stopping at the first match. Finally a specific numeric
category combination inside an enabled inclusive virtual rectangle raises the
fourth score. The ABI bridge reads the small-blob score vector from runtime
0x59510; initial use of the Ghidra display address 0x159510 was caught by the
synthetic oracle and corrected before replay. No vector is embedded in the
portable source. The tree hook requires initialized shared touch state instead
of silently skipping constructor side effects.

Tests cover all named branches, finite randomized scores/features, output buffer
canaries, unchanged blob inputs for assembly, and unchanged bytes outside the
four tree scores. Forty-four focused tests including private oracles pass;
Ruff F passes. `reference_classifier_tree` performs independent thumb evaluation
internally: a null standalone `reference_thumb` statistic does not mean native
thumb code is called. The outer classifier loop and feature extraction remain
native even when input/scoring/tree are all replaced.

Combined replay validation finished: all **33,168 complete frame objects**
remain identical across edges, two-finger, palm/three-finger, rolling and thumb.
Input and tree each execute 45,116 times. The input sentinel occurs 121 times
in palm/three-finger and zero elsewhere. Small-blob, penalty, general, edge and
corner paths are exercised; the virtual-area score boost has synthetic coverage
only. Artifacts: `touch-{edges,multifinger,palm-three,finger-roll,thumb}-reference-classifier-20261106-01.json`
and corresponding `reference-classifier-verification` files. Each run combines
geometry, stretch, blob radius, border, likelihood, classifier input and tree
(the latter includes independent thumb math). All jobs finished; no device
commands or live changes were made during this checkpoint.

Subsequent close-finger capture adds **9,595 exactly preserved frames**, bringing
combined classifier coverage to **42,763 frames across six recordings**. Native
Android projection matches 8,921 full-geometry state changes. User reports normal
behavior with some accidental right-panel touches; briefly observed three-contact
output cannot be attributed to a segmentation error. All 17 spans finish before
capture end. Input/scoring/tree each execute 14,823 times in this capture;
no sentinel, virtual-area boost or nonzero border code. Artifacts:
`touch-close-fingers-{native,reference-classifier,complete-states,reference-classifier-verification}-20261106-01.json`.
This supplies close-contact investigation data but does not replace native
segmentation or establish exact physical contact timing.

Initial connected-component investigation is saved privately in
`touch-ccl-20261106`. RunCcl scans bounded heat cells using label and signal
conditions, delegates junction linking/creation, then MergeSameBlobsData
resolves label equivalences. Neither is independently implemented yet. Next
manual coverage should label two fingertips approaching and separating slowly,
then lifting one independently. Prior general two-finger capture does not
establish exact near-contact/merge ground truth. Wait for readiness.

### Blob construction, equivalence merging and short saddles (2026-11-06)

Independent junction moments maintain adjusted/raw signal sums, squared sums,
and weighted X/Y sums with binary32 rounding. Adding to an existing blob clamps
the adjusted signal to a floor; creating a blob does not. These are deliberately
different. Caller supplies baseline correction and floor; private ABI adapters
retain pinned instruction-derived constants, not portable tuning tables.
Merging combines moments, bounds, counts and minimum sample code, invalidating
the source blob. Creation preserves untouched bytes, updates the map label,
and retains the native index increment even on capacity failure. Synthetic
tests compare complete blob/input/map buffers and error returns, including
self-merges, invalid roots and count/index wraparound.

Label-equivalence resolution chooses minimum representatives, propagates prior
representatives, combines the corresponding blob statistics, clears consumed
pairs and updates eligibility/count fields. It does not choose neighboring
cells or infer which physical fingers should be separated. The private adapter
uses independent moment merging internally, so its enabled replay reports zero
standalone `merge_calls` with actual merges counted in `reference_blob_labels`.
Bounds fail closed at unsupported label indices/maps; finite signals are the
tested domain. At this earlier checkpoint, CCL neighbor selection was still
native; see the later cell-grouping section below.

Both moment-only and combined label substitutions preserve all 19,016 complete
frames in close-fingers, palm/three-finger and edges. Respectively:

| Capture | Added cells | Created blobs | Merged blobs | Label resolver calls |
| --- | ---: | ---: | ---: | ---: |
| Close fingers | 230,503 | 76,454 | 7,269 | 54,041 |
| Palm/three-finger | 300,988 | 62,472 | 11,578 | 40,385 |
| Edges | 22,064 | 9,099 | 468 | 10,315 |

These are internal stage invocations, not numbers of physical touches. No
creation/merge errors occurred in these recordings. Artifacts:
`touch-{close-fingers,palm-three,edges}-reference-{moments,labels}-20261106-01.json`
and matching verification reports. Each includes all previous classifier/math
replacements. Earlier 42,763-frame coverage remains a smaller replacement set;
do not claim the new components have run across all six recordings.

The short-saddle stage evaluates peak pairs at squared grid distances 2, 4,
and 5. It compares their combined signal with intermediate samples and a
distance-specific coefficient, clearing the weaker peak on a strict test;
equal heights use raster-order tie breaking. Already-cleared peak flags do not
skip comparisons. The portable function takes the signal accessor/coefficients
as inputs. Tests include signed signal, inactive/noncanonical flags, ties and
strict-threshold equality; native peak detection and long-saddle logic remain.

Full close-finger native trace (`touch-close-fingers-segmentation-trace-20261106-01.json`):
54,041 RunCcl/merge calls, 14,823 short- and long-saddle calls, 14,816 topography
segmentation-feature calls. Private exports: `touch-ccl-leaves-20261106` and
`touch-peak-saddles-20261106`. Combined short-saddle replay verification is complete:
all 19,016 full frame objects remain identical. Peak flags cleared: 1,373 in
close-fingers, 1,329 in palm/three-finger and 14 in edges. These counts do not
identify physical fingers or false touches. Artifacts:
`touch-{close-fingers,palm-three,edges}-reference-saddle-20261106-01.json`
and corresponding `reference-saddle-verification` files. Fifty-one focused tests
including private oracles pass; Ruff F passes. All jobs completed; no device
commands or live changes this turn.

User clarification of the last close-finger recording: "proabably mostly side
by side". Treat it as probably predominantly horizontal, with uncertainty;
do not label every interval horizontal or infer precise alignment from output.
Short-saddle paths depend on grid direction/distance; deliberate labeled axis
coverage would support later segmentation tests. Long-saddle/topography and
CCL junction decisions remain native.

Vertical two-finger held-out validation (2026-11-07): all **14,954** full frames
remain identical with combined short-saddle, labels, moments and previous
classifier/math substitutions. This expands that replacement set's coverage
to **33,970 frames** across four captures. Stock replay matches Android's
14,542 geometry-state changes. User reports normal behavior and one accidental
left-panel palm contact during right-panel work; exact timing unknown.
Short-saddle counts: 27,693 calls / 5,219 cleared flags. Label resolver:
97,431 calls / 14,464 merged blobs. No errors. Artifacts:
`touch-vertical-fingers-{native,reference-saddle,complete-states,reference-saddle-verification}-20261107-01.json`.
Physical-action timing and the brief three-contact output remain uncertain;
exact output parity is not proof of complete independent segmentation.

### Long saddles and peak selection (2026-11-07)

`touch_long_saddle.py` reconstructs the greedy monotone walk between active
peaks. Only pairs at squared distance strictly greater than 5 and strictly
less than the supplied limit qualify. The walk chooses the stronger next
axis sample (horizontal on equality), tracks a valley starting at 1.0, then
compares the binary32 endpoint sum with the scaled valley. It clears the
weaker peak, breaking equal-height ties by raster order. Unlike short saddles,
subsequent comparisons respect already-cleared flags. Byte-distance overflow
and non-finite inputs are outside the validated domain; walks longer than
255 along an axis are explicitly rejected.

Combined long-saddle, short-saddle, labels, moments and previous classifier/math
substitutions preserve all **33,970 complete frame objects** in vertical-fingers,
close-fingers, edges and palm-three. Long-saddle calls respectively: 27,693,
14,823, 2,171 and 11,822. Flags cleared: **0, 0, 0 and 339**. Thus the suppression
branch has real-recording coverage in palm-three, not in either two-finger
recording. These flags do not establish which physical contact was a palm.
Artifacts: `touch-{vertical-fingers,close-fingers,edges,palm-three}-reference-long-saddle-20261107-01.json`
and corresponding `reference-long-saddle-verification` files.

`touch_peak_detection.py` evaluates four axial neighbors with a supplied
tolerance and zero-valued out-of-bounds neighbors. It accepts strict peaks,
or the stronger/earlier member of a two-cell plateau whose partner also has
three lower neighbors and one near-equal neighbor. The adapter preserves the
native ten-peak storage cap and untouched record padding. Tests include ties,
plateaus, image edges, dimensions 1–16 and full-capacity/no-write cases.
Out-of-map plateau partners fail closed; NaN/Inf behavior is not claimed.
Private exports: `touch-peak-detection-20261107` and
`touch-peak-neighbors-20261107`. Replay integration uses
`--reference-long-saddle --reference-peak-detection` in addition to earlier flags.
Full-recording peak-selection checks are now complete: all **33,970 complete
frame objects** remain exactly equal with both new stages and all earlier
substitutions enabled. Calls/accepted peaks: vertical 186,840/33,530;
close-fingers 140,231/19,244; edges 13,705/2,181; palm-three 111,254/14,667.
Total: **452,030 calls / 69,622 accepted peaks**. No capacity rejections occur
in these recordings, so saturation behavior has synthetic coverage only.
Artifacts: `touch-{vertical-fingers,close-fingers,edges,palm-three}-reference-peaks-20261107-01.json`
and corresponding `reference-peaks-verification` files. All 57 focused tests
pass with the private oracle enabled; Ruff F passes. All replay jobs completed.

Held-out diagonal/rotation check subsequently completed with normal reported
behavior and no known accidental contacts. All **17,081** new full frames
match with the same combined substitutions; native replay also matches all
16,731 Android geometry-state changes. New peak selection: 272,807 calls,
34,966 accepted; short-saddle clears1,071 flags; long-saddle clears0.
No saturation or long-saddle suppression branch coverage is added by this
recording. Latest combined coverage: **51,051 frames across five captures**,
724,837 peak-selection calls and 104,588 accepted peaks. Artifacts:
`touch-diagonal-{native,reference-peaks,complete-states,reference-peaks-verification}-20261107-01.json`.
No capture/replay jobs remain running; Android middleware is unchanged.
This validation preceded the CCL adjacency/junction reconstruction below.

At that checkpoint, CCL neighbor decisions and topography orchestration still
depended on the native implementation. Wider feature extraction, tracking and
report lifecycle remain native after the subsequent CCL work below.
This is not yet a stand-alone touch detector or Android drop-in replacement.

### Cell grouping, raster scan and topography (2026-11-07)

`touch_cell_grouping.py` reconstructs the ordered neighbor decisions: join the
first eligible labeled neighbor, emit deduplicated sorted equivalence pairs
for additional labels, or seed a new blob using current/neighbor signal strength.
It preserves partial updates to four mutable neighbor-offset vectors. The
mode-zero future-neighbor gate references the previous-neighbor scratch vectors;
do not replace that observed behavior with an inferred geometric rule.
The current sample argument and heatmap reads remain distinct, including when
a supplied neighbor vector points to the current cell. An initial extended
oracle failure exposed that distinction and was fixed before replay validation.

The private bridge calls the already independent blob-add/create arithmetic.
Pair capacity failure occurs *after* the pair write, clamps the count to
capacity minus one and returns `0xffffffff`; creation failure likewise preserves
the native incremented index. Tests compare input, blob storage, label map,
equivalence pairs and neighbor scratch bytes, not only output coordinates.
6,000 cases exercise join, link, create and errors with both canonical and
randomized neighbor vectors. Synthetic errors are not evidence of physical
errors in the recordings. Unsupported geometry/storage sizes fail closed.

`touch_ccl_scan.py` adds inclusive raster traversal, clearing each visited
label-map cell before testing parent-label membership and encoded sample
cutoff. It preserves binary32 threshold arithmetic, signed saturating conversion
followed by unsigned comparison, visited-counter wrap and early failure exit.
Encoding coefficients are supplied by the private bridge. The bounded model
does not emulate uint16 coordinate wrap beyond supported heatmap dimensions,
non-finite thresholds or external mutations of loop bounds during a call.
2,000 full-memory rectangle tests cover empty bounds, membership filtering,
different thresholds and capacity limits, using independent grouping internally.

`touch_topography.py` orchestrates three thresholds with independent scan,
grouping, blob arithmetic and equivalence merging. Scratch blobs and 240 root
bytes are reset between levels; successful levels write active-blob count and
the low byte of maximum cell count to the feature record. Scan failure aborts
but returns success, whereas merge failure propagates; already-written feature
levels survive. The bridge preserves these unusual native semantics. 1,200
complete-object/blob comparisons include a deliberately over-capacity pattern;
unit tests separately check partial output and merge failure propagation.

All **64 focused tests** pass with the private oracle enabled; Ruff F passes.
Grouping-only combined replay preserves **26,502 full frames** across edges,
palm-three and diagonal: 31,163 / 363,460 / 590,901 grouping calls respectively.
No replay grouping errors. Artifacts:
`touch-{edges,palm-three,diagonal}-reference-grouping-20261107-01.json`
and corresponding `reference-grouping-verification` files.
Full-scan-only replay also preserves the same 26,502 frames. Full combined
topography replay is now complete across **all five recordings / 51,051 full
frame objects**, with exact equality. This actively validates the new grouping,
scan and topography stages, rather than borrowing earlier-stage coverage.

| Capture | Full frames | Main CCL scans | Topography calls | Internal topography scans |
| --- | ---: | ---: | ---: | ---: |
| Edges | 3,900 | 3,892 | 2,141 | 6,423 |
| Palm/three-finger | 5,521 | 5,519 | 11,622 | 34,866 |
| Diagonal/rotation | 17,081 | 17,079 | 32,172 | 96,516 |
| Close-finger, predominantly horizontal | 9,595 | 9,593 | 14,816 | 44,448 |
| Vertical fingers | 14,954 | 14,952 | 27,493 | 82,479 |

Totals: 51,035 main scans visiting 843,768 cells, plus 264,732 internal scans
across 88,244 topography calls. No scan or merge errors occurred in these
recordings; failure handling has synthetic coverage only. Artifacts:
`touch-{edges,palm-three,diagonal,close-fingers,vertical-fingers}-reference-topography-20261107-01.json`
and corresponding `reference-topography-verification` files. All jobs finished.

Flags: `--reference-cell-grouping`, `--reference-ccl-scan`,
`--reference-topography`. Higher-level replacements invoke independent lower
layers directly, so their standalone hook counts can be zero. For example,
topography's internal scans are counted in `reference_topography.scans`, not
`reference_ccl_scan.calls`; main scans still use the latter. Zero standalone
blob-add/create calls do not imply fallback to the native implementation.
Wider feature extraction, tracking, preprocessing and reporting remain native.
No live device modifications were made for these stages.

Prospective three-finger/separate-lift validation subsequently completed over
wireless ADB. User reports normal behavior, no palm contact, and one finger
interaction to reposition the canvas (timing/overlap uncertain). No events were
excluded. Native replay matches16,185 Android geometry-state changes; combined
independent stages preserve **all16,725 complete replay frame objects**.
This extends latest-stage coverage to **67,776 frames across six captures**.

New capture: 447,884 peak-selection calls /49,832 accepted; 2,708 short-saddle
and10 long-saddle cleared flags. The latter supplies suppression coverage beyond
the palm-guided recording, without identifying which gesture caused it.
Main CCL:16,724 scans visiting447,909 cells. Topography:37,281 calls and111,843
completed internal scans. No capacity rejections or scan/merge failures occur.
Classifier sentinel1,462 calls and stretching161 changed positions add active
coverage, not proof of physical accuracy. Cumulative main scans67,759 and
topography scans376,575. Artifacts:
`touch-three-clean-{native,reference-topography,complete-states,reference-topography-verification}-20261107-01.json`.
All jobs finished; Android unchanged. Remaining offline work includes halo/shape
feature extraction and tracker/report state machines; this is still not a
complete independent touch library. No repeat is required solely for the
reported canvas-repositioning touch.

### Halo and ellipse descriptors (2026-11-07)

`touch_halo.py` independently initializes the bounded contact neighborhood,
marks stronger adjacent non-contact cells (the native "meat" pass), and expands
two weaker-signal halo layers. Neighbor order is left/up/right/down; scans are
row-major. Expansion levels prevent a newly added cell from recursively growing
within the same pass. The accumulated halo signal is divided by peak signal,
then doubled for the selected border flag. Blobs at least 11 cells wide or high
receive the native 100 sentinel and zero accumulated halo. Ratios, signal lookup,
threshold scale and epsilon are inputs; the private adapter reads native tuning.
Positive peak and valid nonempty bounded geometry are required.

Three thousand randomized oracle cases compare the entire output blob, covering
small/large rectangles, map edges, other labels, tuning and the border multiplier.
This does not independently reconstruct the signal lookup or model parameters.

`touch_shape.py` independently computes the two covariance eigenvalues, integer
orientation, aspect ratio and count-normalized compactness. Binary32 operation
ordering and the special zero/equal-axis cases matter; this is not a generic
ellipse-fit substitution. Its adapter replaces an **interior basic-block region**,
restores the loop's saved integer registers and resumes the native outer loop.
Weighted central moments and outer feature extraction remain native. The 6,000
isolated comparisons execute only that region, stopping before the next blob;
they compare blob memory, not every register or the whole function.

The angle callback and the existing replay import both use host `math.atan`
rounded to binary32. Exact equality here therefore does **not** establish Android
libm bit-equivalence independently. Degenerate zero axes and negative/zero cross
moments are covered; invalid signal sums and negative discriminants fail closed.

Combined prior replacements plus halo preserve all **18,398 complete frames**:
edges 3,900; palm/three-finger 5,521; thumb 8,977. Halo calls are respectively
2,171 /11,822 /8,254, with nonzero totals 2,096 /11,461 /8,188. These runs also
extend CCL/topography substitution coverage to the older thumb recording.
Adding ellipse replacement preserves all **9,421 frames** on edges and
palm/three-finger, with 13,993 shape calls. Do not extend this new-stage claim to
the earlier six-recording topography total; those other recordings have not yet
been rerun with halo/shape. No contacts or frames were removed for these checks.

Artifacts: `touch-{edges,palm-three,thumb}-reference-halo-20261107-01.json`,
`touch-{edges,palm-three}-reference-shape-20261107-01.json`, and each matching
`reference-{halo,shape}-verification` file. Flags are `--reference-halo` and
`--reference-shape`. **68 focused tests pass**, including the private oracle;
Ruff F passes. No live middleware, kernel or package was changed.

### Held-out corner rolls/drags (2026-11-07)

The prospective 150-second corner capture is complete. User reports normal
behavior and no accidental touches noticed. There are29 complete single-contact
spans, no overlapping contacts, zero framing errors/SYN_DROPPED. Gesture
locations and exact prompt timing are not independently verified ground truth.
The fresh pre-capture snapshot is
`touch-config-before-halo-shape-corners-20261107-02.json`; configuration hash,
boot and service identity are unchanged, with stable repeated reads.

Native replay matches7,424 Android XY and7,924 full-geometry contact-set changes
(excludes identity/timing/adjacent duplicates). Combined independent replacements
including halo and shape preserve all **8,541 complete replay frame objects**,
including IDs and timestamps. Halo and shape each execute8,124 times; halo is
nonzero7,691 times. Border codes0 through5 occur, with584 seam/corner indicators
and584 forced-radius overrides: this adds real-recording coverage for the
previously synthetic-only override branch. No physical corner identity or
absolute accuracy follows from these numeric codes. Stretch changes2,716 of
8,051 calls. No edge-pitch calls or long-saddle cleared flags.

Combined halo-plus-shape coverage is now **17,962 complete frames across three
recordings** (edges, palm-three, corners); halo coverage including the thumb
recording is26,939 frames. These remain replacements within a stock pipeline,
with the existing host-libm atan limitation. No new complete-driver claim.

Artifacts under `artifacts/touch-re-work/`:
`touch-corners-{native,complete-states,reference-shape,reference-shape-verification}-20261107-01.json`,
plus framing/contact-audit reports. Capture provenance and subjective feedback
are in `android-touchscreen-stack.md`. All jobs finished; no live software
changes. No repeat is required; next offline work is tracking/report lifecycle
and remaining feature orchestration.

### Earlier three-stage checkpoint details

All following original/replacement replay frame objects are exactly equal,
including ordering, IDs, states, geometry and recorded timestamps:

| Recording | Frames | Independent coordinate calls | Independent stretch calls | Stretch calls changing XY |
| --- | ---: | ---: | ---: | ---: |
| Edges | 3,900 | 4,054 | 2,026 | 314 |
| Two-finger | 9,165 | 31,718 | 15,857 | 28 |
| Three-finger/palm-guided | 5,521 | 20,258 | 10,128 | 397 |
| Total | 18,586 | 56,030 | 28,011 | 739 |

Edge-pitch sub-branch: zero real calls (synthetic tests only). The remaining
pipeline still executes stock code: detection, splitting, classification,
tracking/filtering, reporting and host lifecycle
are not independently reconstructed by these substitutions.

Private outputs in `artifacts/touch-re-work/` are named
`touch-{edges,multifinger,palm-three}-reference-three-stages-20261105-01.json`
and corresponding `reference-three-verification` reports. Earlier geometry-only
and geometry/stretch-only runs are retained. Verification reports pin original,
candidate and capture hashes. Baselines are `touch-edges-envelopes-20261105-02.json`
and `touch-{multifinger,palm-three}-envelopes-20261105-01.json`.

The historical `reference-three-stages` artifacts above replace the unreached
radius-history leaf, not the active blob-radius estimator. Subsequent
`reference-active-three` artifacts instead replace geometry, stretching and
the active estimator. Keep these experiments distinct.

All three active-stage runs also preserve all 18,586 complete frame objects.
Their blob-radius call counts are 2,171 (edges), 15,856 (two-finger), and 11,822
(three-finger/palm-guided), totaling **29,849**. Across these runs numeric border
codes 0 through 5 are exercised; the forced-override byte is never one, so that
override has synthetic coverage only. Verification files are
`touch-{edges,multifinger,palm-three}-reference-active-three-verification-20261105-01.json`.
Thirty-three focused touch tests, including the private native oracle tests,
pass; Ruff F passes. This turn changed only local research tools/docs, not
phone software or pmaports/Pocketblue packages. All replay processes finished.

### Held-out finger rolling (2026-11-06)

The requested center/outer-edge fingertip-to-pad rolling capture is complete.
The user reports normal behavior and no accidental contacts they noticed;
individual prompt sections and exact gesture timing are not independently
confirmed. The contact audit finds eight complete single-contact spans, with
no initial or overlapping contacts. This is contact-area coverage, not a
pressure measurement (reported touch pressure is constant).

Native replay matches Android's ordered sequence of complete-contact-set
changes: 4,713 XY and 5,323 full-geometry states. That projection excludes
contact identity, timing and repeated identical reports. Substituting the
three active independent stages preserves all **5,605 complete replay frame
objects** exactly, including IDs and recorded timestamps. There are 10,992
coordinate calls, 5,496 stretch calls (1,735 changing XY), and 5,495 blob-radius
calls. Border codes 0 and 2 occur; no forced radius or edge-pitch branch.

Across the four active-stage recordings, the total is now **24,191 unchanged
frames**, 67,022 coordinate calls, 35,344 blob-radius calls and 33,507 stretch
calls (2,474 changing XY). These remain substitutions within the native
pipeline, not a complete independent detector/classifier/tracker.

Artifacts: `touch-finger-roll-{native,reference,complete-states,reference-verification}-20261106-01.json`
under `artifacts/touch-re-work/`. Capture provenance and subjective feedback
are recorded in `android-touchscreen-stack.md`. Next work can proceed offline
on detection/classification using this capture; no new interaction is required
to establish the numerical-stage result.

`verify_touch_replay.py` compares full replay frame objects, not the unordered
projection used for Android comparisons. Exact equality is not proof of all
internal memory equivalence or completeness of the independent implementation.

## Reproduction

Use the existing pod and pinned private library/descriptor/capture paths:

```sh
tools/touch-re/pod.sh exec python3 /workspace/tools/touch-re/probe-replay.py \
  /workspace/artifacts/duo2-stock-touch-pristine.so \
  /workspace/artifacts/input-android-roundtrip-20261018/duo2-stock-touch-edges-20261105-01.jsonl \
  --descriptor /workspace/artifacts/input-android-roundtrip-20261018/android-d6-report-descriptor.bin \
  --stitched --stock-stitch-fallback \
  --reference-geometry --reference-stretch --reference-blob-radius \
  --output /results/NEW-reference-touch.json
```

Use a fresh output name. Run `verify_touch_replay.py STOCK CANDIDATE --output NEW`
against the matching native baseline. Private oracle tests require
`DUO2_STOCK_LIBRARY`; without it the corresponding tests skip explicitly.

Capture provenance, Android comparison limits and the observed stock palm-only
keyboard activation are in [android-touchscreen-stack.md](android-touchscreen-stack.md).


## Tracker/report reconstruction (2026-11-07, after corner validation)

`touch_report.py` reconstructs the tracker-to-reporter conversion. Assembly
uses `FCVTMS` (floor toward negative infinity), despite the decompiler's generic
integer cast. The reference implements the signed-word result including NaN to
zero and saturation; floating exception flags are outside this boundary. Status
is zero when input byte21 equals one, otherwise seven if byte20 is zero, otherwise
two. Timestamp, contact ID and orientation are copied; destination padding is
preserved. Source memory is unchanged. The isolated native comparison includes
6,000 records with arbitrary float bit patterns, signed fractions, NaNs,
infinities, integer bounds, state precedence and randomized padding.

Combined prior replacements plus report conversion preserve all 8,541 corner
frames, with 8,009 report calls (7,980 active, 29 state2). State0 is covered
synthetically here. Artifacts: `touch-corners-reference-report-20261107-01.json`
and matching verification. This is record conversion, not contact selection,
ID assignment, service routing, logging, or full report lifecycle reconstruction.

`touch_track_lifecycle.py` reconstructs three additional decisions with numeric
states retained instead of guessing complete vendor semantics. Status setting
honors the mode2/status2 guard, updates the byte streak counter and the
source-dependent statistics counter. Missed-contact closure handles bounds,
small-contact/noise/fast-motion grace, current-match/history exceptions, and
transitions through states3/4/5 with binary32 elapsed/radius updates. Irregular
input history increments or resets paired byte counters with wraparound.

Native whole-object comparisons pass for 12,000 closure cases (all nine
reconstructed branch reasons reached), 3,000 status updates, and 3,000 history
updates. The private adapter requires initialized shared tracker data and
configuration pointers; it does not replace singleton construction. The
portable decisions accept that configuration as arguments. Matching, track
initialization, prediction/filtering, and the full reporting state machine
remain stock.

Combined report/lifecycle substitution (alongside all prior active replacements)
preserves all **14,062 complete frames**: corners 8,541, palm-three 5,521.
Report conversion executes 18,158 times: 18,092 active and 66 state2; state0
remains synthetic-only. Closure decisions execute 93 times: 66 ordinary closes,
2 state-one closes, 14 matched-contact grace decisions and 11 small-contact
grace decisions. Other closure reasons remain synthetic-only. There are 119
external status-hook calls and 14,062 irregular-history calls. Closure invokes
the independent status helper directly, so external status-hook counts exclude
those nested updates. History call counts do not establish increment/reset
branch coverage. Internal memory equivalence is established only by isolated
oracle tests, not inferred from identical report output.

Artifacts: `touch-{corners,palm-three}-reference-lifecycle-20261107-01.json`
and corresponding `reference-lifecycle-verification` reports. Tests:
`touch-lifecycle-tests-20261107-01.log` records **69 passing focused touch tests**
with the private oracle enabled. Ruff F passes on all new/modified Python files.
All jobs finished; Android remains unchanged.

### Held-out taps and alternating lifts (2026-11-07)

The prospective 150-second lifecycle recording is complete. User reports normal
behavior with no contacts outside the requested parameters. Audit finds 60
complete spans, at most two simultaneous fingers, no initial contact, no
framing errors and no SYN_DROPPED. Phone boot, touch service and configuration
remain unchanged. No data was excluded; exact physical gesture timing is not
independently verified.

Native replay matches all 4,822 Android XY and 6,472 full-geometry state changes
(excluding identity, timing and adjacent duplicates). All **7,383 full replay
frame objects** match with the combined independent replacements. Lifecycle:
112 closure decisions (84 ordinary closes, 3 state-one closes, 25 matched-contact
grace), 117 external status calls, 7,383 history calls. Report conversion:
10,242 calls (10,158 active, 84 state2). No additional closure branch coverage
or state0 real-recording coverage is claimed.

Combined report/lifecycle coverage is now **21,445 complete frames across three
recordings**. Artifacts in `artifacts/touch-re-work/`:
`touch-lifecycle-{native,complete-states,reference,reference-verification}-20261107-01.json`,
plus framing/contact-audit reports and
`touch-config-before-lifecycle-20261107-01.json`. Capture provenance and feedback
are in `android-touchscreen-stack.md`. All jobs finished; no live software
changes and no repeat needed. Next offline work: matching, prediction/filtering,
and remaining report orchestration. These results do not establish a complete
independent touch driver.


## Track smoothing and filter selection (2026-11-07/08)

Continued offline after successful held-out lift/re-contact validation.
`touch_track_filters.py` reconstructs four boundaries:

- Blob-size smoothing uses inclusive uint16 bounding extents, including the
  observed wrap at 65,536, a valid-byte gate, and binary32 arithmetic.
- Coordinate IIR is active only for enable byte exactly one. The old-position
  product rounds to binary32, while the complement/new-position product and
  addition use binary64 before the final binary32 conversion. The result updates
  both filtered output and retained history; bypass copies input bytes exactly.
- Movement bounds choose the incoming coordinate on equality, preserving the
  observed signed-zero selection behavior.
- Distance history uses two staggered maxima and a wrapping byte counter.
  The half-period is cached once, while the full period is read each call.
  The private single-threaded adapter reproduces that initialization; it is
  not a concurrent C++ guard implementation.

There are 4,000 whole-object comparisons per routine. IIR/distance tests retain
state between steps and include configuration changes after half-period caching,
wraparound, bypass, unusual periods and finite out-of-range smoothing weights.
This establishes the tested finite arithmetic domain, not arbitrary exceptional
floating-point payload or status-flag equivalence.

`touch_track_filter_selection.py` reconstructs separation-state hysteresis
and IIR coefficient selection. Separation states1/3 require a configurable
number of opposing observations before switching; agreeing observations clear
the counter, and other numeric states remain untouched. The counter wraps as
a byte. IIR selection checks per-axis motion, noise and separation state,
resets the configured coefficient when enabled, and otherwise decays an active
coefficient until it is no longer positive. Disabling does not reset the stored
coefficient. Both routines pass 6,000 whole-object native comparisons with
retained state over multi-call sequences.

Initial named-leaf replays (`reference-filters-20261107-01` and
`reference-filter-selection-20261108-01`) have zero calls to these replacements.
Their unchanged outputs therefore do not establish real-input filter coverage.
Assembly shows all six blocks copied into `TrackedFinger::AddFingerToTrack`.
The adapters now additionally substitute those active interior blocks:
blob `0x5c74dc..0x5c7564`, rectangle `0x5c7564..0x5c75c0`, distance
`0x5c763c..0x5c76cc`, separation `0x5c76cc..0x5c7778`, parameters
`0x5c77ac..0x5c7848`, IIR `0x5c7d1c..0x5c7d64` (end addresses exclusive).

Tests compare each interior block's whole-object/global output to the portable
calculation, in addition to the original leaf tests: 16,000 filter and 12,000
selection comparisons at each boundary. Interior adapters restore live-through
register values needed by subsequent instructions; tests explicitly check the
rectangle status/zero registers, separation status and IIR output register.
The distance block also resets the adjacent missed/elapsed fields as the native
inlined block does. During test preparation, the distance block fixture was
corrected to supply its incoming page-base register; this is required input
at that interior boundary, not a production filter change.

Active-block corner and lifecycle replays preserve all **15,924 complete
frames** (8,541 + 7,383). Each of the six new blocks executes 7,980 and 10,102
times respectively; original named-leaf entries remain unused. Blob-size valid
gates are active throughout. Coordinate IIR stays bypassed, separation never
transitions to state3, and IIR parameters never enable smoothing in these two
recordings. Do not claim real-data coverage for their active smoothing branch.
The loaded replay configuration enables IIR and blob smoothing; lack of IIR
activation is not a disabled configuration switch. Private configuration probe:
`track-filter-config-20261108-01.txt`.

Artifacts: `touch-{corners,lifecycle}-reference-inline-filters-20261108-01.json`
and matching verification files. The expanded full suite passes **74 tests**
with private oracle enabled (`touch-inline-filters-tests-20261108-01.log`);
Ruff F passes. Palm-three active-block replay also preserves all 5,521 frames.
Each new block executes 10,084 times there, with **1,098 active IIR calls**,
22 separation transitions (918 outputs in state3) and 22 IIR enable transitions.
Thus actual smoothing and separation transitions now have recorded coverage;
the earlier corner/lifecycle runs cover bypass behavior.

Combined coverage: **21,445 complete frames across three recordings**, with
28,166 calls to each of the six active interior blocks. Palm-three artifacts:
`touch-palm-three-reference-inline-filters-20261108-01.json` and matching
verification. All replay/test/export jobs finished. No new physical test was
needed to obtain this recorded active-branch coverage. These additions do not replace matching, Kalman prediction,
velocity estimation, jitter restriction, or the whole tracker. No new device
capture or Android software modification has been performed.


### Held-out filter-motion validation (2026-11-08)

The prospective 150-second slow/fast-drag and nearby-two-finger capture is
complete. User reports normal behavior with no accidental touches noticed.
Audit finds ten complete spans, at most two simultaneous contacts, zero initial
contacts, zero framing errors and zero SYN_DROPPED. No frames were excluded.
Physical gesture timing and location remain unverified ground truth.

Native replay matches 11,593 Android XY and 11,841 complete-geometry state
changes, excluding identity, timing and adjacent duplicates. All **11,978 full
replay frame objects** are identical with the combined independent replacements.
Each of the six active filter/selection blocks executes 17,763 times, including
904 active IIR calls, 15 separation transitions (796 state3 outputs), and 15
IIR enable transitions. This provides prospective active smoothing coverage
outside the earlier palm-guided recording; internal state is not a physical
finger/palm classification by itself.

Combined active-filter coverage now totals **33,423 complete frames across four
recordings**, 45,929 calls to each new block, 2,002 active IIR calls and 37
separation transitions. Artifacts under `artifacts/touch-re-work/`:
`touch-filter-motion-{native,complete-states,reference,reference-verification}-20261108-01.json`,
framing/contact-audit reports and
`touch-config-before-filter-motion-20261108-01.json`. See
`android-touchscreen-stack.md` for capture provenance and subjective feedback.
All jobs finished; Android unchanged. No repeat needed. Next offline work:
matching limits, velocity/prediction and jitter restriction. This remains an
incremental stock-pipeline substitution, not a complete independent touch driver.


## Matching radius and jitter restriction (2026-11-08)

`touch_match_limit.py` reconstructs the matching-radius update, not contact
assignment. It selects among four distance-table entries or a fallback, then
applies error, separation, new-track/stationary, speed and noise allowances with
binary32 rounding at each arithmetic step. Edge-history allowance updates its
byte counter under the observed mode/boundary rules. Upper clipping precedes
the conditional lower limit; the lower-limit duration addition wraps as a byte.
Caller-supplied tuning remains required.

The private oracle passes 10,000 whole-object comparisons spanning all five
bucket choices, each allowance, minimum/maximum branches, exact distance-table
thresholds, panel boundaries and byte-duration wraparound. Tests retain object
state between steps, including the edge counter, and use finite float inputs.

`touch_jitter.py` reconstructs the numeric-state jitter machine: initial waiting,
stationary restriction, moving and settling states, saved anchor, per-direction
movement flags and wrapping counters. The private adapter begins after the stock
`GetRegionIdx` call and uses its selected region plus source/alternate-panel
flags to choose the configuration table. Region routing and surrounding native
function entry/exit remain stock. Unsupported region values fail closed.

Twelve thousand partial-native whole-object sequence comparisons pass, covering
both region indices, source/config branches and transitions 0→1, 0→2, 1→2,
2→3, 3→1 and 3→2. Tests include retained history, initial-age wrap, movement-age
wrap and finite threshold/movement combinations. These are interior-block tests,
not proof of complete tracking or exceptional floating-point behavior.

Matching-limit substitution preserves all **20,519 complete frames** across
corners (8,541) and filter-motion (11,978), with 25,743 calls. Corner coverage
includes edge allowance, error/speed allowance and the conditional minimum.
Motion adds distance buckets1/2, separation allowance and maximum clipping.
Buckets3/fallback and noise-dependent allowances still have synthetic-only
coverage in these recordings. No claims of new physical accuracy follow from
matching-radius counter changes.

Combined jitter substitution also preserves all 8,541 corner frames, with 7,941
jitter calls, 3,188 state transitions and 7,410 output-position changes. All
numeric output states0/1/2/3 occur. Alternate configuration table selection
is zero in this recording. Filter-motion also preserves all 11,978 frames,
with 17,748 jitter calls, 7,625 transitions and 16,979 output-position changes.
All four numeric states occur there too; alternate selection is again zero.

Combined matching/jitter coverage: **20,519 complete frames**, 25,743 matching
updates and 25,689 jitter calls, including 10,813 state transitions. This is
recorded-output equality, not proof of all internal memory or a complete tracker.
Alternate-table cases remain synthetic-only; region routing remains stock.
All **76 focused touch tests pass** with the private oracle enabled, and Ruff F
passes on the new/modified Python files. Test log:
`touch-match-jitter-tests-20261108-01.log`.

Artifacts: `touch-{corners,filter-motion}-reference-{match-limit,jitter}-20261108-01.json`
and matching verification reports. All jobs finished.
No new capture or live Android software change has been performed.


### Held-out stationary holds and tiny motion (2026-11-08)

The prospective 150-second recording is complete. User reports normal behavior
and no accidental contacts or canvas adjustments. Eight complete single-finger
spans, no initial or overlapping contacts, zero framing errors/SYN_DROPPED.
Physical timing/displacement are not measured; no data excluded.

Native replay matches 4,727 Android XY and 9,025 full-geometry contact-set
changes, excluding identity, timing and adjacent duplicates. All **10,232 full
replay frame objects** are identical with the combined independent replacements.
Jitter: 10,084 calls, 1,281 transitions, 4,978 output-position changes. Numeric
states0/1/2/3 occur 64/5,116/605/4,299 times. No alternate-table selection.
Matching: 10,095 calls, all bucket0, including 23 minimum applications, 9 edge
allowances and one speed allowance. IIR remains bypassed and separation does
not transition. This adds stationary/small-motion sequence coverage, without
establishing any previously synthetic-only branch or physical accuracy claim.

Combined matching/jitter coverage: **30,751 full frames across three recordings**,
35,838 matching updates, 35,773 jitter calls and 12,094 transitions. Artifacts:
`touch-jitter-holds-{native,complete-states,reference,reference-verification}-20261108-01.json`
under `artifacts/touch-re-work/`, plus framing/contact-audit reports and
`touch-config-before-jitter-holds-20261108-01.json`. See
`android-touchscreen-stack.md` for provenance and subjective feedback.
All jobs finished; Android unchanged. No repeat needed. Next offline work:
velocity/prediction and contact assignment; the driver is still incomplete.


### Motion, prediction error and reported position (2026-11-08)

`touch_velocity.py` reconstructs the motion distance, prediction-error history,
speed and reported-position update. `reference_touch_velocity_hook.py` bridges
the pinned private layout; `--reference-velocity` enables all three named
helpers and the active inline error/speed block in `AddFingerToTrack`.

Distance uses the stock single-refinement inverse-square-root approximation,
not mathematical square root. Every subtraction, multiplication, addition and
division rounds at the observed binary32 boundary. Status1 preserves the
incoming error (zero in the inline block); other statuses recompute it against
the predicted coordinate. Status3 adds retained missed-frame elapsed time to
the speed denominator. Initial reported updates use distance thresholds,
edge/previous-source scaling and a nonzero noise override, then copy the current
position to reported/predicted history and wrap the byte age. Later updates
apply caller-provided position/velocity gains; status3 bypasses position filtering
only when both absolute velocity components meet the threshold. Coordinates
clip independently to bounds and age increments only below254. Initial updates
do not apply that clipping. Numeric statuses are not a complete lifecycle model.

The replacement restores live error/distance registers and the address needed
by the following inline distance-bucket block. Whole-object oracle tests cover
4,000 named error, 4,000 named speed, 4,000 inline cases and 10,000 stateful
reported updates. Separate arithmetic checks compare 6,000 roots (including
positive subnormals and zero) and 6,000 two-axis distances. All 34,000 comparisons
pass. Test domain: finite coordinates/gains, bounded arithmetic and positive
elapsed intervals. Floating-point exception flags and NaN payload behavior are
not claimed. The shared touch singleton must already be initialized.

An initial test found an incorrect prediction-config global in the private
adapter; the symbol-confirmed address is `0xd2e3f8`. It was corrected before
replay validation. Passing focused test log: `touch-velocity-unit-20261108-02.log`.
Kalman gain calculation, forward/backward prediction and contact assignment
remain stock. Exported private evidence is under `tracker-velocity-20261108/`
and `tracker-velocity-assembly-20261108.txt`; none is portable tuning data.

All 79 focused touch tests pass with the private oracle enabled; Ruff F passes
on the five new/modified Python files. Full-suite log:
`touch-velocity-tests-20261108-01.log`.

With every earlier active replacement enabled, all **30,751 complete replay
frame objects across three recordings match exactly**, including order, IDs,
states, coordinates, geometry and timestamps. Provenance hashes agree for the
private library, capture and HID descriptor in every comparison.

| Recording | Exact frames | Inline motion + reported calls (each) | Status1 / 2 / 3 |
| --- | ---: | ---: | --- |
| corners | 8,541 | 7,980 | 39 / 7,899 / 42 |
| filter-motion | 11,978 | 17,763 | 15 / 17,738 / 10 |
| stationary holds | 10,232 | 10,095 | 11 / 10,079 / 5 |

Totals: 35,838 active inline motion calls and 35,838 reported updates. The named
error/speed leaf hooks have zero calls in these recordings; actual replacement
coverage comes from the inline block, not the named helpers. Reported branches:
63 initial-stationary, 2 initial-moving, 35,773 filtered, 15 edge/source threshold
applications, 161 lower clips and 113 upper clips. Direct status3 position
bypass and noise override remain synthetic-only. This is recorded-output
agreement, not proof of all runtime memory or physical motion accuracy.

Artifacts: `touch-{corners,filter-motion,jitter-holds}-reference-velocity-20261108-01.json`
and matching `reference-velocity-verification-20261108-01.json` files under
`artifacts/touch-re-work/`. All jobs finished. Android unchanged; no capture
performed in this implementation turn.

A prospective 150-second diagonal-motion recording was requested before
changing these replacements further; the user subsequently said ready and
the recording completed (validation below). Four guided sections:
left slow diagonal zigzags with brief pauses; left quicker curves/reversals;
then the same on the right. Use one fingertip, stay inside the drawing canvas,
keep the pen/palm clear, and include deliberate lifts/recontacts. Physical speed
will not be measured; this adds held-out two-axis motion sequences, not guaranteed
coverage of the synthetic-only branches. Recording began only after the user said ready. Framing/contact-span audits
and native/combined replacement comparisons are complete below; subjective
feedback is recorded below, completing the prospective test.
Private exports for the next offline stage are already available in
`tracker-prediction-next-20261108/`; they are not implemented replacements.


### Held-out diagonal motion (2026-11-08)

The prospective 150-second guided capture is complete, with zero framing errors
or SYN_DROPPED, 28 complete single-contact spans and no overlapping contacts.
User answered “all good” to the normal-behavior and accidental-contact/canvas-adjustment question: normal behavior, with no accidental contacts or canvas adjustments reported. Native replay matches 10,941 Android XY and
11,108 full-geometry contact-set changes, excluding identity/timing, within-set
ordering and adjacent duplicates. The combined replacements preserve all
**11,489 full replay frame objects exactly**. No code or tuning was changed
between the saved-recording validation and this prospective recording.

Motion and reported-update replacements each execute 11,095 times. Reported
statuses 1/2/3 occur 31/11059/5 times; branches are 30 initial-stationary,
1 initial-moving, 11064 filtered, 5 edge/source threshold applications and 23 lower
clips. Direct status3 bypass and noise override remain synthetic-only.
Matching executes 11,095 times: buckets 0/1/2=10547/460/88, error allowance 205,
speed 155, minimum 244, edge 9. Jitter executes 11,064 times with 1,222 transitions
and 10,900 position changes; states 0/1/2/3=103/58/9891/1012. No alternate table.
Active smoothing is bypassed and separation does not transition. Report
conversion executes 11,120 times, including 28 state 2 records.

Combined motion-stage coverage is now **42,240 full frames across four
recordings**, with 46,933 inline motion calls and46,933 reported updates. Matching
has the same frame/call coverage; jitter has 46,837 calls and 13,316 transitions.
This adds held-out two-axis motion sequences without establishing previously
synthetic-only branches or measured physical accuracy.

Artifacts: `touch-diagonal-motion-{native,complete-states,reference,reference-verification}-20261108-01.json`
under `artifacts/touch-re-work/`, with framing/contact audits and
`touch-config-before-diagonal-motion-20261108-01.json`. All jobs finished;
Android unchanged. See `android-touchscreen-stack.md` for exact capture
provenance and protocol. User feedback is recorded; the prospective test is complete. No repeat needed. Next offline work is Kalman gains and prediction, followed by contact assignment.


### Per-axis Kalman covariance and gain updates (2026-11-08)

`touch_kalman.py` independently computes the predicted covariance, position and
velocity gains, and posterior covariance for each axis. It also reconstructs
the velocity-history bucket and velocity/SNR table selection. The private
`reference_touch_kalman_hook.py` bridges the pinned layout; `--reference-kalman`
enables all three named leaves in combined replay. Configuration/noise tables
remain caller supplied; no private tuning values are embedded in portable code.

Arithmetic follows the observed binary32 instruction order, including unsigned
32-bit process variance conversion, separate off-diagonal covariance terms,
non-fused multiply/add operations, gain division and posterior subtraction.
Source1 selects the dedicated measurement variance; other sources select the
per-axis/SNR entry, raised to the separation floor when numeric separation3
requires it. Velocity and SNR thresholds are inclusive; both indexes fall back
to9, and nonzero sources always select SNR index9. The velocity bucket wraps
its byte counter and retains staggered maxima. Its local statics cache both the
initial configuration pointer and half-period, while the full period is read
from that cached pointer on each call. This differs from merely reading the
current configuration pointer every time. Guard handling models the existing
single-threaded oracle, not concurrent C++ initialization.

Oracle validation: 12,000 stateful whole-object axis updates, both axes and all
three measurement-variance branches; 6,000 index cases including exact threshold
equality/fallback and all ten indexes; 6,000 retained-state bucket cases,
including pointer changes, period changes, byte wrap and whole static-storage
comparison. All **24,000 comparisons pass**. Domain: finite bounded arithmetic
and nonzero innovation denominator; nonphysical synthetic covariance histories
are also tested. No NaN payload/exception-flag or physical filter-stability claim.
An initial overly restrictive positive-denominator check was relaxed to nonzero,
matching finite native arithmetic for nonsymmetric synthetic histories.
Passing test log: `touch-kalman-unit-20261108-02.log`.

All **82 focused touch tests pass** with the private oracle enabled, and Ruff F
passes on the five new/modified Python files. Full-suite log:
`touch-kalman-tests-20261108-01.log`.

Combined replacements preserve **23,467 complete replay frame objects across
two recordings**, including order, IDs, states, geometry and timestamps. Each
verification checks matching capture/library/descriptor provenance.

| Recording | Exact frames | Bucket/index calls (each) | Axis calls | Separation-floor calls |
| --- | ---: | ---: | ---: | ---: |
| diagonal-motion | 11,489 | 11,095 | 22,190 | 0 |
| filter-motion | 11,978 | 17,763 | 35,526 | 1,592 |

Totals: 28,858 velocity-bucket updates, 28,858 index selections, 57,716 axis
updates (28,858 on each axis), 56,124 direct table selections and 1,592
separation-floor applications. Both recordings exercise velocity indexes0–6
and SNR index0. Velocity indexes7–9, SNR indexes1–9 and source1 variance remain
synthetic-only. These are active named-leaf calls, not zero-hit substitution.
Exact recorded outputs do not prove every internal runtime state or physical
filter accuracy/stability.

Artifacts: `touch-{diagonal-motion,filter-motion}-reference-kalman-20261108-01.json`
and corresponding `reference-kalman-verification-20261108-01.json` reports under
`artifacts/touch-re-work/`. All jobs finished. Covariance initialization,
regional SNR acquisition, Kalman orchestration, forward/backward prediction and
contact assignment remain stock. This is not a complete independent tracker.
Private decompiler evidence is under `tracker-prediction-next-20261108/`, with
instruction evidence in `tracker-kalman-assembly-20261108.txt`. Android remains
unchanged; no new capture in this implementation turn.

Next requires user participation: a prospective 150-second two-finger recording
with changes in speed and spacing on each panel. Four guided sections: left
parallel diagonal movement at slow/quicker speeds; left one finger held while
the other approaches and moves away without touching it; repeat on the right.
Keep both fingers inside the OneNote canvas, pen/palm clear, and include
intentional lifts/recontacts. No claim that this guarantees additional branch
coverage. The user subsequently said ready and the recording completed; validation is
recorded below. No implementation changes were made before this capture.


### Held-out Kalman paired motion (2026-11-08)

The prospective 150-second two-finger capture is complete. User reports “both
good”: normal behavior and no accidental contacts/canvas adjustments reported.
Zero framing errors/SYN_DROPPED; 29 complete nonempty spans, no initial contacts.
Stock evdev briefly reports three contacts for 18 syncs (190.138 ms) despite the
two-finger protocol. Its physical cause is undetermined; all events are retained.
See `android-touchscreen-stack.md` for exact provenance and transient details.
Native replay matches 10,988 Android XY and 11,291 full-geometry contact-set
changes, excluding identity/timing, within-set ordering and adjacent duplicate
states. All **11,735 complete replay frame objects match exactly** with the
combined replacements, including the transient's IDs, lifecycle, geometry and
timestamps. No implementation or tuning changed for this prospective test.

Kalman: 22,374 bucket calls, 22,374 index selections and 44,748 axis updates,
22,374 per axis. Measurement selection uses the table 44,416 times and separation
floor 332 times. Velocity indexes 0–4 and SNR index 0 occur. Combined Kalman-stage
coverage is **35,202 full frames across three recordings**, with 51,232 bucket
and index calls each, 102,464 axis updates and 1,924 separation-floor applications.
Higher velocity indexes 7–9, SNR indexes 1–9 and source 1 variance remain
synthetic-only; indexes 5–6 were already covered by earlier saved recordings.

Motion/reported updates each execute 22,374 times. Reported statuses 1/2/3 occur
62/22265/47 times, including **two direct-position updates**: this branch now
has real-recording coverage, beyond its earlier synthetic-only tests. Do not
attribute those two calls to the transient third contact without a causal trace.
Other reported branches: 62 initial-stationary, 22310 filtered, 1 edge/source and
11 upper clips. Matching has 22,374 calls, including 166 separation allowances.
Jitter has 22,312 calls, 5,726 transitions and 21,030 position changes, with no
alternate table. IIR smoothing is active 505 times; separation transitions 48
times, and IIR selection transitions 36 times. Report conversion has 22,562 calls,
including 60 state 2 records. Internal stage counts are not physical touch counts.

Artifacts: `touch-kalman-pair-{native,complete-states,reference,reference-verification}-20261108-01.json`,
framing/contact audits and `touch-config-before-kalman-pair-20261108-01.json`
under `artifacts/touch-re-work/`. All jobs finished and subjective feedback is
recorded. Android unchanged; no repeat needed. Next offline work is covariance
initialization and prediction, followed by contact assignment.


### Covariance setup and forward edge candidate (2026-11-08)

`touch_kalman_setup.py` replaces covariance initialization and regional SNR
selection through two interior hooks in stock `KalmanUpdate`. Both skip/native
paths preserve the live registers used by the following code. The existing
independent bucket/index/axis leaves still execute normally and retain their
own counters; stock orchestration and storage/call instructions remain.

Covariance seeding runs unless the initialized byte equals 1 exactly. It uses
the selected unsigned 32-bit process variance and frame interval to produce identical
2x2 matrices for both axes, rounding each operation to binary32, then sets the
byte to 1. SNR source 1 reads the dedicated configuration entry. Other sources
select a regional row: modes 0/2 walk the supplied Y thresholds using strict
`y > threshold` and fall back to the last row (row 0 for counts 0/1); other modes
round the grid Y via binary32 `+0.5` then truncation and read the byte row map.
The private adapter bounds row-map indexing to its supplied 256-byte domain;
negative/out-of-domain indexes fail closed. The native malformed-input behavior
outside this domain is not emulated.

`touch_forward_prediction.py` replaces only the forward edge decision and its
candidate-coordinate writes. Source 1 scales the border margin by 3 and movement
threshold by 0.25. A near-edge/current-position gate and an eight-unit movement
rectangle gate precede boundary intersection tests. Numeric status 3 allows two
units beyond the bounds before the unconditional overshoot path. Horizontal
candidates check the resulting Y range; vertical candidates follow native
acceptance without adding an X clamp. Rejected paths may still write a candidate;
those writes are preserved rather than treating a false return as no side effect.
Backward prediction/history and candidate application remain stock.

Validation: 6,000 covariance initialization/bypass cases comparing the whole
object and live W1 register; 10,000 regional SNR cases comparing the whole object
and live W8 across all three routing paths, counts 0/1/255, equality and half-step
boundaries; 14,000 forward cases comparing the boolean, entire output buffer and
unchanged tracked object, with all four edges, early rejection and rejected-path
writes. All **30,000 oracle cases pass**. Domain is finite bounded arithmetic,
separate nonaliasing output storage, and the supplied region-map bounds; no NaN
payload/exception-flag or physical prediction-accuracy claim.

Passing focused logs: `touch-kalman-setup-unit-20261108-01.log` and
`touch-forward-unit-20261108-01.log`. Private instruction evidence:
`tracker-kalman-init-assembly-20261108.txt`, `tracker-forward-assembly-20261108.txt`,
and `tracker-forward-20261108/` decompiler export. Replay flags:
`--reference-kalman-setup --reference-forward-prediction` in addition to the
previous combined replacements. All **85 focused touch tests pass** with the
private oracle enabled; Ruff F passes on the eight new/modified Python files.
Full-suite log: `touch-forward-setup-tests-20261108-01.log`.

Combined replacements preserve **20,276 complete replay frames across two
recordings**, including all IDs, ordering, states, coordinates, geometry and
timestamps. Capture/library/descriptor provenance agrees in each verification.

| Recording | Exact frames | SNR/init-block calls (each) | Initialized | Forward calls | Accepted |
| --- | ---: | ---: | ---: | ---: | ---: |
| corners | 8,541 | 7,980 | 29 | 74 | 1 |
| Kalman paired motion | 11,735 | 22,374 | 60 | 160 | 0 |

Totals: 30,354 regional SNR selections and initialization-block visits,
89 covariance initializations, 234 forward decisions with one acceptance.
All SNR selections use row-map routing, covering rows 0–11. Forward branches:
224 interior-gate rejections, 7 small-history rejections, 2 later rejections
and 1 accepted left-edge candidate. Source 1 and threshold-based SNR routing,
and right/top/bottom candidate paths remain synthetic-only. Full-frame equality
includes the paired recording's previously documented third-contact transient;
its physical cause remains undetermined. No physical prediction-accuracy claim.

Artifacts: `touch-{corners,kalman-pair}-reference-forward-20261108-01.json` and
corresponding `reference-forward-verification-20261108-01.json` reports under
`artifacts/touch-re-work/`. All jobs finished. No live device change or new capture
in this implementation turn. Stock still orchestrates the leaf calls and applies
forward candidates; backward history/prediction and contact assignment remain
stock. This is not a complete independent tracker.

Next requires user participation: a prospective 150-second single-finger
edge-approach-and-lift recording. Four guided sections: left straight approaches
toward accessible canvas edges with slow/quicker strokes and lifts just before
the edge; left diagonal approaches toward accessible corners; repeat on right.
Stay inside the drawing canvas and avoid toolbars/navigation gestures; do not
require an inaccessible physical edge. Keep pen/palm clear. This may add boundary
prediction sequences but does not guarantee the remaining synthetic-only paths.
The user subsequently said ready and the recording completed; validation is
recorded below. No implementation changes were made for this capture.


### Held-out forward edge approaches (2026-11-08)

The prospective 150-second capture is complete. User reports normal behavior
plus a brief left-inner-edge contact while moving toward the right inner edge;
exact timing is unspecified. All events are retained. No navigation gesture or
canvas adjustment was reported. Zero framing errors/SYN_DROPPED, 56 complete
single-contact spans, no initial contacts or overlapping contacts. Native replay
matches 7,968 Android XY and 8,361 geometry contact-set changes (excluding IDs,
timing, within-set ordering and adjacent duplicates). All **9,169 complete
replay frame objects match exactly** with every active replacement. No code or
tuning changes were made for this prospective recording.

Setup: 8,323 SNR/init-block visits, row-map rows 0–11, 56 initializations. Forward:
67 calls, 52 interior rejections, 6 small-history rejections, 8 later rejections,
and **one accepted right-edge candidate**. Right-edge acceptance is now covered
by a real recording, in addition to the prior left-edge acceptance. Top/bottom
paths remain synthetic-only, as do source 1 and threshold-based SNR routing.
Internal edge labels do not independently identify the physical panel/edge.

Kalman has 16,646 axis calls, all table variance, velocity indexes 0–5 and SNR 0.
Motion/reported updates each execute 8,323 times, statuses 1/2/3=58/8260/5,
with 86 lower and 71 upper clips. Matching has 8,323 calls over buckets 0/1/2.
Jitter has 8,265 calls, 1,800 transitions and 7,907 position changes with no
alternate table. IIR is bypassed and separation does not transition. Report
conversion has 8,385 calls, including 56 state 2 records.

Combined setup/forward coverage: **29,445 full frames across three recordings**,
38,677 setup visits, 145 covariance initializations, 301 forward decisions,
two acceptances (left/right). This demonstrates recorded-output agreement,
not complete internal-state equivalence or measured physical prediction accuracy.
All events, including the brief contact reported by the user, remain included;
its exact frame location is not inferred.

Artifacts: `touch-forward-edges-{native,complete-states,reference,reference-verification}-20261108-01.json`,
framing/contact audits and `touch-config-before-forward-edges-20261108-01.json`
under `artifacts/touch-re-work/`. All jobs finished and user feedback recorded;
no repeat needed. Android unchanged. See `android-touchscreen-stack.md` for
provenance, protocol and verbatim feedback. Next offline work is forward-candidate
application and backward prediction/history; contact assignment remains stock.


### Prediction application and backward history (2026-11-08)

`touch_prediction_apply.py` and its memory adapter reconstruct the behavioral
blocks of `FixForwardOrBackwardPosition` (`0x5caa9c`). Every invocation clears the
output flag and copies the current position to the output position. Status 2/3,
mode 1 and an unset blocking byte select backward history. Status 3/5 otherwise
selects forward evaluation or the held-position virtual-area check. Accepted
candidates replace both position pairs, set the held byte, and transition to
status 5 (through the existing independent status policy) with an output flag
only when the status changes. Rejected candidates preserve the stock pending
hold and virtual-area behavior. Virtual bounds use the existing independently
validated inclusive region test. Raw candidate copies preserve payload bits.

`touch_backward_prediction.py` and its adapter reconstruct the behavioral blocks
of `RunBackwardPrediction` (`0x5cad64`). Empty history sets mode 3. Nonempty
history XOR-toggles the phase byte; a previously nonzero phase in status 2 appends
the incoming output position before consuming the oldest history position.
Consumption changes the output pair, cursor and count; it does not change the
current pair. Draining history sets mode 3. Deque addressing uses 512 eight-byte
position pairs per block. Native deque capacity checks/growth, block deletion
and map maintenance remain explicitly in place, as do native prologues,
epilogues, logging and singleton initialization. The replacements do not fall
back to native behavioral decisions. These are bounded memory bridges, not a
standalone independent allocator or complete independent tracker.

Flags: `--reference-prediction-apply` and `--reference-backward-prediction`.
Replay and verification metadata record both replacements and their counters.
Synthetic validation compares the unmodified complete stock functions with
hooked functions, including the complete track object, output flag guard bytes,
deque map/block bytes and allocations: 12,000 application cases, 4,000 backward
cases and a 45-call sequence draining history. The latter tests cover empty,
append/pop, byte values 0/1/2/255, block boundaries, native capacity growth with
and without map spare capacity, reclamation, and arbitrary raw position bits.
Application tests cover every routing category, acceptance/rejection, status
transitions, pending holds and virtual-area holds. Allocation/free semantics
remain those of the bounded StockRuntime oracle (including its no-op free);
this does not test real allocator lifetime safety or malformed deque inputs.

Validation completed: **88/88 tests pass** (`touch-prediction-apply-tests-20261108-01.log`),
and Ruff F checks pass for the six new modules plus replay/verification tools.
With all earlier active replacements and both new flags enabled, all **29,445
complete frames across three recordings match stock exactly**, with matching
capture/library/descriptor provenance:

| Recording | Exact frames | Application calls | Forward evaluations | Accepted | Virtual checks |
| --- | ---: | ---: | ---: | ---: | ---: |
| corners | 8,541 | 8,090 | 74 | 1 | 27 |
| Kalman paired motion | 11,735 | 22,630 | 160 | 0 | 30 |
| forward edge approaches | 9,169 | 8,452 | 67 | 1 | 55 |

Totals: 39,172 application calls, 38,869 idle routes, 301 forward evaluations
(299 rejected, two accepted), two direct held-position virtual routes and
112 total virtual checks. Both acceptances occur with status already 5: no
recorded status transition, pending hold or virtual-area hold is exercised.
**Backward consumption is never called in these three recordings.** Its active
behavior is therefore synthetic-only; enabling its hook in an exact replay
must not be mistaken for real-path coverage. Application tests include integrated
backward calls, but those inputs are generated. History preparation, line/border
helpers, contact assignment and native allocation/orchestration remain stock.
All original events, including the documented paired third-contact transient
and brief left-inner-edge contact, are retained.

Artifacts: `touch-{corners,kalman-pair,forward-edges}-reference-prediction-apply-20261108-01.json`
and corresponding `reference-prediction-apply-verification-20261108-01.json`
reports under `artifacts/touch-re-work/`. No physical accuracy measurement or
complete independent tracker claim. All jobs finished; no device changes.

Next requires user participation: a prospective 150-second fresh-contact
recording, starting near accessible canvas edges and moving inward, with lifts
and re-touches. Four 30-second sections: left straight inward strokes with slow
and quicker starts; left diagonal inward strokes and lift/re-touch repetitions;
repeat on right, followed by a hands-off tail. Stay inside the canvas, avoid
navigation/toolbars, and keep palm/pen clear. The stock history preparation
routine uses startup position and border-direction gates; inward starts are a
useful targeted probe but do not guarantee backward-path coverage. Await ready
before recording. History preparation is the next offline reconstruction target.


### Held-out inward starts: backward consumption exercised (2026-11-08)

The user said ready and completed the prospective inward-start/lift/re-touch
recording described above. User reports normal behavior with no unintended
touches expected. All events retained: 76 complete single-contact spans,
no inherited/overlapping contacts, framing errors or SYN_DROPPED. Android output
matches 5,184 XY and 5,773 geometry contact-set changes under the documented
projection (excluding identity/timing). All **7,114 complete replay frame objects
match exactly** with every active replacement, with matching provenance. No
code or tuning changes were made after this recording.

Crucially, this adds real coverage of backward-history consumption: **69 calls**,
29 append-and-consume and 40 consume-only, with 20 history completions. Native
capacity growth, reclamation and initially empty histories are not exercised by
this recording; those remain synthetic-only. History preparation remains stock.
Application runs 6,078 times: 5,831 idle routes, 177 forward evaluations,
69 backward routes and one direct virtual route. One forward candidate is
accepted and 176 rejected; 75 virtual checks, no status change or virtual/pending
hold. Forward branches include one bottom acceptance (now recorded coverage),
one left branch visit, 154 interior and 21 small-history rejections and one
later rejection. Branch counts do not independently locate physical panel edges.
Top acceptance remains synthetic-only. Setup covers all row-map rows 0–11,
5,800 calls and 76 initializations.

Combined application-stage validation now preserves **36,559 exact full frames
across four recordings**, with 45,250 application calls and 69 backward calls.
The 88-test suite from the implementation turn remains applicable; no source
changes or redundant rerun were needed for this capture. This establishes
recorded-output agreement, not physical prediction accuracy or a fully
independent tracker. Native allocation/orchestration, history preparation and
contact assignment remain. Artifacts:
`touch-inward-starts-{native,complete-states,reference,reference-verification}-20261108-01.json`
under `artifacts/touch-re-work/`; see `android-touchscreen-stack.md` for raw hash,
preflight, timing, protocol and verbatim feedback. All jobs finished; no repeat
needed. Next offline target: history preparation and its line/border helpers.


### Backward-history preparation math and gates (2026-11-08)

`touch_backward_gates.py` reconstructs the border threshold and backward
movement-direction leaves (`0x5ca0a0`, `0x5ca194`). Threshold selection depends on
source, frame byte 3 and the track's special byte; irregular-event history or a
pending byte adds the configured allowance, and the movement-extra byte adds
the larger absolute axis displacement. The adapter reads the selected project
manager's previous irregular-event count through the verified TrackLib member
layout. Direction selection checks two successive displacements or the total
span, in stock priority order left/right/top/bottom (bits 1/4/2/8), preserving
exact comparisons and binary32 rounding. No embedded tuning values.

`touch_history_line.py` reconstructs both line-setup overloads (`0x69d520`,
`0x69d5b8`) and border/X/Y coordinate leaves (`0x69d62c`, `0x69d728`, `0x69d78c`).
Assembly confirms lower and upper clipping in both coordinate helpers; the
Ghidra output had omitted the lower clamp. Line setup retains the previous
vertical byte when its X-distance gate does not set it. The second line setup
inside history preparation reuses this object, so preserving that byte matters.
All arithmetic rounds at the observed binary32 boundaries without fused
multiply-add. The bridges preserve nonoverlapping input/output guard bytes.
Supported math domain: finite bounded inputs, nonzero division denominators in
coordinate helpers. NaN payloads, exception flags, malformed pointers, aliased
arguments and arbitrary overflow inputs are not claimed equivalent.

`touch_history_preparation.py` reconstructs startup routing, the initial border
mask, interpolation sample count and incremental point arithmetic. The private
adapter hooks behavioral blocks in `PrepareBackwardPrediction` (`0x5c89dc`) and
`LineHelper::AddPointsInRange` (`0x69d7fc`). Mode zero distinguishes exact-border
source-zero starts, threshold/mask initialization, and a seed position outside
the strict interior. Other modes evaluate direction. A nonzero mask selects
mode 2; no mask ends preparation with mode 3. Intermediate sample count uses
hardware-style binary32 square roots (unlike the earlier velocity helper's
approximate root), divides distance-to-border by recent-step distance, truncates
to a signed integer and caps positive interpolation at two points. Zero/zero
maps to the stock FCVTZS zero result; positive distance over zero maps to its
positive saturation. Sample values advance incrementally, rounding each add.

Flags: `--reference-backward-gates`, `--reference-history-line`,
`--reference-history-preparation`. Native routine setup, leaf-call sequencing,
direction-result transitions, deque seed/final-point copies, allocation and
queue lifetime management remain in place. Interpolation arithmetic and its
capacity decision are independent; actual growth and storage writes are native.
This is reconstruction of preparation decisions/math, not a standalone queue
implementation or fully independent tracker. Contact assignment remains stock.

Focused synthetic tests pass: 12,000 border thresholds and 12,000 direction
calls; 8,000 setup cases against both overloads (16,000 calls); 10,000 coordinate
cases against border/X/Y leaves (30,000 calls); 6,000 complete preparation calls
with independent helpers and 2,000 standalone interpolation calls. Complete
preparation/queue tests compare the whole object, map, block payloads and heap
allocations against unmodified stock, including forced growth. Every startup
route, all directions and interpolation counts -1/0/1/2 are covered. Interpolation
queue inputs additionally cover counts -1/0/1/2/3/10. Allocation lifetime safety
is not proven by StockRuntime, whose free remains a no-op. No device changes.

The full suite passes **93/93 tests**, logged in
`touch-history-preparation-tests-20261108-01.log`; Ruff F checks pass for all nine
new modules and the replay/verification tools. The inward-start recording alone
provides all four startup routes: 104 calls = 62 threshold, 28 direction,
11 direct seed and three exact-border finishes. Its direction results are
19 none, four left, one top, two right and two bottom. It has 11 line setups,
nine border-coordinate calls covering all four borders, and two interpolated
points from two calls. Interpolation-count decisions are -1 six times, 0 once
and 1 twice; the two-point cap remains synthetic-only. All 62 threshold reads
observe zero previous irregular events. The standalone X/Y coordinate entry
points are not called in this recording, though their math is used by the
independent border-coordinate helper and separately oracle-tested.

With every earlier active replacement plus the three new flags, all **28,018
complete replay frames across three recordings match stock exactly**. Provenance
(capture/library/descriptor hashes) also matches in every verification:

| Recording | Exact frames | Preparation calls | Threshold calls | Direction calls | Line setups / border calls |
| --- | ---: | ---: | ---: | ---: | ---: |
| inward starts | 7,114 | 104 | 62 | 28 | 11 / 9 |
| forward edge approaches | 9,169 | 58 | 56 | 2 | 0 / 0 |
| Kalman paired motion | 11,735 | 62 | 60 | 2 | 0 / 0 |

Totals: 224 preparation calls, 178 threshold calls (all irregular count zero),
32 direction calls, 11 direct seed routes, three direct finish routes. The
paired and edge recordings each have two direction calls returning none; they
do not build interpolated histories. The inward-start recording's 69 backward
consumption calls and 20 history completions remain exact with preparation
math replaced. All previously documented incidental/transient events remain
included. These are recorded-output checks, not complete internal-memory
comparisons or physical accuracy measurements.

Artifacts: `touch-{inward-starts,forward-edges,kalman-pair}-reference-history-preparation-20261108-01.json`
and corresponding `reference-history-preparation-verification-20261108-01.json`
reports under `artifacts/touch-re-work/`. Ghidra exports and assembly listings
are retained privately in the same directory. All jobs finished, no device
changes. Native preparation orchestration/storage and contact assignment remain.

Next requires user participation: a prospective 150-second recording with
short and longer inward strokes, slow starts followed by gentle acceleration,
and full lifts between strokes. Four 30-second sections: left straight starts,
left diagonal starts, right straight starts, right diagonal starts; hands-off
tail. Start near accessible canvas edges and remain inside the canvas; keep
palm/pen clear and avoid toolbars/navigation. This validates frozen preparation
math on a new recording and may add interpolation sequences; it does not
guarantee the two-point cap or nonzero irregular-event path. Await ready before
recording. No repeat of the already validated inward-start capture is required.


### Held-out short/long accelerating starts (2026-11-08)

Prospective capture completed with frozen preparation math/gates. User reports
“behaved normally” and confirmed “I started touching later” when asked about
the 39.5-second quiet opening. The first guided section is not counted as fully
covered. All recorded events and quiet time are retained: 55 complete
single-contact spans, no inherited/overlapping contacts, framing errors or
SYN_DROPPED. No repeat needed for this useful prospective regression.

Native replay matches 4,472 Android XY and 4,855 geometry contact-set changes
under the documented projection. All **5,809 complete replay frames match stock
exactly** with all active replacements and matching provenance. No implementation
or tuning changes were made. Preparation runs 74 times, covering all four startup
routes (42 threshold, 19 direction, nine finish, four seed). All threshold calls
read irregular count zero. Two nonzero directions are bottom, with two line
setups and two border-coordinate calls. Both interpolation-count decisions are
zero, so no intermediate points are added; the two-point cap remains
synthetic-only. Backward consumption runs 16 times: six append-and-consume,
ten consume-only and six completions, with no empty-entry/growth/reclamation.

Application runs 5,062 times with one accepted forward candidate, no status
transition and no pending/virtual hold. A top branch accepts, adding real
coverage of top-edge forward acceptance. Branch names refer to internal
coordinates, not independently established physical panel/edge locations.
Combined preparation-stage validation now preserves **33,827 complete frames
across four recordings**, with 298 preparation calls and 85 backward-consumption
calls. The implementation suite remains 93 passing tests; source is unchanged.
Native call sequencing, some track transitions and queue copies/storage, and
contact assignment still remain. This is not a complete independent tracker.

Artifacts: `touch-history-starts-{native,complete-states,reference,reference-verification}-20261108-01.json`
under `artifacts/touch-re-work/`; raw provenance, protocol, timing and verbatim
feedback are in `android-touchscreen-stack.md`. All jobs finished. Android
unchanged. Next offline work: remaining tracker state/queue updates and contact
assignment.


### History state/queue writes and assignment inputs (2026-11-08)

`reference_touch_history_queue_hook.py` replaces the remaining preparation
mode/phase transition after direction selection, direct seed writes, border and
previous/older coordinate queue writes, and interpolation payload writes/loop
continuation. Position pairs are copied as raw bits. It reuses the independent
512-entry block addressing from backward consumption. Native deque capacity
checks/growth and call sequencing remain; the count increment integrated into
the native next-capacity block after the older-position copy also remains.
Allocation/free behavior is not independently implemented. Its border-copy
bridge restores all live partial arithmetic so the hook works both with native
preparation math and with the prior math replacements.

Flag: `--reference-history-queue`. Whole-function oracle tests repeat 6,000
preparation and 2,000 interpolation cases twice: once with prior independent
math/gates/line helpers, once with native math. Both configurations match full
object/map/block/allocation memory, including forced growth and every queue-write
category. This is 16,000 additional whole-routine comparisons. The test harness
still uses bounded StockRuntime allocation and no-op free; it cannot prove real
allocator lifetime safety. No device code or settings changed.

`touch_assignment_cost.py` reconstructs Hungarian input quantization and square
cost initialization; `reference_touch_assignment_cost_hook.py` bridges the two
quantization blocks (`0x5be820`, `0x5be87c`) and the full cost initializer
(`0x5be8f4`). Track predictions and detected centers are converted by binary32
addition of 0.5, signed truncation/saturation, then storing the low 16 bits.
This is not generic round-to-nearest, particularly for negative values. Native
selection of source tracks/detections and getter calls remain in place.

The matrix dimension/stride is the maximum of the two counts. Real pairs use
unsigned 16-bit coordinates, signed differences, binary32 squares/sum, and
truncated binary32 square root. Squared distance above the supplied uint16
limit writes cost 100; padded rows/columns use 1000. The mark matrix is cleared.
A valid distance can also equal 100, so the adapter's rejected-cell counter
uses the actual distance gate rather than counting cost values. Input tuning
and buffer pointers remain caller-supplied. Hungarian solving, tie-breaking,
and applying assignments are still native; input reconstruction is not a
complete independent assignment implementation.

Flag: `--reference-assignment-cost`. Synthetic validation: 6,000 complete
cost initializations with 0–16 tracks/detections, unequal/empty dimensions,
limits 0/1/25/100/10000/65535, full uint16 coordinates and guard bytes; plus
6,000 quantization cases for each of the two blocks (12,000 block comparisons),
including negative/half-integer inputs and signed saturation. Tests compare
whole memory and live iteration indices. Finite nonaliasing inputs are covered;
NaN payload/exception behavior, malformed pointers and arbitrary native solver
sizes are not claimed. No vendor tuning values are embedded in the core.

Full validation: **99/99 tests pass** in
`touch-queue-assignment-tests-20261108-01.log`, and Ruff F checks pass for the
new/modified queue, assignment, replay and verification modules. With every
prior active replacement plus both new flags, **24,658 complete frames across
three recordings match stock exactly**, including IDs, order, states, coordinates,
geometry and timestamps, with matching capture/library/descriptor provenance.

| Recording | Exact frames | Cost initializations | Quantized track / detected positions | Padded cells | Distance-gated pairs |
| --- | ---: | ---: | ---: | ---: | ---: |
| inward starts | 7,114 | 7,105 | 0 / 0 | 148 | 0 |
| short/long history starts | 5,809 | 5,802 | 0 / 0 | 105 | 0 |
| Kalman paired motion | 11,735 | 16,494 | 9,518 / 9,540 | 359 | 5,672 |

Totals: 29,401 cost initializations, 612 padded cells and 5,672 distance-gated
pairs. Paired dimensions include 0×0, 0×1, 0×2, 1×0, 1×1, 1×2, 2×0, 2×1,
2×2, 2×3, 3×2 and 3×3. There are 15,811 paired 2×2 calls and 17 paired 3×3
calls. This shared initializer can run multiple times per replay frame; counts
are calls, not contact lifetimes. The two single-contact recordings do not call
the tracker-specific quantization blocks, but the paired recording does. All
original events, including its documented third-contact transient, are retained;
no physical cause is inferred from these aggregate counters.

Queue coverage across the three: 38 finished and 11 started direction
transitions, 15 direct seeds, 11 border writes, 11 older-position writes,
11 previous-position writes and two interpolated-point writes. The paired
recording only finishes two direction attempts; the actual queue insertion
coverage comes from the inward/history-start recordings. Native capacity growth
in preparation remains explicitly delegated and synthetic-tested, not measured
as a real allocator safety guarantee. Exact recorded outputs do not establish
all internal state equivalence or physical prediction accuracy.

Artifacts: `touch-{inward-starts,history-starts,kalman-pair}-reference-queue-assignment-20261108-01.json`
and corresponding `reference-queue-assignment-verification-20261108-01.json`
reports under `artifacts/touch-re-work/`. All jobs finished. No device changes.
The Hungarian solver/tie-breaking and application of its assignments remain
native; those are the next substantial offline targets.

Next requires user participation: a prospective 150-second two-finger recording.
Four 30-second sections: left panel, two fingers approaching and separating
while maintaining a small gap; left panel, hold one finger while lifting and
re-touching the other, then swap roles; repeat both sections on the right;
hands-off tail. Stay inside the canvas and keep palm/pen clear. This provides
new multi-contact cost/quantization cases without promising any specific tie or
matrix dimension. Await ready before recording. The validated late-start
history capture is retained and does not require a repeat.


### Assignment solver and saved-recording validation (2026-11-08)

Validation policy: use the existing recordings for continued reconstruction.
A new physical recording is only warranted by a specific unresolved coverage
gap that the saved dataset cannot address; prospective capture is not a routine
prerequisite after each implementation step. This supersedes the pending
prospective two-finger request above; no new capture is needed for this stage.

`touch_assignment_solver.py` independently implements the bounded Hungarian
solver, including stock traversal and tie order. It performs column reduction,
greedy row assignments, ordered alternating-tree expansion, slack/dual updates
and augmentation, then marks assignments and writes final reduced costs.
`reference_touch_assignment_solver_hook.py` replaces the complete
`Hungarian::RunHungarian` function at `0x5bea24`, preserving the complete
working-buffer contents, including unused trailing bytes and retained scratch
entries. Empty input preserves the stock no-work behavior. The memory adapter
supports a stride at least as large as the square working dimension; the
oracle tests use the stock initializer's square stride. Input grouping,
coordinate getters, assignment application and native pipeline orchestration
remain outside this replacement.

Flag: `--reference-assignment-solver`. Supported domain is nonaliasing valid
buffers, dimensions 0–32, and integer costs 0–1000, matching the independent
initializer's value range. Larger/malformed inputs fail explicitly rather than
silently delegating solving to native code. The 32-row bound also keeps potential
updates within the signed 16-bit domain used by stock. This is not a claim
about arbitrary Hungarian inputs or malformed native-buffer layouts.

Focused validation passes: 5,000 complete stock-function comparisons at sizes
0/1/2/3/4/8/12/16/17/24/32, with random costs, many equal-cost cases, uniform costs
and patterned ties. Tests compare the whole solver object, cost/mark matrices,
all eight work buffers and guard bytes, including byte-for-byte tie choices.
Sizes above 15 exercise stock's vectorized initialization/reset paths. A separate
480-matrix test at sizes 1–6 compares the result against exhaustive permutation
search and checks that assignments are permutations, providing an independent
optimality check instead of only reproducing stock behavior.

Full validation completed: **101/101 tests pass** in
`touch-assignment-solver-tests-20261108-01.log`; Ruff F checks pass for the new
solver, adapter and tests plus replay/verification tools. With every prior
active replacement and the new solver enabled, all **30,179 complete replay
frames across four saved recordings match stock exactly**, with matching
capture/library/descriptor provenance:

| Recording | Exact frames | Solver calls | Recorded sizes | Augmentations |
| --- | ---: | ---: | --- | ---: |
| inward starts | 7,114 | 7,105 | 0–1 | 0 |
| short/long history starts | 5,809 | 5,802 | 0–1 | 0 |
| Kalman paired motion | 11,735 | 16,494 | 0–3 | 31 |
| older palm/three-finger recording | 5,521 | 7,154 | 0–5 | 38 |

Totals: 36,555 solver calls and 69 augmentations. The older recording adds
3,854 size-3, 540 size-4 and 21 size-5 solver calls; these are internal matrix
sizes, not independently verified physical contact counts. It also exercises
asymmetric matrices through the prior cost initializer. Thus the saved dataset
already supplies nontrivial augmentation coverage and larger assignments;
no fresh capture is needed. Sizes 6–32 remain synthetic-only. The complete
frame comparisons preserve IDs, ordering, states, geometry and timestamps,
including all previously documented incidental/transient events and the
confirmed quiet opening of the late-start recording. No events were discarded.

Artifacts: `touch-{inward-starts,history-starts,kalman-pair,palm-three}-reference-assignment-solver-20261108-01.json`
and corresponding `reference-assignment-solver-verification-20261108-01.json`
reports under `artifacts/touch-re-work/`. Palm/three-finger baseline is
`touch-palm-three-envelopes-20261105-01.json`; its raw capture hash is
`01757e82893f5840c7813496ab9f2c39fba853899ddd11b3805e8715ff73962a`.
All jobs finished. No device connection, capture, restart or configuration
change was needed for this implementation turn. Native source grouping,
assignment application, allocation and surrounding pipeline orchestration
remain; this does not establish a complete independent tracker. Next offline
target is applying assignment results to track/group state, using saved traces.

### Detection assignment application (2026-11-08, offline implementation)

`touch_assignment_apply.py` reconstructs the detection-stage assignment policy:
scan only real detection columns for the first mark exactly equal to one;
choose the special distance threshold only for one row/one detection with both
mode bytes equal to one; square that threshold with float32 rounding; update
an existing track below it, or open a replacement and deactivate the old track
at or above it. Unassigned rows are deactivated, and assigned sentinel index
255 opens a new track. Distances use separately rounded float32 subtraction,
multiplication and addition. Supported arithmetic inputs are finite values
whose intermediate squares/sums remain representable as float32.

`reference_touch_assignment_apply_hook.py`, enabled by
`--reference-assignment-apply`, bridges initialization, row selection/routing,
and post-open deactivation within `TouchDetection::UpdateTrackListAccordingToHungarian`
(`0x5e58dc`). Native loop/call plumbing, singleton initialization, and the actual
`UpdateTrackData`/`OpenNewTrack` implementations remain. The bridge re-reads the
track index after the replacement callback before clearing its active byte,
preserving stock sequencing. It operates on valid nonaliasing buffers using
the pinned stock layouts, including padded mark-row strides. It does not yet
replace `SepFingerArray::ProcessHungarianResult` or the subsequent track-match
policy. This is a partial assignment-application replacement, not a complete
independent tracker.

Focused validation: 1,200 randomized whole-function comparisons against the
pristine library, with 0/1/2/4/8 rows and detection counts, padded strides,
nonbinary marks, missing/multiple assignments, sentinel indices, threshold
choices and active-byte writes. Ordered callback arguments and the entire
allocated object/configuration/index/matrix region match. These focused tests
stub the two action callbacks with deterministic state writes; full saved
replays separately validate integration with the actual native action bodies.

The callback-mutation variant also passes all 1,200 cases: open callbacks
change the current row's track-index byte, testing that subsequent deactivation
uses the updated index. This is recorded separately in
`touch-assignment-apply-callback-tests-20261108-01.log`. The initial complete
suite passed 102/102 tests (`touch-assignment-apply-tests-20261108-01.log`).

### Finger-group assignment routing (2026-11-08, offline implementation)

`reference_touch_group_assignment_hook.py` replaces the row scan and action
selection inside `SepFingerArray::ProcessHungarianResult` at `0x5c00b4`, using
the independent first-assignment selection helper. Rows scan the full solver
column count, with only a byte equal to one considered selected. Missing
assignments cause no action. An assigned padded track row opens a track;
an existing track row assigned to a padded detection column tries to close;
an existing row assigned to a real detection invokes the single-finger match
policy with source value 4. First-match ordering is retained even for synthetic
rows containing multiple marks. Valid padded square dimensions and valid
index buffers are required; a padded track row must refer to a real detection.

Flag: `--reference-group-assignment`. Singleton guards, row-loop plumbing,
report getters, distance calculation, and the actual match/open/close functions
remain native. In particular, this stage does not reconstruct the downstream
single-finger match decision. The hook supplies native call continuations with
the independently selected row/column and track pointers.

Focused oracle validation passes 1,200 complete function calls over 0/1/2/4/8
tracks and detections, padded strides, missing/multiple/nonbinary marks, and
all four routes. The test compares ordered getter/action calls, every action
argument (including the match distance float bits), and the complete allocated
memory region. Getters/actions are scripted callbacks in this focused test;
native distance computation is retained. Real saved replays use the actual
native getter/action implementations. Results are in
`touch-group-assignment-tests-20261108-01.log`.

Next bounded native target remains
`TracksArray::MatchSingleFingerSingleTrack` (`0x5c62cc`). Assembly is saved as
`assignment-match-policy-assembly-20261108.txt` alongside the earlier decompile.
One distinction to preserve in the next implementation: for sources other than
1, the age/velocity threshold extension and extra configuration allowance are
conditioned on the first frame-input byte being zero, not on source enum zero.
The primary gate uses hardware float32 square root; the status-3 secondary
reported-position gate calls the separate approximate `Sqrt2` helper. These
are research notes, not implemented or independently validated behavior yet.

The complete suite with both routing replacements passes **103/103 tests**
(`touch-group-assignment-full-tests-20261108-01.log`). Ruff F checks pass for
both adapters, independent selection/distance policy, tests and replay tools.

Combined validation with all 38 active replacement flags passes **30,179/30,179
complete frames across all four saved recordings**, preserving provenance,
report IDs/order/states/geometry/timestamps and every previously documented
incidental/transient event. No new physical capture was needed.

| Recording | Exact frames | Detection application calls | Updates / opens / replacements / deactivations | Group rows: match / open / close |
| --- | ---: | ---: | --- | --- |
| inward starts | 7,114 | 7,105 | 5,996 / 72 / 0 / 76 | 0 / 0 / 0 |
| short/long history starts | 5,809 | 5,802 | 5,020 / 51 / 0 / 54 | 0 / 0 / 0 |
| Kalman paired motion | 11,735 | 11,733 | 22,410 / 85 / 0 / 85 | 9,516 / 24 / 2 |
| older palm/three-finger recording | 5,521 | 5,519 | 13,116 / 223 / 1 / 86 | 4,278 / 1 / 2 |

Totals: 30,159 detection application calls, 46,542 update routes, 431 sentinel
open routes, one distance-triggered replacement, and 301 deactivations.
Replacement opens are counted separately from sentinel opens; their subsequent
deactivation is included in deactivations. The group adapter processes 13,823
rows: 13,794 match routes, 25 opens and four closure attempts. These counts are
internal routes, not physical contact counts or confirmed actual closures.
Single-finger recordings do not exercise the group adapter. Group rows lacking
an assignment remain synthetic-only; the saved older recording supplies the
real distance-replacement path. Focused tests cover additional malformed-mark
patterns and larger/padded matrices without claiming those occurred physically.

Combined artifacts:
`touch-{inward-starts,history-starts,kalman-pair,palm-three}-reference-group-assignment-20261108-01.json`
and matching `reference-group-assignment-verification-20261108-01.json` reports
under `artifacts/touch-re-work/`. The preceding detection-only validation uses
`reference-assignment-apply` in the corresponding filenames. Native match,
update/open/close leaf behavior, grouping/getters, allocation and surrounding
pipeline orchestration still remain. No device connection, restart, flashing
or settings change was performed.

The separate detection-only replay run also finished with exact equality on
all four recordings (30,179 frames). All validation jobs are complete. The
next implementation can proceed offline with single-finger match policy;
there is no identified need for another physical capture at this checkpoint.

### Single-finger match policy (2026-11-08, offline implementation)

`touch_match_policy.py` independently calculates the matching threshold and
selects the action in `TracksArray::MatchSingleFingerSingleTrack` (`0x5c62cc`).
Source 1 uses the configured base and status-3 allowance; other sources use the
track radius, with a positive age-difference/velocity extension when frame mode
is zero. Full/half configuration allowances preserve stock flag precedence
and the frame-mode gate. All arithmetic rounds at the observed float32 steps.
The primary comparison uses float32 hardware-style square root; the status-3
secondary comparison uses the existing independent approximate root on the
reported-position distance, with a streak-scaled threshold. Equality is
accepted at both gates for the supported finite domain.

Actions distinguish sources 0, 1, 2–4 and other enum values: add to an enabled
track, account for a source-1 association, attempt closure, attempt closure then
open, directly open, or do nothing. The adapter independently updates the
association byte/count, enables an added track, increments the successful-add
counter after its callback, and decrements the active count only when the
closure callback's low byte is exactly one. Byte counters wrap, and counter
values are re-read after callbacks, preserving callback-side mutations.

`reference_touch_match_policy_hook.py` replaces the gates/action selection at
`0x5c62f8` and post-callback bookkeeping at `0x5c6408`, `0x5c64dc`, `0x5c64bc`.
Flag: `--reference-match-policy`. Native prologue/epilogue and callback plumbing
remain, as do opening and the unreconstructed portions of adding a finger.
With the earlier lifecycle flag enabled, closure callbacks already use that
independent lifecycle implementation. This new stage does not replace those
callback bodies or claim a complete independent tracker.

Supported domain: valid nonaliasing initialized objects/configuration/group
buffers, finite float32 inputs with representable intermediate arithmetic,
and nonnegative squared distances. Source values are the native uint32 enum;
frame mode, ages, streak and counters retain byte semantics. No NaN/Infinity,
malformed-pointer or arbitrary-overflow equivalence is claimed.

Focused validation passes 5,000 complete stock-function comparisons, covering
all six action routes, both rejection gates, accepted matches, sources 0–5 and
0xffffffff, status values 0–4, threshold equality candidates, flag precedence,
age ordering, and byte-counter wrapping. Ordered action arguments and the
entire allocated object/track/report/frame/configuration/group region match.
Closure/add/open callbacks are scripted in these tests, including mutations of
counts before the wrapper updates them and closure results 0/1/2/255/256/257.
A further 5,000 partial-native comparisons check the threshold's exact float32
bits before its primary distance gate. Results:
`touch-match-policy-focused-tests-20261108-01.log` and
`touch-match-policy-threshold-tests-20261108-02.log`.

The first threshold-probe harness attempt failed to stop inside a cached
Unicorn translation block; an explicit conditional code hook at the boundary
fixed the harness. The subsequent threshold and whole-function tests pass;
this was not a recorded behavioral mismatch or a policy change.

Full validation: **104/104 tests pass** in
`touch-match-policy-full-tests-20261108-01.log`; the strengthened threshold-bit
probe also passes separately as above. Ruff F checks pass for the policy,
adapter, tests and replay/verification tools. The next bounded native target
is track opening/slot selection (`TracksArray::OpenNewTrack`, `0x5c5ed0`), with
the small closure-count wrapper (`TryClosingTrack`, `0x5c6284`) adjacent.
Assembly is saved in `track-open-close-assembly-20261108.txt`; those wrappers
are not newly replaced by the match-policy flag.

With all **39 active replacement flags** enabled, the four saved recordings
match stock exactly on **30,179/30,179 complete frames**, including provenance,
IDs, ordering, states, geometry and timestamps. All previously documented
incidental/transient events and the late-start quiet opening remain included.

| Recording | Exact frames | Match-policy calls | Adds | Source-1 associations | Rejected primary matches → opens |
| --- | ---: | ---: | ---: | ---: | ---: |
| inward starts | 7,114 | 5,800 | 5,800 | 0 | 0 |
| short/long history starts | 5,809 | 4,856 | 4,856 | 0 | 0 |
| Kalman paired motion | 11,735 | 31,956 | 22,374 | 9,579 | 3 |
| older palm/three-finger recording | 5,521 | 14,378 | 10,084 | 4,289 | 5 |

Totals: 56,990 policy calls, 43,114 add routes, 13,868 association updates and
eight primary rejections/direct opens. Recorded source counts are 29,328 for
source 0, 13,868 for source 1 and 13,794 for source 4. The secondary-rejection,
closure/closure-then-open, other-source no-op and sources 2/3 paths remain
synthetic-only in these four recordings; the counter-callback oracle tests
cover them without asserting they occurred physically. Internal action counts
are not physical contact counts.

Artifacts:
`touch-{inward-starts,history-starts,kalman-pair,palm-three}-reference-match-policy-20261108-01.json`
and corresponding `reference-match-policy-verification-20261108-01.json`
reports in `artifacts/touch-re-work/`. All jobs have completed. No device
connection, capture, restart, flashing or settings change was required.
No new physical-input gap has been identified; opening/slot selection can be
continued offline using the same recordings and focused oracle tests.

### Track opening and array bookkeeping (2026-11-08, offline implementation)

`touch_track_open.py` independently implements admission and first-free-slot
selection for `TracksArray::OpenNewTrack` (`0x5c5ed0`). Every opening attempt
marks the incoming report before checking capacity. Counts of 20 or more
reject opening. A nonzero report-enable byte admits the report directly;
otherwise admission requires a positive edge margin and a strict left/right
edge comparison, or a strict top/bottom comparison with the corresponding
blocking byte zero. Right/bottom distances retain float32 subtraction. Only
then is the first zero-status slot among the 20 records selected; no free slot
means no initialization. Equality at the edge margin is not admitted by that
edge, and horizontal checks precede vertical checks.

`reference_touch_track_open_hook.py` replaces admission/selection at `0x5c5edc`
and post-initializer bookkeeping at `0x5c60bc`. Native call setup still passes
the selected track, incoming report, two caller bytes, zero mode, current ID
and configured byte to `TrackedFinger::InitializeNewTrack`. After the callback,
the adapter re-reads and increments the matched/active byte counters, advances
the 16-bit ID (resetting to zero when the next value is 65534), and appends the
track to the tail of the linked list or installs the first head. These reads
occur after initialization, preserving callback-side mutations.

The same flag, `--reference-track-open`, replaces the post-callback count
handling in `TracksArray::TryClosingTrack` (`0x5c6284`, hook `0x5c62a8`). It
decrements the current active byte count only when the closure result's low
byte equals one. The closure call plumbing remains; with the existing lifecycle
flag enabled, its decision/state updates already use the independent lifecycle
implementation. Track initialization itself remains native at this stage.

Supported domain is valid initialized nonaliasing objects, finite geometry,
20 valid status records and an acyclic list of at most 20 valid nodes. The list
adapter rejects cycles/over-capacity traversal instead of silently running an
unbounded loop. This is not malformed-list equivalence. Byte counters and
16-bit identifiers preserve native wrapping, including synthetic boundary
values outside normal operating sequences.

Focused validation passes 5,000 opening and 5,000 closure-wrapper comparisons
against complete stock functions. Ordered callback arguments and the complete
allocated object/report/configuration/list/frame memory match. Cases cover all
20 selected slots, each edge route, disabled/interior/capacity/no-slot refusal,
zero through four existing list nodes, strict margin boundaries, unusual
nonzero enable/block bytes, ID rollover and byte-count wrapping. Initializer
and closure callbacks are scripted for these tests, with counter/ID changes
before the wrapper updates them and closure returns 0/1/2/255/256/257.
Real saved replays retain the actual initializer and existing lifecycle bridge.
Focused result: `touch-track-open-focused-tests-20261108-01.log`. Ruff F checks
pass for the new policy, adapter, test, replay and verification tools.

The next native initializer boundary is
`TrackedFinger::InitializeNewTrack` (`0x5ca55c`, size `0x2dc`). Its assembly is
saved in `track-initialize-assembly-20261108.txt`. It includes field resets,
position copies, history-deque clearing and small-contact classification;
those operations are not claimed as replaced by the opening/slot-selection
adapter. Existing lower-level replacements remain enabled when called.

The complete suite passes **105/105 tests** in
`touch-track-open-full-tests-20261108-01.log`. Ruff F checks pass. The older
palm/three-finger replay supplies openings in slots 0–2 and two closure-wrapper
calls, including one actual closure; the single-finger inward-starts replay
also supplies a refused opening attempt. Higher slots, edge admission,
capacity/no-slot refusal and ID rollover are covered by focused synthetic
comparisons, not asserted as observed physical events.

Combined saved-data validation with all **40 active replacement flags** passes
**30,179/30,179 complete frames**, with exact report IDs/order/states/geometry/
timestamps and matching capture/library/descriptor provenance. All previously
documented incidental/transient events and the late-start quiet opening remain.

| Recording | Exact frames | Opening attempts | Opened | Refused | Closure attempts / closed |
| --- | ---: | ---: | ---: | ---: | --- |
| inward starts | 7,114 | 78 | 77 | 1 | 0 / 0 |
| short/long history starts | 5,809 | 55 | 55 | 0 | 0 / 0 |
| Kalman paired motion | 11,735 | 68 | 63 | 5 | 2 / 2 |
| older palm/three-finger recording | 5,521 | 38 | 38 | 0 | 2 / 1 |

Totals: 239 opening attempts, 233 openings and six disabled-report refusals;
four closure-wrapper calls, three returning closed. Slots 0/1/2 were selected
176/42/15 times respectively. These are internal tracker operations, not
independently counted physical contacts. Edge admission and rollover remain
synthetic-only; no new physical capture is warranted by these results.

Artifacts:
`touch-{inward-starts,history-starts,kalman-pair,palm-three}-reference-track-open-20261108-01.json`
and corresponding `reference-track-open-verification-20261108-01.json` reports
under `artifacts/touch-re-work/`. All jobs completed. No device connection,
capture, restart, flashing or settings change was needed. Native track
initialization, remaining add/update logic, grouping and surrounding pipeline
orchestration still remain; the next offline boundary is the initializer.

### Track initialization fields and classification (2026-11-08, offline implementation)

`touch_track_initialize.py` independently reconstructs the field writes in
`TrackedFinger::InitializeNewTrack` (`0x5ca55c`). The first phase resets the
observed state/counter ranges, copies incoming coordinates and shape fields,
sets status/identifier/enable bytes and the initial matching radius, and
preserves every untouched byte. The second phase records previous irregular
history, computes inclusive bounding-box dimensions, restores report metadata,
classifies small contacts, clears the list link and seeds additional position
history. Coordinate/shape copies preserve raw bits rather than converting
through Python floats.

Small-contact classification preserves source-byte selection of configuration
limits, the unsigned 32-bit conversion of the strength field, the native
float32 multiply/add/subtract sequence, and comparison after conversion to
double against 0.12. The report strength is not interpreted as a floating-point
value. Size/area fields retain their 16-bit unsigned input semantics, and
bounding dimensions use signed differences before float conversion. Source,
kind, enable, configuration and irregular-history values retain low-byte
behavior; the identifier retains its low 16 bits.

`reference_touch_track_initialize_hook.py`, enabled by
`--reference-track-initialize`, replaces field blocks at `0x5ca590` and
`0x5ca6c8`. The bridge preserves the native stack-canary setup/verification,
history-deque move-assignment/destruction, and manager/previous-history getter
calls between phases. It reads the current object/report after those callbacks
before applying final writes, preserving callback-side changes. Deque memory
ownership, allocation/reclamation and manager lookup are not reconstructed by
this stage; the emulator's existing free/import limitations still apply.

Focused full-function oracle validation passes 5,000 cases with initially empty
history and another 5,000 cases alternating empty and allocated history queues
(lengths 0/1/511/512). Native deque cleanup is retained in these tests; manager
getters use scripted callbacks that also modify report and preserved track
fields. Complete allocated track/report/configuration/manager/history memory
and ordered getter arguments match stock. Cases cover raw copied bit patterns,
unsigned strength extremes and classification-boundary candidates, source/kind
byte truncation, identifier truncation, size-limit boundaries and irregular
values 0/1/2/255/256/257. Both small/not-small and irregular/not-irregular
outcomes occur. Supported inputs are valid initialized nonaliasing buffers,
valid native deque state and valid manager/configuration pointers; malformed
allocation and aliasing behavior is not claimed.

Focused artifacts: `touch-track-initialize-focused-tests-20261108-01.log`
and `touch-track-initialize-history-tests-20261108-01.log`. Ruff F checks pass
for the implementation, adapter, tests and replay/verification tools.

The complete suite passes **106/106 tests** in
`touch-track-initialize-full-tests-20261108-01.log`. The next bounded work is
remaining report-ingestion state in `TrackedFinger::AddFingerToTrack`
(`0x5c73e0`): position-history rotation, small-contact streak handling,
bounding-size smoothing and extent updates before the already-reconstructed
motion/filter blocks. Existing export:
`tracker-add-20261108/005c73e0.c`. This is a next-step boundary, not a claim
that the full add/update function is already independent.

Combined validation with all **41 active replacement flags** passes
**30,179/30,179 complete replay frames**, preserving IDs/order/states/geometry/
timestamps and matching capture/library/descriptor provenance. Previously
noted incidental/transient events and the late-start quiet opening are retained.

| Recording | Exact frames | Initializations | Source 0 / 1 | Small flag | Initial-small flag |
| --- | ---: | ---: | --- | ---: | ---: |
| inward starts | 7,114 | 77 | 68 / 9 | 30 | 30 |
| short/long history starts | 5,809 | 55 | 48 / 7 | 32 | 32 |
| Kalman paired motion | 11,735 | 63 | 61 / 2 | 30 | 30 |
| older palm/three-finger recording | 5,521 | 38 | 36 / 2 | 8 | 9 |

Totals: 233 initializations, 213 source-0 and 20 source-1 calls, 100 small flags
and 101 initial-small flags. The older recording exercises the distinction
between the two classification flags. All recorded previous-irregular values
were zero; nonzero irregular inputs and additional source bytes remain covered
by synthetic comparisons only. These are internal classification counts, not
physical-contact labels or accuracy claims against human classification.

Artifacts:
`touch-{inward-starts,history-starts,kalman-pair,palm-three}-reference-track-initialize-20261108-01.json`
and corresponding `reference-track-initialize-verification-20261108-01.json`
reports in `artifacts/touch-re-work/`. All jobs completed. No device connection,
capture, restart, flashing or settings change was required. No new physical
input gap was identified. History storage management and remaining report
addition/update and pipeline orchestration are still native boundaries.

### Report ingestion before motion processing (2026-11-08, offline implementation)

`touch_track_ingest.py` reconstructs the leading report-ingestion block inside
`TrackedFinger::AddFingerToTrack` (`0x5c73e0`). It rotates previous positions,
copies incoming position/shape bits, updates source-selected small-contact
streak state, marks report/track consumption, copies age/metadata, optionally
updates bounding dimensions, and extends the track's coordinate bounds.
Unchanged fields remain byte-identical. Coordinate/metadata copies preserve raw
bits; extent comparisons select the incoming value on equality, including its
signed-zero representation.

Small reports increment the streak up to 255; an already saturated streak
stays saturated and immediately sets the small-contact flag. Oversized reports
reset the streak. The streak threshold uses the configuration associated with
the frame source byte. Bounding-size updates occur only when report byte 0x30
is exactly one. Unlike initialization's signed dimensions, this block masks
inclusive bounding-box differences to 16 bits before converting to float.
A zero smoothing-enable byte selects those dimensions directly; any nonzero
byte selects separately rounded float32 products and addition with the supplied
weight. No fused multiply-add is introduced.

`reference_touch_track_ingest_hook.py`, flag `--reference-track-ingest`, bridges
`0x5c7420` to `0x5c75c4`. It restores source/status/metadata registers and the
float constants needed by native motion processing. The native final status
comparison and metadata store establish the continuation flags before the
existing velocity hook at `0x5c75cc`. Function prologue/canary handling and
later add/update behavior remain; this does not replace the complete function.

Focused validation passes 8,000 partial-native comparisons from the full
function entry to the motion boundary. Tests compare the entire allocated
track/report/frame/configuration memory and live X19/X20/X21/X22/X8/X9,
S8/S10/S11 and NZCV state. Cases cover both source configurations, all three
small-streak paths and all three size-update paths, byte extremes, wrapped
bounding dimensions, direct and extrapolating weights, signed-zero ties and
nonstandard status words. Supported arithmetic uses finite float32 values and
representable intermediates, with valid nonaliasing initialized buffers. The
test is explicitly a bounded-block comparison, not a full add-function oracle.

Focused log: `touch-track-ingest-focused-tests-20261108-01.log`. Ruff F checks
pass for the new policy, adapter, test and replay/verification tools.

Next native state boundary after the existing velocity block is the rolling
motion-maximum window and separation hysteresis around `0x5c7654`–`0x5c7778`.
Assembly for that region is included in `track-ingest-assembly-20261108.txt`.
Those counters/transitions are not replaced by the ingestion flag.

The complete suite passes **107/107 tests** in
`touch-track-ingest-full-tests-20261108-01.log`. The ingestion/velocity boundary
is tested both through explicit live-register comparisons and through combined
saved replay substitution; Ruff F checks also pass.

With all **42 active replacement flags** enabled, all four saved recordings
match stock on **30,179/30,179 complete frames**, preserving report IDs, order,
states, geometry, timestamps and capture/library/descriptor provenance. All
previously documented incidental/transient events and the late-start quiet
opening remain included.

| Recording | Exact frames | Ingestion calls | Streak resets | Streak increments |
| --- | ---: | ---: | ---: | ---: |
| inward starts | 7,114 | 5,800 | 5,550 | 250 |
| short/long history starts | 5,809 | 4,856 | 4,558 | 298 |
| Kalman paired motion | 11,735 | 22,374 | 21,225 | 1,149 |
| older palm/three-finger recording | 5,521 | 10,084 | 9,716 | 368 |

Totals: 43,114 ingestion calls, 41,049 streak resets and 2,065 increments.
All recorded ingestion calls use source zero and the smoothed size-update
path. Other source values, saturated streaks, direct size updates and unchanged
size updates remain synthetic-only in these four recordings. The focused
comparisons cover these branches; no new physical-input gap was demonstrated.
These counts describe internal tracker state, not physical-contact labels.

Artifacts:
`touch-{inward-starts,history-starts,kalman-pair,palm-three}-reference-track-ingest-20261108-01.json`
and corresponding `reference-track-ingest-verification-20261108-01.json`
reports under `artifacts/touch-re-work/`. All jobs completed. No device
connection, capture, restart, flashing or settings change was needed. Remaining
rolling-motion/separation state, later add/update logic, storage management and
pipeline orchestration still prevent a complete independent-tracker claim.

### Coverage audit correction and report-state completion (2026-11-08)

Correction to the immediately preceding next-step notes: rolling motion maxima
and separation hysteresis were already independently replaced by
`reference_touch_track_filters_hook.py` (`0x5c763c`) and
`reference_touch_track_filter_selection_hook.py` (`0x5c76cc`). They are not
remaining native decisions with those flags enabled. The ingestion bridge also
subsumes the older inline blob-size/extent hooks, so their counters can become
zero even while the same behavior remains independently implemented. Flag
counts must not be interpreted as a count of disjoint stages or a percentage
of completed porting work. Current work targets uncovered blocks, not repeated
implementation of those earlier helpers.

`touch_track_report_state.py` and its adapter reconstruct `DropReportLogic`
(`0x5c97bc`), the unsigned-age area average (`0x5c7778`), the jitter/direct-output
selection (`0x5c7d64`), post-Kalman status reset (`0x5c7da8`) and age increment
(`0x5c7dd0`). Report eligibility preserves noise and source delay precedence,
report validity, pending-state retention for new/backward tracks, kind-8 delay,
and virtual-area delay. Virtual-area geometry reuses the previously validated
independent helper. Pending and enabled bytes remain separate decisions.
Area arithmetic rounds each float32 step; age increments wrap at 32 bits.
Existing independent jitter/Kalman callbacks still execute through native
call sequencing. Logging, prologue/epilogue and storage orchestration remain.

Flag: `--reference-track-report-state`. Valid initialized nonaliasing objects,
configuration pointers and finite representable arithmetic are required.
Focused validation passes 5,000 complete DropReportLogic calls plus 5,000 cases
for each of four bounded state blocks (25,000 comparisons total), with complete
allocated-memory equality. All six report-decision reasons are exercised,
including byte comparisons versus exactly one, source-specific delays,
virtual-region boundaries, status preservation/reset and unsigned-age extremes.
Result: `touch-track-report-state-focused-tests-20261108-01.log`. Ruff F passes.

Report-state validation completed: all 108 tests pass (140.318 s), and all
30,179 frames across the four saved recordings match the pristine replay
exactly. Eligibility, area and age each execute 43,114 times. Jitter is selected
42,836 times and direct output 278 times; trailing status resets 43,064 times
and preserves 50. The recordings take only the accepted eligibility path;
other report-delay paths remain synthetic-oracle coverage. Results use the
`reference-track-report-state-20261108-01` and
`reference-track-report-state-verification-20261108-01` stems.

### Unmatched routing and detection-track updates (2026-11-08)

`touch_track_unmatched.py` and its adapter replace unmatched-track eligibility,
stable nearest eligible report selection, close bookkeeping, and the array
add-versus-replace wrapper. Native list traversal and callbacks remain in place.
The selector uses float32 squared distance with a strict less-than comparison,
so ties preserve the first candidate. Consumed reports and flags other than
exactly one are excluded. Counts are reloaded after callbacks and wrap as bytes.
Flag: `--reference-track-unmatched`.

Focused validation passes 5,000 whole unmatched-function calls and 5,000 whole
array-add calls, comparing callback traces and complete allocated memory. This
includes empty lists, early count gates, disabled matching, all excluded states,
report consumption between tracks, candidate ties, nonboolean flag bytes,
closure return-byte semantics, and callback changes to counters. Callback
implementations are test stubs; the full recording replay uses actual callbacks.

`touch_detection_track_update.py` and its adapter replace
`TouchDetection::UpdateTrackData` (`0x5e7a28`): age and geometry statistics,
position deltas, sticky flags, peak accumulation, conditional smoothing and the
ten-entry history ring. The final force-OTFC policy callback remains native.
Flag: `--reference-detection-track-update`. Its 5,000-case focused oracle test
passes with full allocated-memory and callback-argument equality, including all
three smoothing paths, age overflow, ring wrap, signed zeros and nonboolean
bytes. Preconditions are valid nonaliasing objects, a ring index in 0..9 and
finite representable arithmetic. These additions remain offline research;
Android and the device have not been changed.

The force-OTFC callback is now independently available as
`--reference-detection-otfc` (`touch_detection_otfc.py`, `0x5e4ee4`). It retains
movement-state hysteresis, byte-streak wraparound, quality gating and aggregate
bounds, with the disabled configuration returning without touching track data.
A separate 5,000-case whole-function oracle test passes with full memory
equality and all six paths exercised. The detection-update adapter still calls
through the original ABI; enabling both flags replaces that callback too.
Ruff F passes for these modules. Full recording validation is tracked below.

Unmatched full-suite checkpoint: 109 tests pass in 169.002 s. Recorded behavior
and synthetic path coverage are reported separately; the single-contact saved
recordings exercise closure but no nearest-candidate selection or array-add
wrapper. No additional recording is requested on that basis alone.

### Detection opening (2026-11-08)

`touch_detection_track_open.py` reconstructs the distinct detector-side
`TouchDetection::OpenNewTrack` (`0x5e71ec`), not the tracker-side function of the
same name. Flag: `--reference-detection-track-open`. The adapter independently
selects the first free slot among 48, applies strength/type admission, and
initializes detection geometry, statistics, sticky flags and history entry zero.
It preserves native status-callback order, logging and stack checks. Untouched
bytes are preserved rather than zeroing the entire track. The focused test
passes 5,000 whole calls with complete allocated-memory/callback equality,
covering every slot, no-free-slot, rejected admission, equal thresholds,
nonboolean bytes and callback-written fields. Logging is disabled in the oracle.
Ruff F passes. Recording validation follows the combined update/OTFC checkpoint.

The detector status callback is independently available under
`--reference-detection-lifecycle`, together with `SetTrackType` and
`UpdateTrackCounters`. Status transitions preserve separate active and allocated
byte counts: decrements clamp at zero, increments wrap, invalid destination
states leave data unchanged. Classification history determines the two uint16
streaks; out-of-range types preserve those streaks while still updating the
third counter. A 15,000-call oracle test passes across the three whole helpers,
including all status transitions, invalid states, counter overflow and all ring
slots. Verbose status logging (severity >2) explicitly retains native execution
and records a fallback counter; normal replay logging is disabled.

The preceding detection-update/OTFC full suite passed all 111 tests in
195.573 s. The newer opening/lifecycle suite is a separate checkpoint.

Unmatched tracker replay validation completed: all 30,179 saved frames match
exactly. Combined counters: visited=14664, skipped=709, candidates=32091, selected=22097, closed=33, add=0, replace=0.
The palm recording exercises candidate selection; the add/replace wrapper
remains synthetic-only in these recordings. Artifacts use the
`reference-track-unmatched-verification-20261108-01` stem.

Detection-update/OTFC replay validation completed: all 30,179 saved frames match
exactly. Update and OTFC each run 46,542 times. Update paths are smooth=43,567,
hold=2,473, direct=502; all five enabled OTFC paths occur. Disabled OTFC remains
synthetic coverage. Artifacts use `reference-detection-track-update-20261108-01`
and its verification stem. Opening/lifecycle full suite: 113 tests pass in
198.311 s; recording verification is separate.

### Detector unmatched contacts and tap history (2026-11-08)

`--reference-detection-unmatched` replaces `HandleTracksWithoutMatch` decisions
and the post-analysis status check, preserving native traversal/callbacks and
the initial allocation-count snapshot. It handles unused slots and returns the
native exhaustion error at slot 47. A 3,000-case whole-call oracle test passes
with return-value, callback-order and complete memory equality, including
callback-mutated statuses/counts and every route.

`--reference-detection-tap` replaces `AnalyzeHistoryToDetectTap` gates and history
aggregation for initialized nonempty finite histories. It preserves mode and
configuration selection, age/area limits, virtual-area exceptions, classification
history, float32 motion/signal averaging and signed configuration thresholds.
The acceptance tail retains native palm-map and status callbacks; it re-reads
callback-mutated ring state. The older independent virtual-area helper is reused.
A 12,000-case whole-call oracle test passes with full allocated-memory and
callback equality, both modes and all 13 decision reasons exercised. Zero-age
histories explicitly fall back to native execution and are counted separately;
this avoids claiming reconstructed NaN/divide-by-zero behavior. Ruff F passes.

The inline radius smoothing inside detection updates duplicates the behavior
of the already reconstructed standalone `SetTrackRadius` leaf. This is coverage
of its inlined call site, not a newly discovered algorithm; the older leaf flag
remains independently available.

`--reference-detection-palm-map` reconstructs the whole palm lookup
(`0x5e10a8`), including mode/frame gates and the two maps. Coordinates use
signed saturating `FCVTZS` conversion followed by unsigned bounds comparison,
not unsigned conversion. The focused oracle caught and corrected that initial
interpretation. All 5,000 cases now pass, including NaN/infinities, negative and
out-of-bounds coordinates, truncated fractions, masked shifts and map gating.
The valid configuration must map eligible coordinates into allocated map storage.

The tap adapter additionally replaces the post-status field updates, re-reading
callback-mutated ring index and retention configuration. Its 12,000-case test
also mutates both in the status callback. Replay batch `detection-tap-01` began
before that final tail replacement and is an intermediate checkpoint only;
`detection-tap-02` is the final-source replay, with a before/after source-hash
manifest to detect changes during validation. Neither is a new device capture.

Opening/lifecycle replay validation completed: all 30,179 saved frames match
exactly. Opening attempts=432, opened=294, rejected=138, full-array=0; recorded
slots span 0..4. Status calls=8,564 with no verbose-logging fallback. Standalone
counter/type calls=0 in these recordings; their inlined classifier call sites
are not claimed covered by the standalone helpers. Full-array handling and
remaining slots retain synthetic oracle coverage. Artifacts use
`reference-detection-track-open-verification-20261108-01`.

### Classification transition thresholds (2026-11-08)

`--reference-detection-transition` replaces whole direct and history-based
class-transition functions (`0x5e64bc`, `0x5e674c`). Direct transitions preserve
the posture permission flag, signed offsets, and the special virtual-area
4-to-0 threshold. History transitions preserve the current-class shortcut,
byte-wrapped depth adjustment, ten-entry window and distinct posture-offset
selection. Float32 rounding follows the instruction order (offset plus margin,
then virtual penalty), which differs from the decompiler's expression order.
A 20,000-call oracle test passes across the two functions, including signed
extreme margins, all destination classes 0..3, current classes 0..5, ring wrap,
zero history and zero/excess/wrapped depth. Native shared-data initialization is
pre-satisfied and valid finite, nonaliasing inputs are required. The classification
orchestrator, relief-zone adjustments and uncertain-cleaner decisions remain
native. The fixed-source `detection-tap-02` replay includes this flag as well.

Fixed-source tap/palm-map/transition validation completed: all 117 tests pass
in 230.118 s, all 30,179 frames match exactly, and the before/after source
manifest is unchanged. Artifacts use `reference-detection-tap-verification-
20261108-02` and `detection-tap-sources-20261108-02.json`.
Detector unmatched calls=47,912, analyzed=301; tap gates reject all 301 recorded
candidates (age=270, streak=21, kind=9, contrast=1), with no zero-age fallback.
Both tap modes occur, but acceptance remains synthetic-only. Palm-map calls=
4,283, including 486 positive results. Direct transitions=313 (241 accepted),
history transitions=46,101 (43,173 accepted). These are internal algorithm calls,
not counts of physical touches. Older batch 01 also matches all saved frames
but is superseded by the fixed-source result.

### Uncertain cleanup and active inline counters (2026-11-08)

`--reference-detection-cleaner` reconstructs `UncertainCleaner` (`0x5e6be8`)
through interior decision bridges. It preserves older-history averaging,
-9999 sentinel exclusion, empty-average behavior, signed byte threshold wrap,
posture/proximity gates, the native palm callback and post-callback peak/strength
checks. Later low-history/streak overrides use the original status and age while
re-reading callback-mutated current ring index for writes. The 10,000-case
whole-function oracle test passes with full memory and callback-order equality,
all eight candidate routes and three override routes exercised. Finite input
fields are required; NaNs produced internally by empty averages are handled.

`--reference-detection-inline-counters` replaces the active block at `0x5dff94`
inside `FillTrackLibInput`, reusing `update_counters`. Unlike the standalone
helper's exactly-one byte gate, the inline call uses a nonzero 32-bit gate.
It restores the live X15 offset required by later traversal. The 5,000-case
partial-native test passes with full memory and live-X15 equality across every
history kind, slot/ring selection and counter wrap. Native traversal and the rest
of report construction remain in place. Ruff F passes.

The next fixed-source replay adds the already recorded lifecycle capture
(`duo2-stock-touch-lifecycle-20261107-01.jsonl`, 7,383 frames) to the four standard
captures: 37,562 frames total. Its original taps/lifts protocol and user feedback
are documented in `android-touchscreen-stack.md`; no data or contacts are removed.
This checks additional existing evidence for the newly replaced history logic.

Cleanup/inline-counter fixed-source validation completed: 119 tests pass in
216.071 s and all 37,562 frames match exactly across five recordings. Source
hashes are unchanged. Cleaner calls=3,160, palm checks=6, promotions=6; later
overrides are all `keep`, with the other two override routes synthetic-only.
Inline counters run 57,125 times (53,122 reported), including all kinds 0..5 in
the recordings. The reused lifecycle capture supplies three accepted/applied tap
history decisions and three cleaner promotions; no new capture was needed.
Artifacts use `reference-detection-cleaner-verification-20261108-01` and
`detection-cleaner-sources-20261108-01.json`.

### Relief zones and palm-map writes (2026-11-08)

`--reference-detection-relief` reconstructs whole relief-zone likelihood
adjustment and rectangle helpers, plus both active inline rectangle blocks in
`ClassifyTracks`. The adjustment chooses the first eligible containing track,
uses the current history entry for status 3 and the previous entry otherwise,
and applies signed offsets once or twice according to age. Rectangle arithmetic
adds padding to the integer bound before adding motion; an oracle mismatch
caught the decompiler's different association and this was corrected.
Validation: 3,000 whole calls per helper plus 4,000 cases per inline block,
14,000 comparisons total, full memory and required live-pointer equality.

`--reference-detection-palm-write` reconstructs whole `UpdatePalmBlobInPalmMap`
and its active classifier-inline raster loop. It preserves connected-component
parent matching, integer decay/byte truncation, shift masking and both maps.
The standalone bool argument uses its low bit; the inline track flag preserves
the entire byte. Empty/reversed bounds still update decay when enabled. The
4,000-case leaf/inline oracle test passes with full memory and required live
register equality. Configured rectangles must fit valid heat/map storage.
Ruff F passes; full suite checkpoint is 122 tests in 230.143 s.

Separate prepared classifier input/application bridges have passed 15,000
bounded cases each, with all branch endpoints, full allocated memory and
required live-register equality. They are not part of the relief fixed-source
batch until its replay and hash verification have completed.

Relief/palm-write fixed-source validation completed: 122 tests pass and all
37,562 recorded frames match exactly; source hashes are unchanged. Relief
likelihood calls=56,787, containing-track matches=43 (26 doubled offsets),
inline initial rectangles=57,511, inline refreshes=3,890. The standalone rectangle
leaf remains synthetic-only. Palm writes run through the classifier's inline
path 2,379 times, performing 135,971 pixel-selected map writes; this is not a
count of unique map cells. The standalone palm-write leaf remains synthetic-only.
Artifacts use `reference-detection-relief-verification-20261108-01` and
`detection-relief-sources-20261108-01.json`.

### Classifier decision flow (2026-11-08)

Three flags complete the classifier's bounded decision bridges:
`--reference-detection-classify-input` handles admission/delay gates, pen and
history evidence adjustments, first-frame thresholds and stable argmax;
`--reference-detection-classify-policy` handles area/type-specific candidate
gates, restoring prior type, later pen/blob overrides and final type routing;
`--reference-detection-classify-routing` handles empty/free-slot traversal,
new/older history selection, direct-versus-history callback dispatch, low-byte
fallback semantics and geometry refresh decisions. Native ABI setup, register
loads, call instructions and epilogue remain. Callback bodies are independently
replaceable through the previously validated flags; this is still an emulated
research bridge, not a standalone portable classifier runtime.

Focused tests pass 15,000 bounded input cases and 15,000 policy cases with full
memory, branch endpoints and required live registers checked. A further 2,000
whole `ClassifyTracks` oracle calls combine all three flags with independent
inline relief/palm writes. The callback stubs deliberately change age and ring
position and return nonboolean bytes; all four callback types and every routing
counter execute. Whole-call return values, callback traces and allocated memory
match. The stub test does not replace full replay with actual callback bodies.
Ruff F passes. Combined fixed-source replay is `detection-classify-20261108-01`.

Classifier fixed-source validation completed: 125 tests pass (254.732 s), all
37,562 frames match exactly, and the runner completed with unchanged source
hashes. Artifacts use `reference-detection-classify-verification-20261108-01`
and `detection-classify-sources-20261108-01.json`.

### Detector report construction and peak centers (2026-11-08)

`--reference-detection-report` replaces `CopyBlobToFingerInput` (0x5e027c),
including current/history positions, split bounds, byte-count wrap, row mapping,
virtual-area thresholds and tracker eligibility. It preserves untouched report
bytes. The strength index at report+0x14 is an integer despite the decompiler
float type; ARM disassembly and the full-memory oracle establish this. Logging
severity above 4 or an uninitialized shared guard retains native execution and
is counted. The valid history domain is 0..9 or 255, with nonaliasing buffers.
6,000 whole calls compare full allocated memory, including all 256 report slots.

`--reference-detection-peak-com` replaces `CalculatePeaksCom` (0x5e0ce4).
It selects up to nine active slots, weights parent-matching heat cells, gives
full weight to every equidistant peak, preserves binary32 operation order and
leaves inactive outputs untouched. Distance arithmetic retains signed 32-bit
wrap. Empty support produces ARM default NaNs. The 4,000 whole-call oracle
cases compare full memory, including skipped slots, zero counts, ties and empty
support. The domain is valid heat bounds and finite nonnegative strength tables.
Combined fixed-source validation is `detection-report-20261108-01`.

Report/peak fixed-source validation completed: 127 tests pass (267.594 s), all
37,562 frames match exactly, and source hashes are unchanged. Report calls=
53,702, split reports=1,160, history reports=311, native fallbacks=0. Virtual
regions are synthetic-only here. Peak centers run 580 times with 1,160 active
peaks, 10,229 selected cells and 71 tie cells; empty-support output remains
synthetic-only. Artifacts use `reference-detection-report-verification-20261108-02`
and `detection-report-sources-20261108-02.json`. Batch 01 failed before replay
because its runner renamed three command-line flags incorrectly; batch 02 fixes
the runner and supplies the complete validation.

### Input assembly, frame gaps and shared regions (2026-11-08)

`--reference-detection-fill` replaces seven policy blocks in `FillTrackLibInput`:
current-contact routing, terminal-contact eligibility, history evidence gates,
delay/countdown decisions and the weak-neighbor test. ARM unordered evidence
comparisons, threshold operation order and unsigned row conversion are retained.
Seven sets of 3,000 bounded oracle cases check full memory, destinations and
live registers (21,000 comparisons). Heat positions use a bounded coordinate
domain; the native loop is not guaranteed to terminate at signed conversion
saturation, so those values are outside this bridge's validation domain.

`--reference-detection-fill-routing` replaces slot traversal/capacity limits,
status dispatch, split-peak traversal, held-history position/countdown and the
palm callback result branch. A 2,000-case whole-function comparison combines
both flags with independent counters, mutating callback stubs, byte count
boundaries, skipped slots and nonboolean palm results. All routing counters
execute, and callback traces, return values and full allocated memory match.
Native call setup, callbacks, copies and epilogue still supply ABI scaffolding.

`--reference-detection-sequence` replaces `TouchDetectionTracking` frame-gap
arithmetic, the 48-slot reset loop, count repair, pending-state invalidation and
matching/unmatched/classifier callback routing. The stock wrap formula uses
65535 rather than 65536; the reconstruction preserves it. A 4,000-case whole
function oracle compares callback traces, return values and full memory while
callbacks mutate counts; all paths execute, including counter wrap and errors.

`--reference-region` replaces `GetRegionIdx` using the existing independent
`region_for_position` from stretching. It adds no new region algorithm. 6,000
native region comparisons and 6,000 complete jitter calls pass for supported
topologies 0/1/2, axes 0/1 and finite coordinates, including midpoint boundaries.
The existing jitter-body replacement is enabled in the whole-call comparison.
Ruff F passes. Combined validation is `detection-fill-20261108-01`.

Input assembly/sequence/region fixed-source validation completed: 131 tests pass
(298.092 s), all 37,562 frames match exactly, and source hashes are unchanged.
Assembly decisions include 56,772 current contacts, 344 history countdowns and
9 held-position neighborhood checks (none weak in recordings). Traversal sees
58,226 slots, 1,101 free slots, 580 split paths and 1,160 active peak reports.
Capacity exits, palm rejection and other status routes remain synthetic-only.
Sequence handling runs 37,530 times with 216 gap resets (10,368 status callbacks)
and 8 pending-state clears; count repair/error returns remain synthetic-only.
Shared region selection runs 106,579 times, all joined topology: 52,973 left and
53,606 right. Artifacts use `reference-detection-fill-verification-20261108-01`
and `detection-fill-sources-20261108-01.json`.

### Detector matching input and feature extraction (2026-11-08)

`--reference-detection-match-input` replaces the blob/track preparation loops in
`MatchBlobsToTracks`, including eligible-slot scans, scaled binary32 coordinate
quantization, motion addition, mapping arrays and exhaustion errors. Native
Hungarian init/solve/application calls remain and use existing replacements.
6,000 whole-function oracle cases compare callback order/arguments/input bytes,
return values and full allocated memory, including inconsistent count errors.
The domain is finite coordinates/scales, valid backing arrays and at most 48
eligible slots; it does not model unbounded corrupt-array traversal.

`--reference-feature-moments` replaces the covariance scan before saddle merging
and reuses independent peak selection. It preserves the native multiplication
order: y variance uses `dy * (dy * weight)`, not `(dy * dy) * weight`. Peak writes
reuse the already validated acceptance rule and ten-entry capacity behavior.
3,000 complete scan comparisons verify covariance bits, final packed cell,
heat pointer and full memory. Weight totals are positive and finite; rectangles
fit heat storage. This subsumes the old peak-selection entry hook for these
calls, so its counter may become zero while the new scan's peak counter grows.

`--reference-feature-policy` replaces center calculation, pen-distance routing,
strength/area admission, large-contact template fields, peak pruning, default
feature fields and topography threshold preparation. Six sets of 3,000 bounded
oracle cases pass with full memory, branch destinations and live registers.
The initial center uses reciprocal multiplication while large-contact defaults
use direct division, matching the distinct ARM instructions. Finite geometry,
positive denominators and finite tuning/strength values define this domain.

`--reference-feature-routing` replaces eligible-blob traversal, weak rejection,
pen-neighbor removal and matching parent-label cleanup. 2,000 whole feature-
extraction comparisons combine routing, policy, covariance/peak selection and
the prior shape reconstruction. Native callbacks are stubbed for controlled
saddle/topography/halo/error behavior; traces, return values and allocated memory
match, and every routing counter executes. Replays use the actual callback
implementations with the existing independent helpers enabled. Native ABI setup,
callback sites and error propagation remain. Ruff F passes; combined batch is
`feature-extraction-20261108-01`.

Feature extraction fixed-source validation completed: 135 tests pass (335.879 s),
all 37,562 frames match exactly, and source hashes are unchanged. Detector match
preparation runs 37,530 times, emitting 57,254 blob and 57,123 track coordinates.
It skips 325 blob and 1,101 track slots; exhaustion is synthetic-only.
Covariance scans=55,736, selected cells=455,417, accepted peaks=62,574. There are
1,518 large-contact template paths and 55,457 topography preparations. Pen/weak
rejection, overflow, peak pruning and capacity rejection remain synthetic-only.
Artifacts use `reference-feature-extraction-verification-20261108-01` and
`feature-extraction-sources-20261108-01.json`.

### Padded centers and per-frame detector state (2026-11-08)

`--reference-detection-padding` replaces `RecalculateComWithPadding` (0x5e28c0).
It preserves border clamping, virtual-area baseline override, temporary 255
neighbor labels and their cleanup, including the distinct final-corner behavior.
The scan accumulates interior cells first, then right edge, bottom edge and
corner; floating-point sums preserve this order. 5,000 whole-call comparisons
check all allocated memory, including labels and resulting coordinates. Input
rectangles/padding fit the heat allocation; tuning and strengths are finite.
Shared-instance initialization falls back to native execution when required and
is counted. The oracle covers virtual regions and zero-sum NaN output.

`--reference-detection-palm-state` replaces `ReducePalmMap` and
`UpdatePalmHeuristicsState`. It reuses stock-compatible sequence-gap arithmetic,
preserves byte quotient/truncation and partial decay, and updates shared sequence
and palm flags. 6,000 whole calls per helper compare allocated memory and shared
state, including map clearing, countdown wrap and untouched secondary-map cells.
Maps have the native 72-column/39-row capacity. Shared guard initialization is a
counted fallback; tests explicitly set the guard after randomizing shared state,
so all 6,000 state cases execute the independent path.

`--reference-detection-init` replaces per-frame reset/history-aging decisions,
pending counters, noise aggregation and post-callback settings selection.
5,000 whole calls compare return values, full memory and mutating palm-callback
traces, including free-slot exhaustion and countdown wrap. Native palm callback
sites and function epilogue remain.

`--reference-ccl-policy` replaces noise-level threshold selection, input-structure
setup, map/blob resets, scan/merge callback routing and error selection. 6,000
whole-call oracle cases compare callback input bytes, order, returns and memory.
Threshold tables are nonempty and bounded; the native byte-loop corruption case
is not modeled. Actual CCL scan/merge bodies remain independently replaceable.

`--reference-classification-flow` replaces blob traversal and occupied-row mask
writes around classifier input/likelihood/tree callbacks. 4,000 whole-call oracle
cases include changing blob counts and free-slot exhaustion, preserving callback
order, return values and full memory. Native stack setup and callback sites
remain. Ruff F passes; combined batch is `detection-padding-20261108-01`.

The combined padding batch passed all 140 tests (369.859 seconds) and exactly
matched all 37,562 frames in five recordings. Source hashes were unchanged.

## Suspension and postprocessing batch — 2026-11-08

`--reference-detection-suspension` replaces suspension evidence gates and
post-palm decisions in `ActiveWithSuspensionHandling` (`0x5df2ec`). It preserves
binary32 history averages, signed threshold wrap, proximity exclusion and cached
pre-callback history state. 4,000 whole calls compare memory and callback traces,
including callbacks that change settings, age and ring index. Native palm/status
callback sites, loop and ABI scaffolding remain.

`--reference-detection-post-tracks` replaces closure dispatch, post-callback
bookkeeping and traversal in `PostTouchDetectionProcess` (`0x5dab48`). 5,000 whole
calls cover changing status/counts, exhaustion, byte wrap and list writes that
alias sequence/counter fields. Reads after those writes preserve native order.

`--reference-close-blobs` replaces `MarkCloseBlobs` (`0x5e00a8`): strict binary32
distance, pair enumeration, track marking and sequential group merging. 5,000
whole calls include 34/42/48-report valid buffers as well as normal smaller
counts. The native byte-index pair loop cannot terminate at 256 or more pairs;
that domain takes a counted native fallback before any replacement writes.

`--reference-detection-postprocess` replaces transition flags and padded-center
eligibility in `TouchDetectionPostProcess` (`0x5dacbc`). 4,000 whole calls compare
full memory and seven callback traces, including mutating callbacks and active
scan exhaustion. The initial allocated-track count must have consistent backing;
its native scan has no exhaustion guard. Native callback sites remain.

All four focused tests pass (32.760 seconds). Ruff F passes. The combined
78-flag batch is `detection-suspension-20261108-01`; its full suite and five saved
recording comparisons are pending. Counts describe selectable replacements,
not disjoint algorithms or completion percentages.

The suspension batch passed 144 tests (405.370 seconds) and matched all 37,562
frames exactly. The first runner reused old verification filenames and exited
with an artifact-name error. The finalizer recovered verification under the
correct names; the canceled palm recording was run separately. Original source
hashes remained unchanged throughout. No earlier artifacts were overwritten.

## Proximity, grip and pen policy batch — 2026-11-08

`--reference-detection-proximity` replaces the palm-distance helper (`0x5e2ecc`).
6,000 whole-call cases cover binary32 strict-radius checks, signed lower versus
unsigned upper window clamps, label lookup, countdown propagation and stopping
after a true-palm match. Existing proximity contacts retain their class/change
flag. Active counts and rectangle backing must be consistent.

`--reference-detection-proximity-flow` replaces radius selection and candidate/
palm-map gates around the callback sites in `PalmByProximityHandler` (`0x5def84`).
5,000 whole calls compare callback traces and memory, including mutated history,
settings and radii. Radius and minimum age are cached; repeated passes depend on
the final eligible callback's changed state, not an OR across candidates.

`--reference-grip` replaces `GripRejection::Run` (`0x5e9048`) for finite coordinates
and valid allocated counts. 6,000 whole calls cover all regions, opposite-edge
contacts, initial-class flags, score thresholds, counter wrap and class promotion.
The counter is an integer despite the decompiler's float annotation. Logging
severity above four takes a counted native fallback.

`--reference-detection-pen-flow` replaces candidate selection, cached-class
callback gates, post-callback counters and learning histogram bins in
`RunPenDrivenPalmRejection` (`0x5ded24`). 5,000 whole calls compare full memory
and callback traces, including signed-halfword area comparison, changing ring
indices and histogram boundaries/wrap. Native callback sites remain.

`--reference-detection-pen-border` replaces `RunBorderPalmRejection` (`0x5e83b8`).
6,000 whole calls cover orientation, nonboolean enable/flip flags, dimension-zero
arithmetic, inclusive bounds, NaN/infinity comparisons and rejection-counter wrap.

`--reference-pen-learning` replaces `PerformOtfLearningForPenRadialAlgorithm`
(`0x5e84cc`). 6,000 whole calls compare return values and full memory, covering
all boolean flip combinations, special orientation, zero-coordinate differences,
700-sample averaging and signed/unsigned accumulation wrap. `touch_pen_angle.py`
expresses orientation decisions without copying a native lookup table. Binary32
arctangent uses host math as does the oracle's imported `atanf` adapter; this is
not independent validation of Android libm itself. Nonboolean flip flags or
logging severity above three take counted native fallback.

`--reference-pen-radial` replaces `RunPenRadialPalmRejection` (`0x5e7d7c`). 8,000
whole calls cover activation, missing-pen orientation fallback, learned angular
adjustment, signed-halfword wrap and radial sector inclusion. It shares the angle
implementation/limitation above. Nonboolean flips or logging severity above four
take counted native fallback. Synthetic tests exercise both acceptance/rejection.

Ruff F passes. The 85-flag combined batch is `detection-proximity-20261108-01`,
with 151 full-suite tests expected. Saved replay supplies zero pen/posture inputs;
pen-specific behavior above is supported by synthetic oracle cases, not these
recordings. No deployment or new capture is implied.

The proximity batch passed 151 tests (462.859 seconds) and all 37,562 saved
frames matched exactly, with unchanged source hashes. The recordings exercised
5,145 proximity calls, 1,676 matches, 214 class promotions and 486 palm-map
promotions. Grip was disabled on all 37,530 calls. Pen-specific hooks had zero
active calls; their behavior remains synthetic-only evidence.

## Detector/manager and tracker orchestration batch — 2026-11-08

`--reference-detection-process` replaces detector stage-result gates, failure
cleanup and irregular-event selection in `ProcessTouch` (`0x5d982c`). 4,000
whole calls compare returns, all callback arguments/order and memory, including
failure at each stage and callbacks that change event flags. Native callbacks,
logging and ABI scaffolding remain.

`--reference-manager-frame` replaces manager detection gates, project lookup,
output metadata and single-to-multi transition dispatch (`0x5d07bc`). 4,000 whole
calls cover changing source flags/project index, nonboolean callback results,
error propagation and final metadata copied after tracking. The initial test
invocation had a wrong oracle pathname; version02 is the passing run.

`--reference-virtual-heat` replaces `CreateVirtualTouchedAnt` (`0x5d0b68`) after
shared-state initialization: a 4x4 synthetic heat patch with native edge clipping.
5,000 whole calls cover byte coordinates, boundary rows and disabled inputs.
Uninitialized shared state takes counted native fallback. This debugging path
is distinct from reconstructing physical edge contacts.

`--reference-tracking-init` replaces report-buffer alternation, tracker input/
output pointer setup and recent-palm policy in `TrackingInit` (`0x5bde50`). 5,000
whole calls include changing buffer indices, source callbacks and sequence wrap.
Close-old-tracks, shared-source and irregular-event callback sites remain.

`--reference-tracking-process` replaces irregular-event gates, callback-result
flags and binary32 timestamp conversion (`0x5c1480`). 5,000 whole calls compare
callback payload bytes and order as well as memory; callbacks change the general
input pointer and timestamps. The timestamp remains cached across callbacks.

`--reference-tracking-input` replaces preparation/matching record construction
(`0x5c15fc`) after source queries. 5,000 whole calls check full memory and the
callee-saved X25 register, including zero-to-255 noise counts and timestamp
selection. Caller buffers have valid distinct backing. The native noise scan's
flag is subsequently overwritten by the incoming frame flag; write order is
preserved. A zero count reads the halfword immediately before the noise array.

`--reference-tracking-events` replaces gap-based forced closure policy and
irregular timing setup (`0x5c189c`, `0x5c1918`), and contains an adapter for event
history (`0x5c1984`). Event history was already independently replaced by the
lifecycle flag; this is overlapping coverage, not another newly replaced
algorithm. 6,000 whole calls per helper cover callback mutations, sequence wrap,
timing wrap and history byte wrap. The earlier lifecycle hook wins at the shared
history entry in combined runs.

Ruff F passes. Combined batch `detection-process-20261108-01` uses 92 flags and
expects 158 full-suite tests. These remain research adapters with native storage,
initialization and callback scaffolding, not an independent Linux deployment.

The orchestration batch passed 158 tests (480.143 seconds) and all 37,562 saved
frames matched exactly. Source hashes remained unchanged.

## Report coordinate and detected-input batch — 2026-11-08

`--reference-coordinate-policy` replaces aspect conversion (`0x5ea960`),
offset/rotation (`0x5d5450`) and crop/drop (`0x5d54b4`). Each leaf passed 6,000
whole-function oracle calls, including quiet NaNs, infinities and overflow.
Binary32 rounding is explicit after each operation; invalid arithmetic produces
the ARM canonical NaN, while existing NaN operands propagate. Signaling NaNs are
not claimed. Crop policy preserves Y-boundary priority when both axes are outside.

`--reference-weak-reports` replaces noise-band rejection (`0x5b9c0c`), with 5,000
whole calls covering empty reports, both noise-band lookup modes and threshold
counts through 256. Invalid threshold counts and verbose logging use counted
native fallback; input arrays must have valid backing.

`--reference-offset-flow` replaces alignment gates and post-callback coordinate
updates (`0x5b99e4`). 5,000 whole calls check callback order/payload and changes
to axes, configuration and counts. `--reference-detected-flow` replaces detected
report preparation, iteration, stretching dispatch and crop result application
(`0x5b9764`, `0x5b97b4`); 4,000 whole calls include changing report pointers/counts.
Native geometry and region callbacks remain callable and are independently
substituted by the other flags in combined replay.

The redundant history hook in `--reference-tracking-events` was removed:
`--reference-track-lifecycle` already owns `0x5c1984`. The events test now checks
6,000 calls each for its two distinct helpers. This removes overlapping coverage
rather than adding a replacement. Combined batch: `tracker-coordinates-20261108-01`.

The coordinate batch passed 162 tests (486.513 seconds) and all 37,562 saved
frames matched exactly. Source hashes remained unchanged.

## Track-array and split-report batch — 2026-11-08

`--reference-tracking-flags` replaces frame flags and linear prediction in
`InitTrackingFlagsAndPrediction` (`0x5c5714`), with 5,000 whole calls covering
status-specific coordinate sources, noise flags, threshold comparisons and
acyclic track lists. The shared high-noise setter remains a native tail callback.

`--reference-array-close` replaces regular/irregular close gates and post-callback
count, elapsed-time and radius updates (`0x5c585c`). 5,000 whole calls include
callbacks changing counts, next pointers, statuses and tuning pointers.

`--reference-os-report` replaces eligibility, status-result accounting, coordinate
and size scaling/swapping, lift flags and post-report sequence/history updates
in `FillOsReport` (`0x5c5a0c`). 5,000 whole calls compare report bytes, callback
arguments/order and full backing memory, including callback changes to output
pointers, configuration, keep flags and counters. Native list/capacity/logging
scaffolding and split-policy callback sites remain.

`--reference-split-report` replaces split-display gates, gap suppression, previous
report reuse and coordinate translation in `ActivateSplitModeLogic` (`0x5c6620`).
6,000 whole calls cover changes to axes/settings after callbacks, nonboolean
flags and exceptional coordinates. The lifted flag tested before copying an old
report is cached, which matters when old/new flags differ.

`--reference-gap-policy` replaces gap inclusion (`0x5c7388`) and crossing state
(`0x5c72c4`). 7,000 whole calls per helper cover unsigned boundary wrap, halfword
margins, binary32 comparisons, exceptional coordinates, velocity entry thresholds
and clearing the crossing state after leaving a mapped gap.

All focused tests and Ruff F pass. Combined batch `tracker-array-20261108-01`
uses 101 flags and expects 167 full-suite tests. Replay evidence is pending;
synthetic coverage alone does not establish active use by the saved recordings.

## Prepared separation and candidate work — 2026-11-08

The scratch batch `next-separation-20261108` contains tested replacements for:

- Fast-split eligibility and merged report construction (`0x5bfc0c`): 6,000 whole
  calls, including a callback changing the count to zero after entry. Position
  accumulation, reciprocal averaging, bounds and report flags preserve binary32
  staging. Distance/match callbacks and final age conversion remain native.
- False-separation policy (`0x5bfe74`): 6,000 whole calls covering age-byte wrap,
  status exclusions, retry limits and callback changes to counts/configuration.
- Group insertion (`0x5bf4f8`) and detected/tracked index selection, including
  compiler-inlined copies: 4,000 cases per boundary, plus 2,500 whole
  `ProcessSeparationGroups` calls comparing downstream callback payloads.
  The first partial-inline test omitted two required incoming registers;
  corrected version02 passes; version03 adds the whole-function check.
- Candidate routing and nearest eligible track selection (`0x5cc9b4`,
  `0x5c6eb0`): 6,000 whole calls each, with distance ties, NaNs, infinities,
  maximum-float distances and callbacks changing later track eligibility.

These are prepared offline, not yet part of the completed replay checkpoint.

The tracker-array batch passed 167 tests (503.886 seconds), all 37,562 saved
frames matched exactly, and source hashes remained unchanged. Split-gap mode
was disabled on every report call; gap helpers had no replay calls. Their
behavior has synthetic evidence, including a further 6,000-case composed test
with real gap callbacks, not active recorded-gap evidence.

The prepared separation batch is now integrated for combined validation as
`separation-policy-20261108-01`: 105 flags, 173 expected tests, same five saved
recordings. No device action or new recording was required.

The separation-policy batch passed 173 tests (538.812 seconds), all 37,562 saved
frames matched exactly, and source hashes remained unchanged. Active-path counts
are recorded in `separation-policy-coverage-summary-20261108-01.json`.

## Heat input and parser batch — 2026-11-08

`--reference-heat-stitch` replaces paired-frame readiness, heat-plane copies and
noise/flag merging (`0x350b00`, `0x351888`). 3,000 whole calls per function cover
both panel orders, horizontal/vertical placement, dimensions including zero,
noise-count SIMD/tail boundaries and metadata flags. Posture/configuration
queries remain native. Verbose readiness logging uses counted native fallback.

`--reference-raw-heat` replaces well-formed 8-bit full/sparse heat-section input
(`0x337d0c`) and row-stride ingestion (`0x34f0a0`), with 4,000 whole calls each.
Sparse chunk placement preserves the native 288-byte stride. Unsupported formats,
uninitialized configuration, invalid regions and unbounded/malformed sparse
chunks take counted native fallback. No 16-bit conversion coverage is claimed.

`--reference-parser-state` replaces cycle clearing, output flags, touch headers,
topology-filter data and frequency-noise unpacking. 3,000 whole calls per entry
also exercise cycle initialization with the real clear callback. Noise counts
above 16 retain the native error; verbose error logging falls back.

`--reference-firmware-blobs` decodes firmware blob records (`0x33e76c`), skipping
classes nine/ten and reconstructing bounds, age, size and border metadata. 5,000
whole calls include non-finite positions and reversed byte bounds. Counts above
20 or unknown topology use counted native fallback; this is distinct from the
heat-based detector and does not establish Campo-path coverage.

`--reference-receive-flow` replaces receive gates, reset preparation, post-parser
heat ingestion and error bookkeeping (`0x349d60`). 4,000 whole calls cover parser
callbacks changing output pointers, dimensions, regions and errors, with cached
original output kept distinct from the current destination. Logging above one
uses counted native fallback.

`--reference-section-dispatch` replaces section eligibility, presence marking,
iteration bounds and error cleanup in `RunParser` (`0x34cbb4`). 3,000 whole calls
cover direct and virtual member callbacks, callback changes to section headers,
unknown section IDs, empty headers and the native 101st-section error. Callback
ABI dispatch remains native. Logging above one uses counted native fallback.

All focused tests and Ruff F pass. Combined batch `heat-input-20261108-01` uses
111 flags and expects 179 tests. These changes remain emulated substitutions;
initialization, remaining handlers and host interfaces still need independent
integration. A separate first-2,500-frame handler audit identifies active native
auxiliary handlers without changing the fixed-source replay manifest.

The previous separation batch exercised 20,136 group insertions, 20,007 inline
tracked-index selections, 100 false-separation hold updates, 33 radius expansions
and 36,592 nearest-candidate improvements. Fast-split eligibility was checked
9,537 times but never entered the merge branch: merged-report behavior remains
synthetic-only evidence on this corpus.

## Prepared auxiliary fields and host packets — 2026-11-08

The first 2,500 lifecycle replay frames exercised seven auxiliary handlers:
cycle header (4,996 calls), topology (4,996), frequency noise (4,996), gain
clipping (4,996), noise/pen flags (4,996), scan time (4,996) and firmware blobs
(four). This sample does not establish the full-corpus handler inventory.

The follow-up `auxiliary_fields` adapter covers cycle-header, irregular-event,
gain, noise/pen and scan-time records. Each passes 4,000 whole-function oracle
calls, including payload-size/count errors. `touch_auxiliary.py` contains the
portable value decoder, independent of native pointers/offsets; it raises explicit
errors for truncated or unsupported records. Separate portable tests verify these
bounds. The memory adapter still preserves native error codes and logging fallback.

The follow-up `host_packet` adapter uses portable `touch_host_report.py` to pack
31-byte host contacts around the native device-offset query. 4,000 whole batches
cover counts zero through 23 (native rejects above 20), ID 254 angle semantics,
coordinate wrap and callbacks changing source geometry/device metadata. ID/state/X
are cached before the offset callback; the remaining geometry/device data is read
afterward. Packet formatting is distinct from higher-level report routing.

`Reporter::SendTouchReports` (`0x395b60`) decompilation timed out at both 60 and
180 seconds. Disassembly identifies enable/input/screen gates, optional stitched
region selection, a per-contact FillTouchReport loop, device lookup, batch callback
and post-callback count accounting. These remain native orchestration; the formatter
leaf already has independent coverage. Do not count a decompiler timeout as a
behavioral failure or replace this wrapper merely to increase hook counts.

The heat-input batch passed 179 tests (585.638 seconds), all 37,562 saved frames
matched exactly, and source hashes remained unchanged. The auxiliary/host batch
is now integrated for validation: `auxiliary-host-20261108-01`, 113 flags and
182 expected tests.


## Auxiliary/host checkpoint and portable input components — 2026-11-08

Combined `auxiliary-host-20261108-01` validation completed: 182 tests pass in
559.682 seconds, all five recordings match on 37,562 complete output frames,
and the runner's before/after source assertion passes. This includes 113 active
replacement flags. Evidence: `auxiliary-host-replays-20261108-01.log`,
`auxiliary-host-sources-20261108-01.json`, the five corresponding verification
JSONs, and `touch-auxiliary-host-full-tests-20261108-01.log` under
`artifacts/touch-re-work/`.

After that source freeze ended, the standalone input components were added:

* `touch_packet.py` decodes complete supported touch envelopes and auxiliary
  records into values. It handles topology, frequency noise and firmware blobs
  alongside the earlier fixed-field decoder. Telemetry (section 86) is retained
  byte-for-byte, without interpretation. IDs above 128 are explicitly reported
  as skipped; unsupported lower IDs and malformed/truncated records fail.
* `decode-touch-capture.py` validates a saved capture and writes exclusive-created
  JSONL with capture/descriptor hashes, decoded packets and a completion footer.
  `--summary-only` validates every packet while emitting just metadata/counts.
* `touch_panel_pair.py` independently checks paired-cycle readiness and stitches
  heat/noise/status values. Callers supply geometry, panel order, orientation and
  storage. Noise merging uses the destination's count and presence flags equal
  to one; readiness accepts nonzero flags. Horizontal copying retains the native
  row-count byte length. The API bounds storage and accepts at most sixteen
  noise values; it does not reproduce malformed native memory accesses.

The standalone decoder processed all **75,097 touch-family packets** from all
five saved recordings: 75,060 heat packets and 37 auxiliary-only packets.
Evidence: `portable-touch-packets-20261108-02.json`. The full-corpus inventory
also found eleven telemetry records missed by the earlier short handler audit.
Two portable decoder tests and 3,000 cases for each of topology, frequency noise
and blob decoding passed. Two pairing tests passed (3.869 seconds), including
3,000 randomized whole-native readiness/stitch comparisons of return values and
all allocated state. These cover both orientations, panel order/vertical flip,
zero geometry, matching/mismatched cycles and noise/status presence/counts.
Evidence: `portable-panel-pair-tests-20261108-01.log` and the retained scratch
packet-oracle logs. Ruff F passes for the integrated files.

These seven new files were added **after** the 182-test frozen-source checkpoint.
Their focused tests and full packet decoding are separate evidence; they are not
retroactively included in its source manifest. Pairing primitives still require
stateful packet application and profile selection. Detection/tracking orchestration,
ABI/storage initialization and host integration remain incomplete. No device
changes, new recordings, deployed precision fix or pen-completion claim.


## Stateful portable panel input — 2026-11-08

`touch_panel_stream.py` now applies decoded cycle/noise/status records, resets
per-packet presence flags, retains payload storage, ingests heat rows and invokes
the independent pairing/stitching functions. Geometry and posture are explicit
caller inputs. State updates are atomic on invalid input; repeated cycle numbers
are not deduplicated. It deliberately does not route unpaired/forced contact passes,
interpret telemetry, apply firmware blobs to detection, or select profiles.

The complete five-recording sequence passed comparison against native parser,
readiness and stitching calls on **75,097 packets and 37,530 stitched pairs**.
After every packet, both panels' active heat storage, readiness/cycle fields,
noise arrays/counts/presence and status bytes/presence match. The comparison uses
the same flat-open Zeta setup as the earlier replay. These 37,530 paired inputs
are distinct from the 37,562 final output frames, which also include fallback
passes. Evidence: `portable-panel-stream-oracle-20261108-02.{json,log}` and its
retained checker. First checker revision compared beyond the actual plane into
native metadata; revision 02 bounds the heat comparison to configured rows.
That was a validation-boundary error, not a discovered packet mismatch.

Two portable sequence tests cover cycle rollover, missing/auxiliary-only input,
repeated cycles, metadata persistence and rejection without state mutation.
The earlier integrated packet/pair test selection passes 14 tests in 24.239 s
(including existing parser/pen tests selected by `test_touch_p*.py`). Ruff F passes.
`portable-input-sources-20261108-01.json` records the integrated input sources;
the 182-test combined checkpoint remains the last full-suite run.

Next standalone boundary: compose the existing scan/grouping/moment helpers
with ordinary owned label/blob storage. The current adapters still obtain this
state from native memory; removing that dependency is necessary before a full
standalone detector can run. No new physical input is needed at this boundary.


## Owned component storage checkpoint — 2026-11-08

`touch_components.py` composes the existing raster scan, grouping, moment and
label-resolution functions with owned labels, link pairs and component records.
It keeps partial capacity-error state and the native eligibility/count semantics.
It contains no native pointers or device tuning coefficients. 3,000 randomized
scan/merge oracle cases pass, alongside portable storage/lifecycle checks.

The read-only full-recording audit compares scan returns, labels, written pairs,
component records, counters and neighbor scratch state; merge checks cover active
root entries, cleared pairs, component updates and eligibility/max-cell outputs.
All **203,901 scans and 203,901 merges** match native execution: lifecycle 38,175;
inward starts 25,246; history starts 20,982; paired motion 79,113; palm/three-contact
40,385. These counts include nested topography scans, not just initial segmentation.
All 37,562 host output frames also match. Sources stayed unchanged during the
batch (`portable-components-sources-20261108-01.json`). Full suite: **192 tests in
504.212 seconds**, `touch-portable-components-full-tests-20261108-01.log`.

The audit initially compared all 256 root bytes even where the native temporary
root allocation overlaps subsequent blob storage. It now compares the valid root
range through the configured label capacity and checks blob storage separately.
The 2,500-frame corrected prefix (`portable-components-audit-20261108-04`) passed
12,279 scans and merges before the full-corpus run. Earlier failed checker logs
are retained; they do not indicate a component-result mismatch.

## Prepared composed segmentation and topography — 2026-11-08

`touch_segmentation.py` combines noise threshold selection, owned initial scanning,
label merging/eligibility and pixel/label error policy. `SegmentationProfile` holds
caller-supplied tuning and encoding; no private coefficient table is embedded.
`touch_component_features.py` runs repeated owned scans for topography, preserves
untouched feature levels on early failure and exposes the otherwise swallowed
native scan error. Native detector/feature orchestration remains the oracle.

Composed oracle checks pass 2,000 whole initial-segmentation cases and 2,000 whole
topography cases. Segmentation fixtures cover strong boundary contacts and weak
interior contacts: arbitrary weak synthetic signals at the physical boundary can
make native unsigned neighbor addressing escape allocated heat storage, so those
inputs are outside the supported domain. Portable code rejects out-of-storage
reads instead of imitating an unchecked access. Noise cutoffs remain binary32.

The topography composition also exercises one-column blobs. Label-neighbor
indexing must use bounded **linear offsets**, allowing a past-row column to name
the next row's first element, as native does. A focused regression verifies this;
physical heat coordinates remain separately bounded. Eight focused tests pass
in 5.539 seconds (`portable-segmentation-focused-tests-20261108-01.log`).
The recording prefix compares 2,496 complete initial segmentations and 3,261
complete topography calls with no mismatch (`portable-segmentation-audit-20261108-01`).

These changes were integrated after the 192-test freeze. Current pending batch:
`portable-segmentation-20261108-01`, expected **197 tests**, plus full-recording
read-only composed-stage audits. No new replacement flags or device changes.
Next integration work connects decoded packet/panel state to segmentation while
keeping profile provenance and remaining feature/tracker state explicit.


## Composed segmentation checkpoint and independent frontend — 2026-11-08

Full suite passes **197 tests in 535.721 seconds**. Composed-stage audits pass
**37,530 initial segmentations and 55,457 topography calls** across all five
recordings, with no topography scan errors. All 37,562 output frames remain exact
and `portable-segmentation-sources-20261108-01.json` stays unchanged during the
batch. Evidence: `portable-segmentation-*-20261108-01-audit.json`, verification
JSONs and `touch-portable-segmentation-full-tests-20261108-01.log`.

`touch_frontend.py` connects independent decoding/panel state to initial
segmentation. It consumes packets from its own capture iterator, uses an explicit
external `SegmentationProfile`, merges frequency noise by the recovered maximum
rule, and supplies the untouched padding row for this vertical full-frame profile.
It does not consume native per-frame heat, labels, noise, or scratch state.

The independent frontend matches all **37,530 paired component outputs across
75,097 packets**, including input heat/cycle/noise, threshold, labels, roots,
component moments/bounds/counts/states and active counts. It does not run the later
feature passes that also modify neighbor scratch: **487 final scratch-vector
comparisons differ**, although all checked component outputs match. Per-capture
scratch differences: lifecycle 137; inward starts 153; history starts 156; paired
motion 14; palm/three-contact 27. This is deliberately recorded as an internal-state
limitation, not relabeled as whole-pipeline equivalence. Evidence:
`portable-frontend-*-20261108-01-audit.json`, batch source manifest and logs.
The first prefix stopped on that scratch difference at packet 106; revision 02
then measured component outputs and scratch separately (55 differences in the
2,500-frame prefix). Full-corpus source hashes remained unchanged.

`segment-touch-capture.py` now runs this initial-component frontend with ordinary
Python and an external research profile, without Unicorn or a vendor library.
It writes exclusive-created JSONL with capture/descriptor/profile hashes and a
completion footer; `--summary-only` still validates the entire capture. The host
CLI lifecycle run processed 14,756 packets/7,371 pairs, yielded 10,280 active
components and reported zero segmentation errors. Its output is **components,
not Android contacts or tracking IDs**. Unpaired/forced contact passes are omitted.

The private fixture `portable-segmentation-profile-20261108-01.json` was exported
from stored Zeta topology 2 initialization, with neutral alignment and zero
pen/posture input. It is an external research artifact, not a redistributable
profile or portable-source coefficient table. The exported geometry is 30×42,
formed from two 30×21 panels. Other formats/postures remain outside the frontend's
validated scope. The frontend/CLI and its portable test were integrated after
the 197-test freeze.

## Prepared owned feature extraction and ellipse-roundoff regression — 2026-11-08

The next composed stage uses owned components with existing border/radius,
covariance/peak, short/long-saddle, topography, halo and ellipse primitives.
Palm/pen context remains an explicit input. The first 2,500 lifecycle output frames
pass 2,496 complete native feature-stage comparisons covering 3,274 component
records (3,266 normal active blobs), including final neighbor scratch.

Broader synthetic feature tests exposed a previously excluded binary32 case:
near-isotropic covariance `(45.44993209838867, 45.44993591308594,
-1.1920928955078125e-07)` with signal sum `11.922015190124512` and 49 cells
rounds the ellipse discriminant slightly negative. Native ARM FSQRT/FMAX propagate
a quiet NaN; the earlier helper raised `ValueError`. `touch_shape.py` now preserves
that native NaN behavior. A direct partial-native regression compares all blob
bytes, including NaN bits, and all three shape tests pass in 1.241 seconds.
This is a research parity fix, not a device precision change. Expanded feature
validation is still pending; retain the failed/revised synthetic logs as evidence.


## Owned features integrated; classification prepared — 2026-11-08

Owned feature extraction passes its portable single-peak/pen-rejection test and
1,500 synthetic whole-stage cases in 3.841 seconds, including edges, large-contact
routing and overflow. The synthetic wrapper must return inside emulated code so
the audit return hook executes before StockRuntime's stop sentinel. The earlier
revision reached the sentinel first, left comparisons pending and correctly
failed its nonzero-comparison assertion; it was not counted as a passing oracle.
Field comparisons now compare packed bytes so quiet NaN payloads are checked.

The full native-stage feature audit passes **37,530 calls** and **60,322 component
records**, comprising 55,736 normal active and 1,518 large records; remaining
records are inactive/merged. No recorded rejection or overflow occurs; those
branches are covered synthetically. All 37,562 host frames remain exact and the
source manifest is unchanged (`portable-owned-features-20261108-01`).
`touch_owned_features.py`, its private oracle helper and two tests are integrated.
The ongoing combined 113-flag replay and full suite are `owned-features-20261108-01`
with **201 expected tests**; do not mark that combined checkpoint complete yet.

The next classifier composition is prepared in scratch. Owned feature records feed
the existing feature assembler, four quadratic score models and override rules;
outputs retain numeric score indices rather than invented class semantics. All
model coefficients remain caller supplied. 2,000 whole-classifier synthetic cases
pass, including inactive blobs, occupied-row masks, palm/high-noise context and
NaN ellipse inputs. A separate 2,000-case whole-score oracle confirms masked NaNs
are ignored while unmasked NaNs propagate; the scratch likelihood helper now
permits these NaN features while still requiring finite models and rejecting
infinite inputs. This likelihood change is not integrated during the current
source freeze.

The classifier prefix passes 2,496 complete classifications and 3,266 scored blobs,
as well as the preceding owned feature comparisons. Full recording classifier
batch `portable-owned-classifier-20261108-01` is running with scratch files frozen.
The concise standalone command guide is [touch-standalone-input.md](touch-standalone-input.md).


## Owned-feature combined checkpoint; classifier/store integrated — 2026-11-08

The `owned-features-20261108-01` combined checkpoint is complete: **201 tests in
654.898 seconds**, all **37,562 complete output frames exact** with all 113 flags,
and unchanged source manifests. This includes the ellipse-roundoff parity fix.
The separate native-stage feature audit also completed as documented above.

The full classifier audit passes **37,530 calls and 57,254 scored blobs**, including
the preceding owned feature stages, across all five recordings. Outputs remain
exact and its scratch/tools source manifest is unchanged. Its portable test and
2,000-case native classifier oracle pass; the NaN-score pair adds two more tests.
`touch_owned_classifier.py`, profile/oracle helpers and the NaN-tolerant feature
handling in `touch_likelihood.py` are now integrated.

`touch_detection_store.py` owns 48 recovered 604-byte detection-track records.
It composes opening, update/history rotation, status accounting, type assignment,
streak counters and force-OTFC policy. It has typed snapshots but deliberately
retains the existing independent byte-record schema for those established helpers;
no native pointers or emulator objects are stored. Five thousand mixed operations
compare all 48 native records plus allocated/active counters and OTFC aggregates
after every operation. Both tests pass in 1.103 seconds, including open/update/
close/reuse without native code. Matching, class-transition policy and frame
scheduling remain caller responsibilities.

`encode_detection_blob` connects owned feature/score values to these record helpers.
A native recording prefix compares **all 176 bytes** of each blob after classification,
not only selected fields: 2,496 calls and 3,274 records pass. Full-record audit batch
`portable-detection-records-20261108-01` is pending. Combined replay/full suite
`owned-classifier-store-20261108-01` is also pending: **207 expected tests** and
113 substitution flags. Source files remain frozen during these jobs.

An independent packet-to-feature/score prototype is being prepared with a separate
private external profile. It now carries topography's neighbor scratch into the
next segmentation. Its ordinary-touch validation explicitly requires inactive
palm/pen context; the palm/three-contact recording has 2,141 native active-palm
frames, so that context cannot be silently assumed absent there. Recovering the
controller that supplies those states remains work, not a reason to collect a
fresh recording yet.


## Independent feature frontend and owned matching — 2026-11-08

The scratch packet-to-feature frontend now carries feature/topography vectors
into the next segmentation. Four complete recordings with inactive palm/pen
context pass independent packet ingestion through complete 176-byte feature and
score records, occupied rows and scratch state: lifecycle 7,371 pairs,
inward-starts 7,105, history-starts 5,802 and kalman-pair 11,733. That is
64,057 packets, 32,011 paired frames and 44,141 complete component records.
The native host outputs in the corresponding read-only audits also match all
32,041 frames. `portable-feature-frontend-batch-20261108-01.log` records all
four verifications and unchanged source hashes; the matching source manifest
includes the scratch implementation and external private profile. This resolves
the scratch difference for these four recordings when feature passes run.
Palm-three remains excluded from this independent composition because its
changing palm context must be derived by a controller, not assumed inactive.

The host-only feature CLI completed lifecycle without Unicorn/vendor loading:
14,756 packets, 7,371 classified frames, 10,280 scored blobs. Evidence:
`standalone-feature-lifecycle-summary-20261108-01.jsonl`. Context is explicitly
fixed by CLI options, not inferred. The private feature profile remains a
research artifact, not redistributable source.

The five-recording complete detector-record audit also finished with unchanged
sources (`portable-detection-records-batch-20261108-01.log`). This checks record
encoding with native stage context; it is separate from the independent frontend.

Next matching work is isolated in `next-detection-matching-20261108` while the
207-test combined checkpoint runs. Widening the Hungarian solver's explicit
bound from 32 to 48 passes 1,500 native full-workspace/tie-order cases at sizes
33, 34, 40, 47 and 48, plus exhaustive small-matrix optimality tests (2 tests,
4.564 seconds). The owned matcher composes eligible-record selection,
quantization, costs, assignment and detection-store open/update/unmatched
operations. A further 1,500 stateful whole-native matching calls compare every
byte of all 48 detector records and both allocation counts (1 test, 4.725
seconds). These include empty frames, holes, replacement and capacity cases.
Evidence: `detection-matching-solver48-tests-20261108-01.log` and
`detection-matching-owned-tests-20261108-01.log`. This is not yet a full-recording
owned matcher audit or complete detector class/palm/tracker integration.


### Owned matching complete-recording audit

`portable-matching-batch-20261108-01.log` verifies all five recordings and unchanged
source hashes. The owned matcher matches every byte of all 48 track records,
active/allocated counts and OTFC aggregate state after 37,530 whole native calls.
Actions: 516 opens, 56,737 updates, 385 unmatched rows and one replacement (in
palm-three). All 37,562 host frames remain exact. Native entry track/class state
is supplied explicitly at each call; this does not claim independently evolving
classification or final contact tracking. The integrated frontend/matcher
checkpoint is running 209 tests plus the 113-substitution combined replays.

### Owned palm lifetime and postprocessing scratch

`next-owned-palm-state-20261108` owns both 2,808-byte palm maps, decay and sequence
lifetime, plus track retirement and palm/proximity bookkeeping. The bookkeeping
retains recovered list/sequence overlap rather than silently discarding writes.
Two palm tests pass in 3.278 seconds, including 10,000 native sequence steps and
rollover; 3,000 whole postprocessing cases pass in 1.532 seconds. Evidence:
`owned-palm-state-tests-20261108-01.log`, `owned-postprocess-tests-20261108-01.log`.

A persistent-state audit of palm-three passes 5,519 decay/advance/postprocessing
cycles, 2,379 map writes and 135,971 cell writes. State initializes once per native
object; native classified tracks, labels and pen/source context are explicit
inputs. All 5,521 host frames remain exact. Artifacts:
`owned-palm-state-palm-three-20261108-01-audit.json` and corresponding verification.
This run did not have an automatic before/after source-hash assertion; source
files were left unchanged throughout it. It does not make the complete palm
frontend independent of classification yet.

`next-owned-detection-evidence-20261108` composes owned-record relief rectangles,
likelihood adjustment and direct/history transition decisions. 2,000 scenarios
compare complete records and both transition results against native calls (1
test, 3.675 seconds, `owned-detection-evidence-tests-20261108-01.log`). Integration
and full-recording composition remain pending while the 209-test freeze runs.


### Owned class pass and unmatched/tap integration

The complete class pass composes relief evidence, direct/history transitions,
application gates, uncertain cleanup, forced overrides, rectangle refresh and
palm callbacks. It preserves the candidate carried between native track visits.
A 1,000-scenario whole-native test passes in 2.858 seconds. Uncertain cleanup also
has 5,000 complete-record cases (1.227 seconds). Full five-recording class audits
pass all 37,530 calls and 57,511 track visits, six palm queries, 2,379 palm writes
and 135,971 cell writes, with unchanged source hashes and all 37,562 host frames
exact. Evidence: `owned-classification-batch-20261108-01.log`, per-recording audit
and verification JSONs, and `owned-classification-tests-20261108-01.log`.

Owned unmatched/tap traversal passes 2,000 native scenarios (1.258 seconds),
including retained taps, history rejection, counts and palm-gate updates.
Nonempty initialized histories remain the tap helper's explicit domain. Native
class/track entry state and configuration are still external to these isolated
whole-stage audits. `owned-state-batch-20261108-01` now checks unmatched/tap and
persistent palm/postprocessing across all recordings; `touch-owned-state-full-tests-
20261108-01.log` is the integrated 216-test run. Portable modules embed no private
configuration tables. No new flags were added to the 113-substitution replay.


### Detector report and postprocessing composition

The 216-test integrated state suite passes (540.400 seconds). All five
`owned-state-batch-20261108-01` audits verify with unchanged source hashes and
37,562 exact host frames. Owned per-frame preparation additionally passes 2,000
whole-native cases (1.804 seconds): track flags/palm aging, pending counters,
noise and persistent palm maps/lifetime.

Owned report assembly passes 1,500 whole-native cases (2.623 seconds), including
split peaks, history consumption, held contacts, output limits and counter/status
updates. Full audits (`owned-detector-reports-batch-20261108-01`) pass 37,530
calls, 53,702 tracker-input reports and nine palm queries, with unchanged sources
and all 37,562 host frames exact. These still use explicit native entry state.

Owned grip/terminal/suspension/padding composition passes 2,000 native cases
(2.414 seconds), with pen/proximity/output callbacks excluded in that focused
test. Whole proximity propagation passes 2,000 cases (2.684 seconds). Whole
pen rejection, angle learning and histogram bookkeeping passes 2,000 cases
(1.444 seconds), including enabled pen cases absent from the touch corpus.
These are integrated in `touch_detector_post.py` with report assembly and
close-contact grouping. The complete postprocessing audit is
`composed-detector-post-batch-20261108-01`: all 37,530 calls and 53,702 reports
match. The 221 integrated tests pass in
`touch-detector-post-full-tests-20261108-01.log` (553.063 seconds).

The composed postprocessing oracle compares the native 35-report storage region
separately from pen metadata later in the frame; oversized report counts are
explicitly outside that audit domain. Standalone report assembly has larger owned
storage and separate synthetic boundary coverage. Close grouping rejects pair
counts for which the native byte-index loop would not terminate. No claim of a
fully independent packet-to-host pipeline or deployed precision fix is made.


## Continuous detector state and single-touch handoff (2026-11-08)

`persistent-detector-corrected-verification-20261108-02.json` records all five
continuous-state audits: 37,530 heat calls, 53,702 tracker-input reports, and
seven handoffs (four inward-starts, three history-starts). Tracks, component
labels, blob records, palm maps/lifetimes, pending state and detector-owned
report fields match. Downstream-written report coordinates at offsets 8–15
are excluded. Native initial state is imported once per recording; subsequent
heat/context and handoff inputs remain explicit oracle inputs. This does not
establish independent raw-packet-to-host processing.

All 37,562 native replay host frames remain exact. The initial revision-02
batch failed during output verification because three baseline filenames used
02 instead of 01; this was not a detector mismatch. Four finished outputs were
verified against the correct baselines, the unstarted palm job was completed,
and every source hash matched the original snapshot before further edits.
The failed batch log is retained alongside corrected verification records.

The earlier continuous audit exposed external state mutation on inward-starts
and history-starts: a single-touch firmware report seeds detector track zero
outside the normal heat call. `touch_single_transition.py` reproduces this
seed in 2,000 whole-native comparisons. The now-integrated
`touch_detector_pipeline.py` carries detector state across calls and accepts
this explicit transition. `touch_detector_profile.py` loads external private
configuration and initial state; it embeds no captured tuning coefficients.

`touch_single_handoff.py` models the downstream eligibility gate. It consults
the head of the active tracker list only when source is single-touch: accepted statuses
2/3 require no pending flag; status 1 requires mode 2 or a border indication,
and report eligibility. Otherwise shared state remains unchanged. Its oracle
test covers 1,296 combinations plus an absent slot. Thus firmware class 8 alone
is not a general handoff rule. Independent tracker feedback, packet routing,
and host output integration remain outstanding.


## Packet-fed detector audit (2026-11-08)

`packet-detector-batch-20261108-01.log` passes all five recordings and confirms
unchanged source hashes. `touch_detector_input.py` derives paired heat, noise,
sequence and retained scan windows from all 75,097 saved packets. A single
explicit private profile initializes the detector; native initial-state reads
are no longer used for each recording. All 37,530 paired detector calls match
the same internal-state/report checks as the continuous-state audit above.
The explicit inactive-pen/posture context remains a profile assumption, and
seven downstream handoff events still come from the oracle. All 37,562 native
host replay outputs remain exact; this is not independent host generation.

A further packet check reconstructs every handoff's detector-consumed report
field, sequence and border history. Five accepted events use firmware class 8
and two use class 1; some class-8 packets do not cause an accepted handoff.
`packet-derived-handoff-verification-20261108-01.json` records this result.
Acceptance and the shared flag remain downstream tracker feedback.


## Library-free detector replay with explicit feedback (2026-11-08)

The standalone detector ran all five captures using packet-derived heat, noise,
scan windows, firmware report fields and border history. The only dynamic
external handoff inputs are acceptance at a capture packet index and the shared
flag. `standalone-detector-derived-handoff-verification-20261108-02.json`
compares every detector row and footer against revision 01, which used complete
native handoff reports: all rows match, covering 37,530 paired frames and
53,702 detector reports. The command runs on host Python without loading the
vendor library or emulator. Its 52-byte outputs zero coordinates at offsets
8–15, which belong to subsequent tracker processing; they are not host events.

The integrated packet-detector suite passes 224 tests in 581.861 seconds.
The separate firmware-report decoder additionally passes 2,000 whole-native
cases (`owned-firmware-reports-tests-20261108-01.log`, 0.817 seconds), covering
retained storage, ignored classifications, border metadata and exceptional
coordinates. These tests complement rather than supersede the earlier
113-substitution combined replay checkpoint.


## Owned downstream tracker storage and admission (2026-11-08)

`touch_tracker_store.py` owns twenty track records, history lists, active-list
order, IDs and opening counters. Complete initialization clears history and
composes the existing field policies. Admission applies capacity and edge
rules, initializes the selected free slot, handles ID wraparound and appends
to the active list. Native pointers/deque internals are replaced with Python
storage. Focused validation passes 3,000 whole initialization cases (including
nonempty histories) and 1,500 whole admission cases; all nine admission reasons
are covered (`owned-tracker-store-tests-20261108-04.log`, 1.351 seconds).

All five complete recording audits pass: 327 admission calls,
320 openings, unchanged source hashes and all 37,562 host outputs exact
(`tracker-store-batch-20261108-01.log`). These are per-call audits supplied with
native entry state, not a persistent standalone tracker.

`touch_tracker_prepare.py` adds linked-track prediction, frame flags and the
handoff feedback gate over owned storage. It passes 2,000 native cases,
including reordered active lists and empty lists. The high-noise test uses
storage slot zero's velocity, whereas handoff eligibility uses the active-list
head. The preparation/gate corpus audit passes all five recordings: 37,773
preparation calls, 53,972 track visits and 37,562 feedback checks, with exactly
seven accepted handoffs (`tracker-prepare-batch-20261108-01.log`).

After integration, all four newly added firmware/tracker tests pass in
`owned-tracker-integrated-tests-20261108-01.log`. The last complete suite remains
224 tests; these four focused tests bring the discovered suite to 228 without
claiming a new complete-suite run. Matching, update/filter/history composition,
final reporting, and feedback timing still need persistent tracker integration.


## Owned tracker closure and position/history application (2026-11-08)

`touch_tracker_close.py` composes per-track closure decisions across the active
list, carrying the changing active count between tracks. It includes irregular
input grace and elapsed/radius updates. Two thousand complete native array
comparisons pass with all ten decision reasons covered
(`owned-tracker-close-tests-20261108-02.log`, 0.961 seconds). Full five-recording
closure audits pass with unchanged source hashes and exact host outputs in
`tracker-close-batch-20261108-01.log`.

`touch_tracker_position.py` owns forward candidate application, backward history
consumption, virtual-area holds, status changes and raw eight-byte history
samples. Five thousand complete native comparisons pass, including all four
routes and empty/nonempty histories (`owned-tracker-position-tests-20261108-01.log`,
1.020 seconds). All five recording audits pass in
`tracker-position-batch-20261108-01.log`, again with unchanged sources and exact
host output. These retain explicit native entry state at each audited boundary.

The expanded 230-test suite passes in
`touch-owned-tracker-full-tests-20261108-01.log` (608.044 seconds). Complete owned tracker report
assembly (including native split/gap callees) passes 2,000 focused cases, and
composed position/report/handoff postprocessing passes 1,500 whole-native cases.
Their recording audit is running separately before integration. Persistent
matching and motion updates remain necessary for independent tracker feedback.


## Composed tracker postprocessing (2026-11-08)

Owned report assembly combines status/eligibility, axis swapping, scaling,
split-display gap crossing/suppression/reuse, lift flags, report limits and gap
counters. It passes 2,000 whole-native tests, with the native split/gap callees
running normally rather than stubbed (`owned-tracker-reports-tests-20261108-01.log`,
1.374 seconds). Combining this with owned position/history correction and the
handoff gate passes 1,500 whole-native postprocessing cases
(`owned-tracker-post-tests-20261108-01.log`, 1.601 seconds).

All five full-recording composed audits pass: 37562 postprocessing calls,
53710 tracker reports, 7 handoff events and
117 history samples on entry. Source hashes remain unchanged
and all 37,562 host replay frames remain exact
(`tracker-post-batch-20261108-01.log`). The audit supplies native entry state;
this is not yet a persistent independent tracker.

The next owned motion prefix composes report ingestion, prediction error and
speed, bounded distance history, separation/IIR selection, area averaging and
reported-position/velocity updates. It passes 3,000 native entry-to-history-boundary
cases (`owned-tracker-motion-tests-20261108-01.log`, 1.000 seconds) and a 200-frame
lifecycle replay prefix. Whole recordings are the next validation step.


## Motion, history and Kalman composition (2026-11-08)

The motion prefix passes all five recordings: 53,216 updates with exact track
bytes and input-report mutations (`tracker-motion-batch-20261108-01.log`).
The 230-test full suite passes in 608.044 seconds; later integrated report/post
and motion tests also pass as three focused tests in 3.740 seconds. New tests
added after that complete-suite checkpoint are not retroactively included in it.

`touch_tracker_history.py` passes 4,000 whole-native preparation cases (5.255
seconds), including raw queue contents and native storage growth, and all five
full-recording audits (`tracker-history-batch-20261108-01.log`).
`touch_tracker_kalman.py` composes velocity buckets, regional SNR selection,
index lookup, covariance initialization and both axis updates. It passes 4,000
whole-native cases (1.325 seconds), and all five recorded stage audits in
`tracker-kalman-batch-20261108-01.log`.

`touch_tracker_jitter.py` adds complete region/table selection to owned jitter
filtering and passes 4,000 whole-native cases (1.016 seconds). A complete matched
track-update composition now includes ingestion, motion, history, match radius,
IIR/jitter, Kalman and final report eligibility. Its first 200 lifecycle frames
pass; the complete five-recording audit is running before integration.
Native entry state remains explicit for these tracker audits. Independent
persistent matching/orchestration and raw-packet-to-host integration remain.


## Complete matched-track update (2026-11-08)

`touch_tracker_update.py` composes ingestion, motion, backward-history
preparation, matching radius, IIR and jitter, complete Kalman updates, status
reset and final report eligibility. All five whole-function recording audits
pass: 53216 calls, 67 history samples on entry and
117 samples on exit. Native record bytes, input-report mutations
and complete logical history contents match. Source hashes are unchanged and
all 37,562 host replay frames remain exact (`tracker-update-batch-20261108-01.log`).
These still use explicit native entry state per update; matching and persistent
orchestration are the next boundary.

`touch_tracker_retirement.py` owns status changes, cleanup, old-track list
retirement and forced closure. Two thousand cases per operation (6,000 total)
pass complete native comparisons (`owned-tracker-retirement-tests-20261108-01.log`,
1.499 seconds), including list order and byte-counter wraparound. Retirement
preserves history until a subsequent initialization clears it; old-track removal
also preserves the already-accounted active count. No device changes were made.


## Complete matching effects (2026-11-08)

`touch_tracker_matching.py` owns nearest-track selection, matching policy and
complete update/close/open/account effects. All five whole-function audits
pass: 106806 boundary calls, with exact records, logical histories, list
order, counters and input reports. Nested nearest-selection and single-match
calls are counted separately; this is not a distinct-contact count. All
37,562 host frames remain exact and source hashes stayed unchanged
(`tracker-matching-batch-20261108-01.log`). Actions: {'open': 270, 'add': 86529, 'account': 20007}.
Nearest selection also passes 3,000 generated native cases, including equal
distance ties, linked-list ordering and ineligible tracks (0.914 seconds).
These checks still start from native entry snapshots; continuous owned
tracker state and independent group orchestration remain to be composed.


## Complete unmatched-track pass (2026-11-08)

`touch_tracker_unmatched.py` owns stable nearest eligible report selection,
source-one accounting and closure for unmatched tracks. All five recording
audits pass: 32294 calls; actions {'close': 121, 'account': 20007}.
Records, histories, linked order, counters, reports and the matching buffer
match exactly. All 37,562 host frames remain exact and source hashes were
unchanged (`tracker-unmatched-batch-20261108-01.log`).
A 600-frame lifecycle prefix also passes continuous owned tracker storage,
with one initial state import and 5,750 entry/return comparisons. Full corpus
validation of continuous storage is next; operation routing and input
configuration still come from native orchestration.


## Continuous owned tracker state (2026-11-08)

The revised full corpus audit passes with **5 initial store imports**
(one per recording), **427512 entry/return state comparisons** and
**53906 assembled tracker reports**, including intermediate irregular
reports. All 37,562 final host frames remain exact and source hashes are
unchanged (`tracker-persistent-batch-20261108-02.log`).

State is retained across preparation, matching, closure, history/filter updates,
reporting and retirement. Later native snapshots are assertions only, never
state inputs. The first batch correctly stopped on missing irregular reporting
and false-separation effects; both are now explicitly composed. The new owned
false-separation helper also passes 4,000 full native state comparisons in
0.945 seconds. Native operation routing, detector-to-tracker input preparation,
configuration/context and shared output gap counters remain external inputs.
This is continuous owned storage, not yet a library-free raw-to-host replay.


## Owned separated-contact orchestration (2026-11-08)

The complete group composition passes all five recording audits: 32294
passes over 9548 groups. It selects group members, handles single matches
and fresh detections, constructs fast-split merged reports, holds false
separations, solves quantized Hungarian assignments and applies complete tracker
effects. Actions: {'open': 65, 'add': 19903, 'false-split-held': 78, 'close': 4}.
Records, histories, order, counters, input reports and matching buffers are
exact; host replay remains exact and source hashes are unchanged
(`tracker-groups-batch-20261108-01.log`). Group insertion and merged reports
also pass 6,000 generated native cases in 1.040 seconds.
The complete detected-routing/matching/reporting composition passes a
2,000-frame lifecycle prefix; its full corpus audit is running.


## Complete matching and reporting orchestration (2026-11-08)

`touch_tracker_routing.py` composes detected routing, group insertion, unmatched
handling, separated-group processing and complete postprocessing. All 37562
recorded whole-function calls pass with 53710 tracker reports, exact full
store state, histories, reports, matching buffer, shared feedback and gap
counters. All host frames remain exact and source hashes are unchanged
(`tracker-routing-batch-20261108-01.log`). Actions: {'close-all': 5268, 'open': 327, 'add': 53216, 'close': 125, 'group': 20136, 'account': 20007, 'false-split-held': 78}.
Its continuous-store composition passes a 2,000-frame prefix and is undergoing
full corpus validation. Detector-to-tracker coordinate preparation now passes
a 600-frame prefix with retained crop state; its complete audit follows.


## Continuous composed matching (2026-11-08)

Complete matching/report routing now runs on the retained owned store, with
5 initial imports and 226220 entry/return comparisons across all five
recordings. Every 37562 matching pass, 211 irregular pass and
53906 intermediate/final tracker reports match; all 37,562 host frames
remain exact (`tracker-composed-batch-20261108-01.log`). Native code no longer
supplies individual match/open/close/group decisions to this audit. Frame
preparation inputs, configuration, detector reports, shared source/context and
gap-counter inputs still enter through the private adapter.


## Continuous detector-to-tracker preparation (2026-11-08)

`touch_tracker_detected.py` owns coordinate conversion, aspect mapping, regional
offsets/rotation, stretching, crop/drop and weak-contact noise rejection. All
37562 preparation calls and 53734 incoming reports pass the five recording
audits, with crop state imported once per recording and then retained. Source
hashes stayed unchanged and all host replays are exact
(`tracker-detected-batch-20261108-01.log`). The main tree now includes these
components and the composed matching APIs. The full-suite checkpoint is
239 tests in 615.493 seconds; the two new group-input tests are additional
focused validation, not retroactively part of that full-suite result.


## Owned tracker input construction (2026-11-08)

`touch_tracker_frame.py` creates pointer-free preparation and matching records
from explicit general-frame metadata. All 37562 full native calls pass across
the five recordings, plus 3,000 generated cases covering source enums, regular
and irregular intervals, zero/one/many regional counts and noise thresholds
(0.522 seconds). Native pointer routing is checked separately and removed from
portable records. All host frames remain exact and source hashes are unchanged
(`tracker-frame-batch-20261108-01.log`). The main integrated tracker/detected
2,000-frame prefix and four focused tests also pass (2.413 seconds).
Packet-derived metadata integration is in progress; a diagnostic identified
the post-tracking irregular interval update, so that field is not yet claimed
as independently reconstructed.


## Packet-derived paired tracker metadata (2026-11-08)

`touch_tracker_packet_metadata.py` reconstructs the first 67 general metadata
bytes from packets, retained per-panel fields and owned detector feedback.
All 37530 paired detector-entry comparisons pass with no differing bytes;
all host frames remain exact and source/profile/feedback hashes are unchanged
(`tracker-packet-metadata-batch-20261108-02.log`). The first full batch exposed
detector-generated irregular events in inward/history starts. The revised
audit computes those events from owned detector output and accounts for
post-detector timing and auxiliary-only firmware reports; it does not import
native metadata state. The seven explicit handoff acceptance/shared flags
remain external, as in the standalone detector audit. Fixed posture and
inactive pen remain the coverage boundary.

Owned sequence retirement, irregular timing and history pass 10,000 complete
native operations in 2.051 seconds and a 2,000-frame continuous prefix. Full
corpus validation of this event-state composition is next.


## Continuous owned sequence and event state (2026-11-08)

`touch_tracker_events.py` now decides sequence-gap forced closure, retirement,
irregular-event timing and event-history counters. All five continuous audits
pass with 5 initial imports, 376042 state comparisons, 53906
tracker reports and all 37,562 host frames exact. Each recording retains both
tracker storage and sequence/history state; individual forced-close decisions
are no longer supplied by native orchestration. Source hashes remained
unchanged (`tracker-events-composed-batch-20261108-01.log`). Raw frame/source
context and top-level preparation dispatch remain adapter inputs.


## Complete visible host-frame conversion (2026-11-08)

`touch_tracker_host.py` converts complete tracker report frames to visible
host contact fields in the fixed stitched topology. All 37562 frames and
53710 contacts match native report ordering, IDs, states, integer geometry
and angles; source hashes remain unchanged (`tracker-host-batch-20261108-01.log`).
Transport/device identifiers remain outside this helper.
A vendor-free tracker core using explicit per-frame reports/metadata and an
external tuning profile passes its first 2,000 native comparisons. Its full
corpus audit and a raw-packet standalone composition are next.


## Standalone tracker and complete raw replay (2026-11-08)

`touch_tracker_pipeline.py` owns sequence/event state, source selection, frame
preparation, coordinate conversion, track matching, histories, report buffers
and handoff decisions. Its external profile is loaded once through the explicit
`touch_tracker_profile_codec.py` type registry. The full five-recording native
audit passes all 37,562 frames with unchanged source hashes
(`standalone-tracker-batch-20261108-01.log`). Native adapters provide raw report
and metadata inputs for that internal-state audit; the portable tracker itself
calls no native functions.

`replay-owned-touch.py` then supplies those inputs from saved packets and the
owned detector. Shared report storage retains downstream coordinate fields,
palm gating is taken at detector preparation time, and accepted tracker
feedback seeds detector state directly. All five development recordings pass
complete frame-object comparison: 37,562 frames, 53,710 contact records and
seven internally generated handoffs. No native runtime, emulator or handoff
sidecar is loaded (`owned-touch-batch-20261108-01.log`).

Expanding to the other saved recordings exposed two frontend restrictions.
The baseline capture needs detector seeding from retained slot zero even when
the current firmware report count is zero; a fresh native tracker-state audit
and transition trace confirm both calls with shared flag zero
(`expanded-handoff-baseline-20261108-01.json`). The corner capture has four
irregular-only packets requiring zero-input tracker passes and timing updates.
Both corrected standalone replays match all complete frame objects. The corner
tracker additionally passes 8,541 complete internal-state audits and five
handoff decisions (`expanded-tracker-corners-20261108-01-audit.json`). The first
expanded batch's rejected cases are preserved in
`owned-touch-corpus-batch-20261108-01.log`; they were not discarded as captures.

The final source is packaged by `build-owned-touch-archive.py` into a reproducible
130-module, standard-Python archive with an embedded source hash manifest.
External tuning profiles and captures remain separate. See
[touch-standalone-input.md](touch-standalone-input.md) for the command and scope.


### Final isolated archive corpus checkpoint

All 19 saved touch recordings pass with the same final archive and private
profiles: 356,788 touch packets, 178,339 paired passes, 89 firmware passes and
four irregular-only passes produce 178,432 exact native frame objects and
270,499 contact records. All 16 handoffs are internally generated. Fifteen
auxiliary packets require no output. Each recording was checked independently
against its retained native baseline, including complete frame ordering,
timestamps, IDs, states, geometry and angles.

`owned-touch-archive-batch-20261108-01.log` finishes with no failures and unchanged
source hashes. The archive runs with `python3 -I -S`, excluding workspace and
site-package imports. Its SHA-256 is
`de6db303a5c9a21b16b2264e0be2e6f35e9bd80ae56b8e68211d8bf68bd67066`;
`owned-touch-archive-build-20261108-01.json` records its reproducible rebuild.
The complete native-enabled suite passes 244 tests in 594.041 seconds, and Ruff
F passes on all six newly integrated modules/scripts. Aggregate evidence and
the next device step are recorded in `owned-touch-checkpoint-20261108-01.json`.

### Rust runtime port started (2026-11-10)

`tools/duo2-touch-core` now implements bounded packet decoding and retained paired
input assembly. Host validation covers all 356,788 touch packets and 178,339
paired inputs from the 19-recording corpus. This is input-stage equivalence, not
a new whole-runtime result or device touch replacement. See
[touch-rust-runtime.md](touch-rust-runtime.md) for ARM64 evidence and remaining
segmentation, detection, tracking, pen/palm context and Linux mapping work.

### Composed Rust pipeline and live receiver adapter (2026-11-10)

The Rust port now includes detector policy, firmware handoffs and the complete
persistent tracker. All 356,788 corpus packets / 178,432 final frames match the
owned Python output on host and ARM64, including clean startup; complete
detector and tracker retained-state replays also match on both. A fresh finger shadow recording exposed asynchronous Linux receiver
cycles, so a separate independent adapter processes each receiver with isolated
state. Its 1,255 saved live heat frames match two reference engines exactly.
See [touch-rust-runtime.md](touch-rust-runtime.md) for evidence and remaining
live context/output work. Original device touch services are still active.
