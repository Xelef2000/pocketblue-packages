# Zero-force pressure and Hasta digital reconstruction

Offline reconstruction on 2026-11-09 uses existing recordings and the pinned
private stock library. The phone is unchanged. Linux restoration remains deferred.

## Zero-force postprocessing

The owned implementation combines pressure-entry history, pressure-curve
arithmetic, Z-distance history/contact hysteresis, voltage averaging, inking
method transitions, pressure synthesis and transition smoothing. Its bridge
supplies private curve coefficients and configuration, mirrors three bounded
lists, and updates explicit recent-pen database fields. No native pen algorithm
is called by the replacement.

Evidence under `artifacts/touch-re-work/`:

- `pen-pressure-entry-tests-20261109-02.log`: all 65,536 pressure input words
  across varied profiles, plus 20,000 continuous entry-history comparisons.
- `pen-z-distance-tests-20261109-01.log`: 16,000 continuous complete-memory
  comparisons, including history/database updates.
- `pen-zero-force-tests-20261109-01.log`: 16,000 continuous comparisons of
  scalar state, reports, database effects and logical list contents. Allocator
  addresses are excluded; list values/order/counts are checked explicitly.
- `pen-zero-force-batch-20261109-01.log`: **all eight recordings, 156,820
  unchanged frames and 125,472 calls**, with unchanged source hashes.
- `pen-zero-force-hasta-integrated-tests-20261109-01.log`: 20 tests pass in
  48.399 seconds after integration, including the verifier tests.

The native expiry scan advances linearly beyond the five-entry array into its
own bookkeeping bytes. The bounded reference preserves this explicitly within
its 0x50-byte backing record. Pressure curves take their coefficients as inputs;
this does not turn private calibration into open data.

The replay runtime's `expf` import uses Python's exponential function. The
Z-distance reference uses the same general-purpose math operation with explicit
binary32 rounding; these tests validate the pen arithmetic/state around that
operation, not a separate reconstruction of Android's exponential library.
The earlier tiny retained-double differences in position filtering also remain
as documented in `pen-smoothing-suspension.md`.

## Hasta digital protocol

The owned decoder handles two-part bit assembly, signal thresholds, Hamming and
CRC checks, six-part identity aggregation, local identity, status/buttons,
no-detection behavior and retained button state. Input batches are bounded to
eight bits; the separate Boolean-to-byte helper supports spans of at most eight
bits. Longer spans in that helper use different native vector behavior and are
explicitly rejected rather than included in the claim.

- `pen-hasta-bits-tests-20261109-03.log`: all 65,536 Hamming words and 12,000
  cases of parsing, CRC and bounded conversion pass. Earlier failed CRC and
  over-wide conversion attempts are retained in logs 01/02.
- `pen-hasta-digital-tests-20261109-01.log`: 24,000 complete-memory message/
  no-detection comparisons and 18,000 identity-aggregation comparisons pass.
- `pen-hasta-batch-20261109-01.log`: all eight recordings, **156,820 unchanged
  frames**, with unchanged source hashes.

The surrounding digital postprocessor also has an owned implementation in
`next-pen-digital-post-20261109/`. It handles legacy tool/battery state and Hasta
identity confidence and flags. `pen-digital-post-tests-20261109-02.log` passes
16,000 complete-memory cases; log 01 records the corrected input-phase toggle.
`pen-digital-post-batch-20261109-01.log` also passes all eight recordings,
**156,820 unchanged frames**, with unchanged source hashes.

These are bounded native replay checks. They do not resolve the older Android
projection discrepancies or establish a standalone pen replacement. Acquisition,
processing orchestration and some reset/wrapper paths still require native code.

## Separate distance configuration correction

Initialization review identified distinct pen-history and Z-distance configuration
pointers. The first full-recording substitution matched output frames, but its
synthetic postprocessor test shared these objects. The corrected implementation
uses the nested Z-distance object's configuration pointer explicitly.
`pen-zero-force-config-tests-20261109-02.log` passes 16,000 comparisons with
separate objects. The corrected replay batch is
`pen-zero-force-batch-20261109-02.log`: all eight recordings pass, **156,820
unchanged frames**, with unchanged source hashes. The corrected modules and all
wrappers/resets below are now integrated under `tools/touch-re/`.
The expanded composition is undergoing replay in `pen-composed-batch-20261109-03.log`.

## Reset and input-wrapper checks

`next-pen-resets-20261109/` reconstructs legacy/Hasta digital, zero-force, speed,
border and suspension resets, including retained buffer release.
`pen-post-resets-tests-20261109-01.log` passes 15,000 complete-memory cases.
Smoothing reset and fixed four-state Kalman matrix initialization pass 5,000
retained scalar/matrix comparisons in `pen-smoothing-reset-tests-20261109-02.log`.
The initial failure log records corrected preservation of padding bytes 0x2d–0x2f.

`next-pen-zero-wrapper-20261109/` reconstructs the zero-force input wrapper.
`pen-zero-input-tests-20261109-01.log` passes 12,000 prepared-input comparisons,
including disabled pressure. Full composition with these wrappers/resets remains
pending; these individual tests are not a completed standalone postprocessor.
