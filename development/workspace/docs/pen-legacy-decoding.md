# Legacy pen digital decoding

The offline reconstruction now owns the complete legacy `FindDigital` path and
its reset behavior. It combines pulse selection, signed signal comparisons,
port resolution, button hysteresis, bit framing, parity checks and retained
three-bit data fragments. It consumes the same bounded signal/magnitude inputs
as the pinned native entry point. It does not replace the separate Hasta digital
protocol, overall pen classification, or acquisition lifecycle.

The implementation is integrated in `tools/touch-re/pen_legacy_data.py`,
`pen_legacy_flow.py` and `reference_pen_legacy_flow_hook.py`. The original
source-pinned research version remains under
`artifacts/touch-re-work/next-pen-legacy-20261109/`. The pure modules have no native runtime
imports; the private adapter only bridges scalar storage and inputs.

Validation on 2026-11-09:

- Every 16-bit word (65,536 cases) matches native parity rejection and retained
  fragment updates, including conflicting previously seen fragments.
- 4,000 bit-framing cases match word/count mutations and success results.
- 12,000 whole-function/reset cases match complete object, output and input
  memory, with randomized thresholds, mappings, hysteresis and pulse states.
- All eight saved recordings match native output: **156,820 frames**. Per-record
  calls and setup hashes are retained in `pen-*-legacy_flow-20261109-01-*`.
  `pen-legacy-flow-batch-20261109-01.log` confirms unchanged source hashes.

These checks establish bounded native replay equivalence, not new evidence of
physical button intent or full Android parity. The old captures with unresolved
Android discrepancies retain that status. No new recording or phone changes
were required.
