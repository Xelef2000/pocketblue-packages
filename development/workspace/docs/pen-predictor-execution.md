# Pen predictor execution: implementation and limits

This describes local research on the pinned Duo 2 Android 2023.501.541 library.
It is not a complete pen-library replacement or a model redistribution grant.
See `input-android-roundtrip.md` for chronological validation results.

## What is independent

`tools/touch-re/pen_decision_program.py` implements a bounded inference executor
without Android, Unicorn, ELF loading or native predictor calls. Its inputs are
25 raw binary64 feature words, a model operation sequence and a constant map.
It returns the raw binary64 prediction. The private replay adapter places that
return value in the existing predictor ABI; the surrounding middleware still
runs in the stock replay harness.

The operation sequence and constants are **derived from the vendor model**.
Reimplementing execution does not independently train, replace or establish
redistribution rights for those parameters. Keep them private. Public-facing
source contains generic execution/extraction logic and synthetic tests, not
embedded model thresholds, leaves or calibration files. Current adapters extract
data into memory from the hash-checked private library; nothing is installed on
the phone.

## Feature and arithmetic contract

- Each Entry occupies eight bytes. A low32 word of `0xffffffff` marks missing
  data. This differs from an IEEE NaN test: a finite payload can carry the
  missing marker, while a NaN need not carry it.
- Floating comparisons preserve unordered behavior. Strict less-than is false
  for NaNs; its complement is true. Missing checks remain separate decisions.
- Leaf contributions are accumulated in their observed binary64 order. Do not
  reassociate sums, use binary32 accumulation or fuse operations.
- Feature loads sometimes advance a pointer. Ignoring this writeback selects
  wrong later features even when the first load is correct.
- Feature buffers are read-only. Current evaluation does not model floating
  exception flags; output-bit tests are not a proof about those flags.

## Model representation

The bounded operation set includes literals, feature loads, constant lookups,
bit copies, immediate bit insertion, integer address arithmetic, missing and
floating comparisons, conditional selection/branches, ordered sums, callee-save
slots and return. Operations use logical register names rather than native code.
There is no filesystem or callback operation. Execution has a step bound and
rejects missing constant keys and unsupported operations.

`extract_pen_decision_program.py` is a **private, pinned-version adapter**, not a
general ARM translator. It proves constant addresses using bounded acyclic
dataflow. It admits only supported instruction forms and read-only ELF constants.
The known post-link veneers must be exactly a floating load followed by a direct
branch back into the same predictor. Stack handling is limited to bounded,
matched callee-save slots, with balanced frame restoration. No unproved load is
silently delegated to stock code.

The first `pen_decision_graph.py` experiment also supports four small models as
decision graphs. Expanding whole paths caused excessive growth for larger
predictors. The operation-sequence representation retains shared computation and
avoids that growth. It does not imply recovery of the original training trees.

## Replay scopes

The options are mutually exclusive and intentionally distinct:

| Option | Selected model programs |
| --- | --- |
| `--reference-near-border-models` | Eight near-border predictors |
| `--reference-position-models` | Eighteen main-position, near-border and outer-border predictors |
| `--reference-predictor-models` | All 24 registered Zeta predictor programs, including six delta predictors |

An installed model with zero calls is not live-validated by that replay. Report
per-model counts; the current pen exercises Keyphus entries, not every registered
vendor variant. Frame equality establishes substitution behavior on the saved
inputs, not target accuracy, complete event lifecycle or universal correctness.
Consult the chronological log for which scopes have finished validation.

## Remaining work

- Finish and retain independent-executor oracle and saved-capture checks for
  every admitted scope; include missing markers, threshold neighbors, NaNs,
  infinities, randomized inputs and caller-state independence.
- Reconstruct the remaining raw parsing, state/lifecycle and host interfaces.
  Predictor execution alone cannot replace the combined touch/pen library.
- Establish a model-data strategy before public deployment: privately extracted
  vendor parameters are not independently trained open model data.
- Port the validated core to an appropriate production language/ABI, then test
  a reversible integration. Current Python research code is not deployed input
  middleware or a finished Android drop-in.
