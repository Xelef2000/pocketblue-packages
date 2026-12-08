# Remaining pen processing wrappers and interference detection

This work continues from the existing private recordings before restoring Linux.
The stages below are integrated under `tools/touch-re/`; their staged sources
and evidence remain under `artifacts/touch-re-work/`. The 56-component replay passes all seven eligible recordings, 142,327 frames
and 3,036,662 replacement calls (`pen-composed-batch-20261109-05.log`).
Source hashes remained unchanged. Zero counters on shadowed nested hooks do not
claim additional coverage.

| Stage | Synthetic evidence | Recording evidence |
| --- | --- | --- |
| Common position processing | 1,000 complete-memory comparisons pass | Seven eligible recordings, 142,327 frames and 92,376 calls pass |
| Beacon input/output and data extraction | 12,000 complete-memory comparisons pass | All eight recordings, 156,820 frames and 246,367 calls pass |
| Pressure input/output | 12,000 complete-memory comparisons pass | All eight recordings, 156,820 frames and 51,150 calls pass |
| Pen interference detector (native class `PenBlackPrint`) | 24,000 complete-memory comparisons pass after correction | All eight recordings, 156,820 frames and 76,959 calls pass |

Evidence filenames are `pen-common-position-tests-20261109-01.log`,
`pen-beacon-helpers-tests-20261109-01.log`,
`pen-pressure-helpers-tests-20261109-01.log` and
`pen-blackprint-tests-20261109-03.log`. Recording logs use the same stage prefix
with `-batch-20261109-01.log`. The common-position batch excludes the older
interpolation-pause recording for its already diagnosed DFT selector 255; it does
not silently repair the out-of-bounds input.

Common position processing owns mode-dependent ring selection, validity flags
and the call into reconstructed power assembly. Beacon helpers prepare topology,
pointer inputs and power arrays, transfer conditional position results, and
calculate the two measured complex powers. Pressure helpers preserve unset
fields, prepare digital/analog inputs, transfer optional position and power
results, and saturate physical pressure while preserving the 65535 sentinel.

The interference detector owns noise-near-pen decisions, per-axis boundary tests,
peak/skirt ratios and extreme edge-ratio checks. Its first synthetic run exposed
a signedness error: the decompiler represented the skirt sum as signed, but the
native `UCVTF` converts the wrapped 32-bit sum as unsigned. The corrected model
matches all 24,000 cases. Failed logs `01` and `02`, the synthetic failure fixture
and the diagnostic script remain available; only `03` supports the passing claim.
The detector rejects skirt counts exceeding the nine-bin window and DFT selectors
outside the 16-entry arrays. Negative signed antenna indexing is outside its
bounded input contract.

These checks do not replace acquisition, the remaining position/beacon and
analog pressure orchestration, magnitude-to-bit processing, or private learned
predictor data. They do not establish standalone pen support or resolve the older
Android projection discrepancies.

The analog/digital pressure combiner is integrated as
`pen_pressure_combine.py`. Its 24,000 synthetic comparisons pass, including
pressure sentinels, partially reliable bit sequences, integer boundaries and
NaN/infinite thresholds (`pen-pressure-combine-tests-20261109-03.log`). The first
run exposed a NaN branch difference between decompiled comparisons and the native
`B.MI` branch. The correction preserves the initial analog pressure in that path;
failed logs `01`/`02` are retained. All eight recordings pass with 156,820 frames and 25,575 calls
(`pen-pressure-combine-batch-20261109-01.log`); source hashes remained unchanged.
The latest 17 targeted integration tests also pass
(`pen-processing-integrated-tests-20261109-02.log`).
