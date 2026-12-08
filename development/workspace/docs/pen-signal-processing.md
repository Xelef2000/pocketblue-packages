# Pen signal-processing reconstruction

This extends the offline pen work before Linux restoration. The recorded reports
and the original middleware remain the comparison oracle; no new recording or
phone change is required for these checks.

The staged implementation lives under
`artifacts/touch-re-work/next-pen-snr-20261109/`. `pen_acos.py` calculates binary32
arccosine without calling Android libm. Its result bits matched the pinned Android
library on 43,084 inputs, including threshold neighborhoods, signed zero, values
outside the domain, infinities, NaN payloads and randomized inputs. It models
round-to-nearest numeric results, not floating-point exception flags or alternate
FPCR modes. Evidence: `pen-acos-tests-20261109-01.log`.

`pen_snr.py` owns antenna selection, complex normalization, phase ordering and the
nine phase-coherence scores. It rejects DFT selectors outside the 16-entry arrays
and phase inputs exceeding the three-antenna storage bound. All 12,000 synthetic
whole-stage comparisons matched all 36 output bytes against the original stage
using the pinned Android arccosine oracle. Evidence:
`pen-snr-tests-20261109-01.log`. All eight recording replays pass **156,820 frames and 76,959 substituted
calls**, with unchanged source hashes (`pen-snr-batch-20261109-01.log`).

The staged helpers under `next-pen-process-helpers-20261109/` own hover-height
classification, its pen-history update, and magnitude-input preparation. The
10,000 cases compared the complete affected memory, including boundary equality,
mode-dependent threshold scaling, untouched fields and pointer preparation.
Evidence: `pen-process-helpers-tests-20261109-01.log`. All eight recordings pass **156,820 frames and 218,907 substituted calls**,
with unchanged source hashes (`pen-process-helpers-batch-20261109-01.log`).

The staged initializer under `next-pen-process-init-20261109/` owns physical-panel
bounds, region stitching, per-frame flags and input pointer preparation. Its
10,000 synthetic complete-memory comparisons passed, including split-region
selection and integer wraparound. Evidence: `pen-process-init-tests-20261109-01.log`.
All eight recordings pass **156,820 frames and 219,439 substituted calls**,
with unchanged source hashes (`pen-process-init-batch-20261109-01.log`).

The legacy digital entry wrapper (`next-pen-legacy-wrapper-20261109/`) also
passes all eight recordings: **156,820 frames and 31,348 calls**, with unchanged
source hashes (`pen-legacy-input-batch-20261109-01.log`). It owns initialization
of output fields and the enable gate around the previously reconstructed decoder.
The 12,000 complete-memory synthetic checks pass
(`pen-legacy-input-tests-20261109-01.log`).

These stages are integrated into the main CLI and composed replay. The
51-component regression passes (`pen-composed-batch-20261109-04.log`); the later
56-component regression also passes all seven eligible recordings, 142,327 frames
and 3,036,662 calls (`pen-composed-batch-20261109-05.log`).
The whole [outer postprocessor](pen-outer-postprocessing.md) also passes all eight
recordings independently. Native acquisition and processing orchestration,
magnitude-to-bit processing, beacon processing and some processing helpers remain. Private
vendor-derived predictor data also remain necessary. This is not a standalone
pen driver or a claim of complete live Android parity.

The processing reset and no-detection paths are now reconstructed as well
(`pen_process_reset.py`, `reference_pen_process_reset_hook.py`). The 12,000
complete-memory synthetic comparisons pass
(`pen-process-reset-tests-20261109-01.log`); all eight recordings pass **156,820 frames and 39,567 substituted calls**,
with unchanged source hashes (`pen-process-reset-batch-20261109-01.log`). The reset preserves
untouched fields and composes position, ring/border history, pressure, legacy and
beacon resets. No-detection handling includes legacy digital input, mode-5 signal
absence and mode-7 session reset.
