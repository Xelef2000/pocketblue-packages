# Pen packet parser reconstruction

Offline work on 2026-11-09 uses the existing recordings; it does not change the
phone. Linux restoration remains deferred while pen work proceeds.

The independent parser covers the observed auxiliary stream: cycle headers,
general pen information, both JNR versions, noise metrics, data selection,
magnitudes, DFT windows, multiple-region data, touched-antenna bitmaps, metadata,
detection and lift records. It retains seven window slots, checks their required
section masks, and copies completed windows to the processing input. Unknown
supported-range sections and unsupported layouts fail explicitly. Sections above
128 are skipped according to the observed protocol. Arbitrary malformed-packet
recovery is not modeled; individual handlers preserve their bounded error codes.

The pure implementation consumes byte buffers and explicit antenna geometry.
Its current storage layout is a documented research representation matching the
pinned native scalar layout; it never dereferences native pointers. The private
bridge supplies configuration, buffer storage and the firmware-protocol update
on the caller's feedback manager. This is not a complete pen middleware stack.

## Validation

All artifacts are under `artifacts/touch-re-work/`.

- `pen-parser-sections-tests-20261109-05.log`: 13,000 native comparisons across
  thirteen section handlers, including complete parser/output memory, input
  preservation, metadata protocol updates and invalid sizes.
- `pen-parser-windows-tests-20261109-01.log`: 4,000 complete-memory comparisons
  for retained-window delivery and ready-window selection.
- Three pure protocol tests cover cycle/lift behavior and malformed/bounded
  input rejection.
- `pen-parser-speed-prefix-20261109-02-audit.json`: 6,800 actually checked parser
  calls over 2,000 packets, 4,800 readiness checks and 2,800 delivered windows.
- `pen-parser-verification-20261109-02.json`: active parser replacement preserves
  **156,820 frames across eight recordings**, over **533,156 substituted calls**.
  Capture settings and replay results match; native import-call counts differ
  because native parsing is skipped. The older multiedge observation metadata
  and tip-geometry position/filter traces are explicitly excluded where absent.
  No frame, processing count or parser result is excluded.

The eight recordings are speed-pause, geometry-tilt, multiedge, mixed-power,
perimeter, slow-fast, interpolation-pause and tip-geometry. In particular,
interpolation-pause parses successfully: its later DFT selector 255 issue belongs
to the processing replay, not this packet decoder. Its older Android discrepancy
remains unresolved.

## Retained-state boundary

A subsequent audit constructs parser state from zeros plus explicit configuration
instead of importing native parser history. It compares all mutable parser fields
and retained window slots before and after calls. The processing consumer changes
its input in place, including calibrated DFT samples, annotation bytes and the
lift acknowledgment. Those returned input bytes are an explicit caller boundary;
they are not described as independently reconstructed processing results. The
full eight-recording continuous audit passed **1,285,828 state comparisons**
over **156,820 frames**, with one zero-state initialization per recording.
Evidence: `pen-parser-persistent-sources-20261109-01.json` and
`pen-*-parser-persistent-20261109-01-{audit,verification}.json`.

## Preserved audit corrections

The first parser audit attached return hooks to the emulator's top-level stop
address. Unicorn stops before executing that address, so the checks never ran and
hooks accumulated. That incomplete run was interrupted and is **not validation**.
The corrected bridge runs top-level checks after `StockRuntime.call` returns,
counts completed comparisons, and checks that the count equals audited calls.
Nested calls still use return hooks.

The first replacement batch's wrapper rejected changed native import counts.
The second encountered optional position/filter observation traces in the
historical tip-geometry baseline. Both retained their complete replay outputs;
verification 02 explicitly identifies these metadata differences without rerunning
or trimming frame data. Source-hash checks were retained for both batches.
