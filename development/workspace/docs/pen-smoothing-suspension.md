# Pen smoothing and suspension reconstruction

Offline work on 2026-11-09 uses the existing pen recordings. Linux must be
flashed again, but restoration is deferred until the pen work is ready.

The new `--reference-smoothing-suspension` replay option replaces the entire
smoothing report loop and suspension queue. Native output reporting and other
unreconstructed processing still run. This is not a standalone pen driver.

The smoothing loop composes the owned position filters, position offsets, jitter,
angle and pressure filters. It also handles the surrounding report counters,
retained coordinate history, velocity, movement cosine and CLI position offsets.
This includes the pressure calculation inlined into the native loop: hooking only
the separate pressure helper did not exercise that calculation in these replays.
The implementation is currently a private ABI bridge around owned algorithms;
extracting the outer state into a standalone representation remains work.

The pure `SuspensionManager` retains unresolved window-type-2 reports. A later
resolved report propagates its window type through the pending sequence; a lift
converts its unresolved window to type 1. Empty input preserves pending reports.
The returned outbound sequence intentionally includes any unresolved tail, as the
native output consumer stops at that boundary. The bridge preserves native list
links and reports the first pending incoming report separately.

## Evidence and limits

Artifacts are under `artifacts/touch-re-work/`.

- `pen-suspension-tests-20261109-01.log`: 6,000 native comparisons of complete
  object/report/output memory and return pointers, plus a retained-state test.
- `pen-smoothing-speed-prefix-20261109-01.json`: 2,000 replay frames unchanged;
  1,600 smoothing calls and 1,588 pressure updates execute.
- `pen-smoothing-position-prefix-20261109-01.log`: all 1,600 calls match complete
  report bytes, output bytes and selected shared smoothing state when the native
  outer loop uses the same owned position filter as the replacement outer loop.
- The original strict native comparison is preserved in
  `pen-smoothing-prefix-traces-20261109-01.log`. All report bytes match, but 26
  calls differ in retained position doubles by at most 9.095e-13 (one ULP), and
  13 movement-cosine outputs differ. These originate in the existing owned
  Kalman filter's arithmetic versus native Eigen arithmetic. Its scalar tests
  use a 1e-8 tolerance. Do not describe internal floating-point state as bit exact.
- Full eight-recording smoothing/suspension replays passed **156,820 frames**
  unchanged. Per-recording verification files are named
  `pen-*-smoothing_suspension-20261109-01-verification.json`.

The preceding parser/core/scalar composition passed seven processing recordings:
142,327 frames, with 2,917,142 substituted calls. Its 33 registered components
include five helpers that received no calls: pressure, button state, button
signal, button port and button hysteresis. Native inlining accounts for some of
these gaps. The pulse helper did execute. See
`pen-pipeline-coverage-20261109-01.json` for exact per-component counts.
The old interpolation-pause capture remains excluded from that composition due
to the native processing DFT selector 255 read outside its nominal array. Its
parser and other independently tested stages remain useful evidence.

## Larger-flow composition

The `--reference-pen-composed` substitution combines the earlier pipeline with
whole smoothing, suspension, legacy digital decoding, reporting, speed, track
and border flows. All seven eligible recordings pass **142,327 unchanged frames**
and **3,037,221 replacement calls** in
`pen-composed-batch-20261109-02.log`. Source hashes are unchanged; component counts
are in `pen-composed-coverage-20261109-02.json`. The old interpolation-pause
recording remains excluded for the previously diagnosed out-of-range DFT selector.

Some earlier scalar hooks now have zero direct calls because the larger owned
flows implement their work internally. This is not evidence that the corresponding
behavior was absent. The integrated full pen suite passes **166 tests in 466.073 s**
(`pen-full-tests-20261109-04.log`). Native acquisition and outer
processing still remain; this composition is not a standalone pen implementation.

The expanded 45-component composition also passes all seven recordings: **142,327
frames and 3,224,633 replacement calls**, with unchanged source hashes
(`pen-composed-batch-20261109-03.log` and
`pen-composed-coverage-20261109-03.json`). This adds the whole digital postprocessor,
track and zero-force input wrappers, and owned reset paths. Zero direct calls in
superseded scalar hooks remain separate from executed coverage. The expanded
full suite passes **179 tests in 569.307 s**
(`pen-full-tests-20261109-05.log`).

The 51-component composition passes all seven eligible recordings: **142,327
frames and 2,768,080 top-level replacement calls**, with unchanged source hashes
(`pen-composed-batch-20261109-04.log`). The whole outer postprocessor now owns its
nested stages, so their superseded hooks report zero direct calls. The lower
top-level count does not mean those nested algorithms were omitted. The full
pen suite passes **186 tests in 1057.417 s**
(`pen-full-tests-20261109-06.log`). Five additional processing stages are now
integrated; the 56-component replay passes seven eligible recordings, 142,327
frames and 3,036,662 calls in batch `05`, with unchanged source hashes.
