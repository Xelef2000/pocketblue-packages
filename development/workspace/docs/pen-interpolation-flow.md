# Pen interpolation reconstruction

Work on 2026-11-09 uses existing Android recordings only. Linux needs to be
flashed again; finish the offline pen work before restoring it. No new device
capture, reboot or deployment is part of these checks.

## Implemented stages

The independent Python core now covers triangle method selection and retained
candidate positions, transition counters, pressure interpolation and recovery,
pressure exit handling, wrapped angle interpolation, retained position correction,
and the outer interpolation report queue. Thresholds, geometry and clock are
explicit inputs. No learned parameters are embedded in these implementations.

The outer flow owns pending report order, delayed position/pressure/mode filling,
emission and release decisions, previous positions, angle history and mode timing.
Explicit reset methods distinguish buffer reset, mode reset and angle-history
reset. The private native adapter models pointer links and buffer releases for
comparison; the core uses Python report objects without native list pointers.

This remains a bounded research implementation. Raw parsing, other processing
control flow and the host ABI still depend on the stock replay harness. Existing
predictor executors also still use private vendor-derived model data. A matching
replay is not a standalone Linux driver or proof of complete Android equivalence.

## Evidence

Artifacts below are in `artifacts/touch-re-work/`.

- Triangle state: 6,000 synthetic complete-memory comparisons; five recorded
  replays preserve 105,567 frames over 36,343 substitutions. Manifest:
  `pen-triangle-sources-20261109-01.json`.
- Pressure: 6,000 synthetic comparisons, including report/history aliasing.
- Angles: 12,000 synthetic comparisons across the wrapper and gap-filling helper.
- Pressure exit: 4,000 comparisons of object state, pending reports, releases
  and output-list return values.
- Five-stage composition: 277,001 calls across five recordings, with all
  105,567 frames unchanged. Manifest:
  `pen-interpolation-stages-sources-20261109-01.json`.
- Outer-loop per-call audit: 84,459 calls, 76,524 incoming reports, 74,221 emitted
  reports and 2,157 releases. Complete state, list links and return values match.
  All 105,567 replay frames remain unchanged. Verification:
  `pen-interpolation-flow-verification-20261109-02.json`.
- Reset methods: 3,000 complete-memory comparisons across three reset entries.
- Prior to outer-loop integration, 150 pen tests and 11 replay-verifier tests
  passed. These counts do not include the subsequent reset test.

The five recordings are speed-pause (12,321 frames), geometry-tilt (12,518),
multiedge (17,767), mixed-power (21,101), and perimeter (41,860). Each replay
retains its original controls, initial-state snapshot, heap size and numerical
configuration. The older slow-fast and interpolation-pause Android discrepancies
remain unresolved; passing a substitution does not repair those discrepancies.

## Audit corrections retained in the evidence

The first outer-flow batch wrapper rejected multiedge because the old baseline
contains optional `edge_sample_audit` observation metadata. Complete execution
comparisons had passed. Verification 02 excludes that diagnostic field explicitly;
it does not exclude any frame or processing result.

The first continuous-state experiment imported a guard region beyond the actual
0x118-byte interpolation object. A neighboring object's changes correctly failed
the comparison. The corrected experiment imports only the interpolation object.

A later continuous-state check found the caller clears its diagnostic triangle
counters before session buffer resets. Those counters are outside interpolation
state. The bridge accepts only an all-zero external reset, counts that event,
and continues to check the retained interpolation state and report queue exactly.

The continuous-state audit subsequently passed all five recordings: one state
import per recording, 84,459 calls, 74,221 emitted reports and 69 buffer resets.
It observed 15 caller diagnostic-counter resets. Its source manifest is
`pen-interpolation-persistent-sources-20261109-03.json`; per-recording verification
files use `interpolation-persistent-20261109-03` in their names.

The flow is integrated as `--reference-interpolation-flow`; it replaces the full
interpolation entry and three reset entries, retaining its own state and queued
reports between calls. `--reference-pen-core` additionally composes the existing
signal, feature, model-execution, position and smoothing stages. Nested
interpolation hooks are disabled in that composition. Its verifier explicitly
reports components that did not execute; it does not count installation as
coverage. Predictor parameters remain privately vendor-derived.

Integration validation passed 151 pen tests in 431.429 seconds and 12 verifier
tests. The first combined batch then exposed older adapter restrictions:

- Feature shifts can select samples across the nominal nine-element ring array.
  A new explicit three-sample slope/five-sample moment API models those reads;
  the private bridge bounds them to auxiliary storage and checks output overlap.
  The original nine-element public API retains its original bounded contract.
- Position combination has ten candidate rows; the original adapter admitted
  only eight. Expanded complete-memory tests include all ten.
- Expanded feature/combination validation passes six tests, including 6,000
  feature and 8,000 position-combination differential cases.

The older interpolation-pause recording stops at report 12,580 in combined replay:
its native power stage uses DFT selector 255 for tip axis 1. The selected address
lies outside the DFT array. The diagnostic retains the bytes read there in
`pen-interpolation-pause-pen_core-diagnostic-20261109-01.log`. Do not relax the
selector bound to turn unrelated memory into a supported DFT window. This is
negative replay evidence, not proof of a physical hardware fault or a complete
explanation of the older Android discrepancy. Seven other recordings are being
checked in combined batch 02; the rejected pause recording remains preserved.

Combined batch 02 is complete: **2,409,560 stage calls / 142,327 unchanged frames**
over seven recordings. All 26 installed components execute somewhere in that
set; per-recording zero counts remain explicit. The separate full interpolation
option also passes five recordings: **84,459 calls / 105,567 unchanged frames**.
Sources remained unchanged throughout; see `pen-core-sources-20261109-02.json`
and `pen-core-coverage-20261109-02.json`. The parser work and its separate
coverage are documented in [pen parser reconstruction](pen-parser-reconstruction.md).
