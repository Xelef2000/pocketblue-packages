# Whole pen postprocessing orchestration

The integrated `tools/touch-re/reference_pen_outer_post_hook.py` replaces the outer
postprocessor (`0x5ef868`) and its session reset (`0x5eefb8`) without calling native
algorithms. It joins the reconstructed digital, zero-force, track, speed,
interpolation, smoothing, border, suspension and outbound-report stages.

The outer flow also owns cycle tracking, timestamp rollover, previous geometry,
speed-input construction, dropped-frame markers, identity and button reporting,
and the order and shared effects of session resets. Interpolation and smoothing
have callable adapters so the outer flow can retain their state directly. Initial
interpolation resets are now handled by that adapter as well.

Evidence under `artifacts/touch-re-work/`:

- `pen-outer-post-tests-20261109-01.log`: 10,000 complete-memory comparisons of
  nonanalog mode gates, cycle boundaries and injected-identity handling pass.
- `pen-outer-post-prefix-20261109-02-verification.json`: the correctly seeded
  2,000-report prefix matches the previously validated smoothing replay exactly;
  2,800 outer calls execute. This is explicitly a prefix check, not an
  end-of-capture verification. The earlier `01` prefix was an execution smoke
  check without the captured voltage/position seeds and is not parity evidence.
- `pen-outer-post-batch-20261109-01.log`: **all eight recordings pass: 156,820 frames and 219,516 outer calls**
  against original middleware baselines, with unchanged source hashes.
- `pen-outer-post-traces-20261109-01.log`: **2,800 calls match complete output/source bytes and
  the selected outer scalar state**. Both sides use the owned position
  filter to separate the outer flow from the previously measured native Eigen
  floating-point differences.

This does not replace native acquisition or the remaining processing algorithms.
The private ABI adapters and vendor-derived predictor data still prevent a claim
of standalone, redistributable pen support. The CLI exposes `--reference-outer-post`; the expanded 51-component composition
and 186-test full regression suite passed after integration. See
`pen-composed-batch-20261109-04.log` and `pen-full-tests-20261109-06.log`.
