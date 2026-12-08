# Pen reporting, speed and track reconstruction

This continues the offline work from existing recordings on 2026-11-09. The
phone is unchanged; Linux still needs restoration after the pen work.

## Outbound report manager

The owned report manager handles normal and accelerated reports, hover/contact
and tool transitions, split-gap retention/drop behavior, report-capacity limits,
coordinate scaling/clipping, last-report storage, smoothing metadata and buffer
release. It stops normal output at the suspension queue's unresolved tail.
Its reset entry point is empty in the pinned native library.

The pure implementation consumes byte records and explicit split configuration.
Its private adapter bridges list pointers and the caller's free-buffer list.
Pending reports must not overlap reports being freed; the adapter fails explicitly
if this suspension contract is violated. An initial randomized test violated
this contract and followed native free-list links; that failure was retained,
and the corrected test uses a pending tail beginning at an unresolved report.

Evidence under `artifacts/touch-re-work/`:

- `pen-report-manager-tests-20261109-02.log`: 8,000 complete-memory native
  comparisons across transitions, capacities, split modes and accelerated output.
- `pen-report-manager-batch-20261109-01.log`: all eight saved recordings,
  **156,820 frames unchanged**, with source hashes verified.
- Implementation staging: `next-pen-report-manager-20261109/`.

## Speed estimator

The pure estimator owns data-point and speed histories, time-delta rollover,
noise transformation, feature extraction, estimator selection/hysteresis,
weighted smoothing and quantization. The private bridge supplies the explicit
profile and scalar/container ABI state. It currently imports retained state at
entry and mirrors it back; a persistent-state audit remains separate work.

`pen-speed-tests-20261109-02.log` passes 10,000 continuous state comparisons,
including output bytes, retained scalar bytes, histories and feature/time vectors.
The initial test caught ARM `FCVTAS` quantization and multiplication order:
round ties away from zero after `inverse_max * (speed * 63)`, rounding each
multiplication to binary32. Its failed log remains preserved.
All eight full-recording checks passed **156,820 frames unchanged** in
`pen-speed-batch-20261109-01.log`, with source hashes verified.
Implementation staging: `next-pen-speed-20261109/`.

## Track manager

The pure manager implements input validity flags, accepted-position prediction,
track transitions and counters, report construction, retained current-report
updates, rate adaptation and resets. The adapter supplies bounded configuration
and allocates reports from the existing free-buffer pool, including its exhausted
pool counter. No native algorithm is called from the replacement.

`pen-track-tests-20261109-01.log` passes 16,000 complete-memory native comparisons
and return-code checks. All eight full-recording checks passed **156,820 frames unchanged** in
`pen-track-batch-20261109-01.log`, with source hashes verified. Implementation staging:
`next-pen-track-20261109/`.

These are bounded native replay checks, not a claim that the full pen middleware
is independent or that unresolved older Android/capture discrepancies are fixed.

All three modules and adapters are now integrated under `tools/touch-re/`.
The combined newly integrated flow tests (including legacy, border and suspension)
passed nine tests in 36.513 seconds: `pen-integrated-flows-tests-20261109-01.log`.

## Border processing

`pen_border_flow.py` owns entry buffering, backward prediction, boundary
intersection and cropping, forward exit prediction, inserted reports and
retained position history. The adapter only bridges the bounded report graph,
configuration and free-buffer pool. Synthetic exit reports retain the native
resolved-window marker, including the asymmetric high-Y boundary behavior.

`pen-border-flow-tests-20261109-03.log`
and `pen-integrated-flows-tests-20261109-01.log` cover 16,000 complete-memory
comparisons and return codes, including buffer exhaustion. The original failed
cases and snapshot are retained as evidence of the resolved-window correction.
`pen-border-flow-batch-20261109-01.log` passes all eight saved recordings:
**156,820 frames unchanged**, 125,472 calls, and unchanged source hashes.

The border model is bounded to acquisition states 0–4 and coordinates within
±2²⁰. All eight saved recordings satisfy these bounds. This does not expand the
claims about complete middleware replacement or Android parity above.

## Track input wrapper

The surrounding track wrapper is reconstructed in
`next-pen-track-wrapper-20261109/`: coordinate translation, scaling and offsets,
accepted-position selection, border rejection, split-gap state, timestamp
conversion, track invocation and retained diagnostics. It calls the owned track
manager through its Python adapter, with no nested native algorithm calls.

`pen-track-input-tests-20261109-01.log` passes 10,000 complete wrapper-state and
report comparisons. `pen-track-input-batch-20261109-01.log` passes all eight saved
recordings: **156,820 unchanged frames**, 125,472 calls, and unchanged source hashes.
