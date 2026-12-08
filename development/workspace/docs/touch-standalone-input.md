# Standalone touch replay

`tools/touch-re/replay-owned-touch.py` now composes packet decoding, paired-panel
input, persistent detection, tracking and visible host-contact conversion. It
uses standard Python and explicit external detector/tracker profiles. Handoff
decisions come from its own tracker; no handoff sidecar, vendor library or
emulator is loaded during replay. The older stage-specific tools below remain
useful for diagnostics.

```sh
python3 tools/touch-re/replay-owned-touch.py \
  artifacts/input-android-roundtrip-20261018/duo2-stock-touch-lifecycle-20261107-01.jsonl \
  --descriptor artifacts/input-android-roundtrip-20261018/android-d6-report-descriptor.bin \
  --detector-profile artifacts/touch-re-work/portable-detector-profile-20261108-02.json \
  --tracker-profile artifacts/touch-re-work/portable-tracker-profile-20261108-02.json \
  --output /tmp/duo2-owned-touch.json
```

Output must not already exist. The JSON contains complete ordered frames,
timestamps, contact IDs/states/geometry/angles, processing counts and input/profile
hashes. `library_sha256` identifies the exported tuning profile's reference
binary; `library_hash_role` explicitly distinguishes this provenance from a
runtime dependency. `--limit N` produces a marked partial replay. An interrupted
or failed run cannot produce a completed JSON result.

This is an offline research implementation for the fixed paired, flat topology
and inactive pen represented by the supplied profiles. It does not write Linux
input events, replace IPTSD, handle changing device posture or establish cold
boot/suspend behavior. The profiles remain private research artifacts; no
redistributable tuning profile is supplied. Exact native-replay agreement also
does not establish complete agreement with Android's live input stack.

## Full replay validation

The final archive matches all 19 saved touch recordings: **178,432 complete
frames and 270,499 contact records**. It processes 356,788 packets and generates
all 16 handoffs internally. This includes retained-record handoffs with zero
current firmware contacts and four irregular-only packets. All 244 tests pass;
corpus replay source hashes remain unchanged. The aggregate evidence is
`artifacts/touch-re-work/owned-touch-checkpoint-20261108-01.json`.

## Portable replay archive

Build an archive containing only the replay entry point and its standard-Python
local dependency closure:

```sh
python3 tools/touch-re/build-owned-touch-archive.py \
  --output /tmp/duo2-owned-touch.pyz
python3 -I -S /tmp/duo2-owned-touch.pyz --help
```

Use the same capture/descriptor/profile/output arguments as the source command.
The archive includes a SHA-256 source manifest and has reproducible timestamps.
The builder rejects non-standard dependencies and research-adapter imports.
It does not bundle profiles, recordings, a vendor binary, Unicorn, or a Python
interpreter. The November 8 archive contains 130 Python modules and is 124,353
bytes; rebuilding produces identical bytes.

The next device check is saved-recording replay on the Duo's Linux Python,
comparing output to the same native baselines and measuring runtime. This does
not need live touches or changes to the running input service. Host replay does
not establish ARM64 numerical agreement or device-side throughput. The device
was observed running Android 12 with no `python`/`python3` in the ADB shell path;
Linux must be flashed again before that check. On 2026-11-09 the user asked
to finish the pen work from existing recordings first. Linux restoration and
this device check are deferred until that offline pen work is resolved.

## Earlier input and segmentation frontend

The following sections describe individual stage tools and their historical
validation boundaries. Their missing downstream stages are supplied by the full
replay command above.

The research frontend decodes saved Duo 2 packets, maintains both panels' input
state, stitches matching cycles and produces initial components using ordinary
Python. It does not load the vendor library or Unicorn during processing.
It is not a touch driver: it does not emit tracked contacts, handle unpaired or
forced contact passes, or replace the Android service.

## Run a saved capture

From the repository root, with an explicit external research profile:

```sh
python3 tools/touch-re/segment-touch-capture.py \
  artifacts/input-android-roundtrip-20261018/duo2-stock-touch-lifecycle-20261107-01.jsonl \
  --descriptor artifacts/input-android-roundtrip-20261018/android-d6-report-descriptor.bin \
  --profile artifacts/touch-re-work/portable-segmentation-profile-20261108-01.json \
  --output /tmp/duo2-initial-components.jsonl
```

The output path must not exist. `--summary-only` validates the entire capture and
writes just metadata and counts. Every completed output includes input/profile
hashes and a completion footer. Component labels are local segmentation labels,
not Android tracking IDs.

The named profile is a **private research artifact** exported separately from
stored Zeta topology 2 initialization. It is not embedded in portable source and
is not a redistributable tuning profile. It supplies the signal table, thresholds,
geometry and other parameters. The current frontend validates vertical 30×42
heat assembled from two 30×21 panels; it rejects mismatched/horizontal geometry.

For packet decoding without segmentation or a tuning profile:

```sh
python3 tools/touch-re/decode-touch-capture.py \
  artifacts/input-android-roundtrip-20261018/duo2-stock-touch-lifecycle-20261107-01.jsonl \
  --descriptor artifacts/input-android-roundtrip-20261018/android-d6-report-descriptor.bin \
  --output /tmp/duo2-decoded-packets.jsonl
```

Telemetry sections remain opaque bytes. Unknown high section IDs are reported as
skipped; unsupported lower IDs, malformed envelopes and incomplete captures fail.

## Evidence and limits

The five retained recordings provide these distinct comparisons:

| Boundary | Checked evidence |
| --- | --- |
| Standalone packet/panel input | 75,097 packets and 37,530 paired frames; heat/cycle/noise/status agree after every packet |
| Owned component storage | 203,901 scan/merge operations agree, including nested topography scans |
| Composed stages with explicit native context | 37,530 initial segmentations and 55,457 topography calls agree |
| Independent capture-to-components frontend | All 37,530 paired component outputs agree; 487 neighbor-scratch differences remain while later feature processing is omitted |
| Owned feature-stage audit | 37,530 calls, including 55,736 normal and 1,518 large component records, agree with explicit palm/pen context |
| Final report replay | 37,562 report frames agree in the combined substitution checkpoint; this still runs native orchestration |

The independent frontend carries its own segmentation scratch state. Native
feature/topography processing also changes that state, which explains why its
component-output comparison must not be described as whole-state equivalence.
Owned feature extraction and classification are being integrated separately;
their caller still supplies palm, pen and other detector context. Detector/tracker
state, profile initialization and host/device integration remain unfinished.

The corpus does not cover every native mode. Split-gap behavior and several
rare branches have synthetic evidence only; pen replacement is not complete.
No device software changed during these offline tests.

See [the detailed research log](touch-independent-core.md) for exact manifests,
artifact names, synthetic cases, current test counts and pending validation.


## Feature and score records

The feature frontend also runs without the vendor runtime. For a recording with
known inactive palm/pen context:

```sh
python3 tools/touch-re/classify-touch-capture.py \
  artifacts/input-android-roundtrip-20261018/duo2-stock-touch-lifecycle-20261107-01.jsonl \
  --descriptor artifacts/input-android-roundtrip-20261018/android-d6-report-descriptor.bin \
  --profile artifacts/touch-re-work/portable-feature-profile-20261108-01.json \
  --palm-active 0 --output /tmp/duo2-feature-records.jsonl
```

This private external profile has the same publication limitations as the
segmentation profile. The required palm argument supplies fixed context; it does
not detect palms. Optional `--pen-position X Y` supplies fixed pen context.
Do not assume inactive palm state for palm-three. Complete 176-byte feature/score
records are base64-encoded to preserve exact float/NaN bits. These are not final
contacts or tracking IDs. Summary mode and exclusive output creation also apply.

Four complete recordings (64,057 packets, 32,011 pairs) match complete feature
records, score values, occupied rows and scratch state against native results.
Carrying feature/topography scratch between cycles resolves the discrepancy
noted above for the initial-component-only frontend on these recordings.
Palm lifetime, detector class policy and final contact tracking remain unfinished.


## Detector reports with explicit downstream feedback

`tools/touch-re/detect-touch-capture.py` runs the persistent detector on saved
packets without loading a vendor library or emulator. It uses a private external
profile and a capture-bound feedback file. Posture and inactive pen are explicit
profile assumptions. Palm and detector state are carried by the owned pipeline.
It emits tracker-input records, not final host contacts.

Example using local private research fixtures:

```sh
python3 tools/touch-re/detect-touch-capture.py \
  artifacts/input-android-roundtrip-20261018/duo2-stock-touch-inward-starts-20261108-01.jsonl \
  --descriptor artifacts/input-android-roundtrip-20261018/android-d6-report-descriptor.bin \
  --profile artifacts/touch-re-work/portable-detector-profile-20261108-02.json \
  --handoffs artifacts/touch-re-work/handoff-feedback-inward-starts-20261108-02.json \
  --output /tmp/duo2-inward-detector.jsonl
```

Output is created exclusively. Each frame contains base64-encoded 52-byte report
records; bytes 8–15 are zero because downstream tracking owns those coordinates.
The final `end` record indicates complete processing. Errors leave no completion
record. `--summary-only` suppresses frame records.

Feedback format `duo2-detector-handoffs-v2` contains `capture_sha256`, provenance
in `source`, and ordered `events` with a one-based touch `packet_index` and a
boolean `shared_flag`. Supply an explicit empty event list when no handoffs
occurred. Acceptance and the flag currently come from the native tracker audit;
report fields, sequence and border history are reconstructed from the referenced
firmware packet. The supported handoff route requires one accepted firmware
blob in an auxiliary-only packet. No classification-only acceptance shortcut is
used. Metadata records input hashes, context and feedback provenance.

Across five recordings, the library-free path processes 75,097 touch packets,
37,530 paired frames and 53,702 detector reports. All detector rows match the
version supplied with full native handoff reports. This does not establish
independent contact tracking or host output. See `docs/touch-independent-core.md`
for the internal native audit and test boundaries.
