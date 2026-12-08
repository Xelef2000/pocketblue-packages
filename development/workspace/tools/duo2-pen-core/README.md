# Duo 2 pen core (experimental)

This experimental Rust implementation includes a persistent parser-to-report
pipeline and a separate Linux HID/uinput daemon. Calibration and model data are
loaded from a verified private initialized-data bundle; none are embedded in the
source. The runtime performs no ELF loading or vendor instruction execution.
Python is used for offline export and differential validation only.

`native-replay-check` exercises persistent state from startup. `pen-daemon`
provides read-only HID transport, two independent receiver pipelines, panel
ownership, Linux event mapping and optional uinput output. Deployment is still
under validation; the existing iptsd service remains active.

The core preserves raw binary64 feature words, the independent low-word missing
tag, ordered floating-point additions and a 100,000-operation execution limit.
Operations are checked and compiled to typed Rust enums with indexed registers.
Uninitialized reads, unproved constant lookups, out-of-bounds branches and
unsupported operations fail closed. The processing library forbids unsafe Rust. The separate uinput transport confines unsafe code to checked Linux ioctl calls.

The CLI loads caller-supplied private `programs.json` and accepts JSON lines of
`{"model":"decimal-model-id","features":[25 unsigned 64-bit words]}` on stdin.
It prints one result word per line. This research CLI is not an interface for
untrusted live inputs; JSON file/line parsing still allocates before core checks.
The evaluator also currently allocates register/save storage on each call.
Neither interface nor allocation behavior is a final real-time design.

```sh
cargo test --manifest-path tools/duo2-pen-core/Cargo.toml
cargo build --release --manifest-path tools/duo2-pen-core/Cargo.toml
python3 tools/duo2-pen-core/validate_private.py PRIVATE_FIXTURE.zip \
  tools/duo2-pen-core/target/release/duo2-pen-core NEW_PRIVATE_OUTPUT_DIRECTORY
```

The differential validator checks every supplied model against the Python
reference using constants and adjacent doubles, signed zeros, infinities, NaNs,
missing tags, random binary64 words and mixed boundary vectors. Its output
contains private model data and must not be published.

The intended live design is a Rust processing core with explicit typed state,
bounded buffers and separate Linux HID/uinput and calibration adapters. Python
remains the offline oracle and fixture/export tooling. Port and validate one
stage at a time, then require complete saved-corpus equivalence and latency
measurements on ARM64 before any live-service replacement. The private ABI
memory adapter is a research compatibility layer, not the intended live ABI.

## Signal, state and pressure validation

`signal.rs` uses fixed-size DFT windows and explicit binary32 rounding. It ports
peak/power calculations, antenna selection, phase differences and SNR. `history.rs`
owns ring recovery state. `pressure.rs` owns smoothing state and implements
caller-calibrated pressure curves, adjacent-bin selection, calibrated index and
digital confidence decoding. All calibration remains supplied by the caller.

```sh
python3 tools/duo2-pen-core/validate_signal.py \
  tools/duo2-pen-core/target/release/signal-check NEW_SIGNAL_OUTPUT
python3 tools/duo2-pen-core/validate_pressure.py \
  tools/duo2-pen-core/target/release/pressure-check NEW_PRESSURE_OUTPUT
```

The JSON adapters are offline test interfaces. `replay_bridge.py` substitutes
Rust stages in the pinned Python replay through subprocess pipes; `--pressure`
includes the pressure curve/index/combiner. It compares integrated stage behavior,
but retains Python orchestration and adds IPC overhead. It is neither a complete
Rust replay nor a latency benchmark. Ring history currently has standalone
stateful differential coverage without bridge substitution; pressure smoothing
is integrated with `--angles`.

To repeat complete stage-substitution checks locally:

```sh
python3 tools/duo2-pen-core/validate_replay.py \
  artifacts/touch-re-work artifacts/input-android-roundtrip-20261018 \
  tools/duo2-pen-core/target/release NEW_PRIVATE_REPLAY_OUTPUT --pressure
```

The supplied output directory must not already exist. Each recording is compared
as a complete parsed JSON result, with per-stage call counts saved alongside it.

Current evidence lives under `artifacts/touch-re-work/pen-rust-*/`. Read each
verification/superseded file; revision suffixes are not interchangeable.
Full Rust parser/orchestration, remaining state machines, live initialization,
transport, feedback and measured real-time behavior remain work to do.

## Retained state and section decoding

`speed.rs` owns motion history, timestamp handling, feature selection and speed
smoothing with a 256-entry cap. `entry.rs` preserves the observed five-sample
pressure-entry expiry behavior in an owned 80-byte snapshot. `sections.rs` decodes
bounded sections and retained ready windows in fixed-size snapshots, without
following embedded pointer fields. `interpolation.rs` updates pressure reports
in caller-owned indexed slots, preserving aliases between current and history
reports, and returns explicit emit/free dispositions at pen exit.

Offline validators: `validate_speed.py`, `validate_entry.py`,
`validate_sections.py` and `validate_reports.py`. Each takes its corresponding
release test binary (`speed-check`, `pressure-check`, `sections-check`,
`report-check`) and a new output directory. Use `--speed --entry --sections
--reports` on the replay validator to include these stages. The section adapter
retains its snapshot between bridge calls and exchanges byte patches.

These additional snapshot adapters are research interfaces. They do not turn
private ABI storage into a supported live API. Whole-pipeline Rust orchestration,
remaining tracking/position reconstruction stages, live calibration/voltage initialization
and Linux transport remain unimplemented. Generated invalid-operation NaN words
in the speed estimator deliberately follow the pinned offline host oracle;
that portability choice is not an Android parity claim for artificial inputs.

## Read-only Linux observer

`pen-observe /dev/hidrawN NEW_OUTPUT.jsonl SECONDS` opens only the verified
045e:0c1d HID node for nonblocking reads. Duration is bounded to 1..60 seconds,
raw data to 64 MiB, and the output file is created exclusively with mode 0600.
It reads report sizes from sysfs, records raw HID reads and validates DFT pen
framing on both panel report families. It does not send ioctls, change controller
mode, grab input, restart services or create uinput devices. Run as root on the
Duo while the existing workers remain active. The idle and active two-panel captures passed framing checks. This does not
validate calibrated position output or replace the installed input daemon.

`framing.rs` also supports offline descriptor/bundle/pen-envelope checks.
`validate_framing.py` compares the test adapter against the existing Python
framing oracle using saved recordings and truncated bundles. This is a framing
check, not complete live processing or a lossless-delivery guarantee.

`validate_live_sections.py BINARY ARCHIVE FIXTURE CAPTURE NEW_OUTPUT` compares
`sections-check` against the Python section reference on saved `pen-observe`
JSONL. Each panel family gets its own zeroed state, using antenna counts and
ready masks from the explicitly supplied private fixture. It compares every
state mutation, protocol update and result for `process` plus one `ready` probe
per frame. This is a cold-state parser check, not calibrated Linux initialization,
complete window draining, position filtering, or a measurement of pen jitter.


## Position filtering

`position.rs` owns the adaptive alpha guard, IIR transition state and filter
selection. Its selector returns an explicit plan for initialization and ordered
IIR/Kalman calls, then blends their results. Configurations are caller supplied;
weights must be finite in [0,1], denominators in [0.001,1e6], category tables
contain 4..256 entries, and integer positions are bounded to ±2^20.
`kalman.rs` owns the four-state matrix filter and adaptive noise state. Duplicate
counters are rejected before noise-state mutation; uint8 counter wrap is supported.
Matrix sums follow the pinned Python reference's compensated summation. This is
not a claim of bit-identical native Android/Eigen matrix evaluation.

`validate_position.py position-check NEW_OUTPUT` checks 90,000 retained alpha,
IIR, selector and blend actions. `validate_kalman.py kalman-check NEW_OUTPUT`
checks 40,000 updates, including errors and the complete matrix state. The
Kalman JSON adapter transports input/state/output floats as integer words to
avoid decimal parser rounding. These scripts are offline test tools only.

Add `--position --kalman` to `replay_bridge.py` or `validate_replay.py` to replace
both filter paths while retaining Python manager orchestration. The corpus
validator supports `--jobs 1..4`, using independent replay subprocesses, and
requires nonzero calls to each requested position stage in every recording.
No input service is installed or changed by these validations.

## Offset, jitter and edge geometry

`correction.rs` owns offset smoothing, deferred resets and stationary jitter
restriction. Positions/state are bounded to ±2^20; jitter thresholds are caller
supplied uint32 values with 4..256 entries. The squared-distance comparison
preserves uint32 wrap, activation uses `count > limit`, and offset output
truncates toward zero. `validate_correction.py correction-check NEW_OUTPUT`
checks 500 retained sequences / 100,000 actions on host or ARM64.

`geometry.rs` converts calibrated edge ratios and combines coarse/fine positions,
including swapped/flipped axes and distinct output/candidate updates. Calibration
coefficients remain external. Edge-table selection preserves low-flag precedence
and high-flag direction when both flags are set. `validate_geometry.py
geometry-check NEW_OUTPUT` checks 33,072 cases, using integer bit words for float
transport. Geometry is not the full model selection or position reconstruction.

Add `--correction --geometry` to the existing replay flags to substitute these
stages. The corpus check requires correction and combination calls in every
recording, and edge mapping/conversion calls somewhere in the complete corpus.
The 1,000-frame speed-pause prefix exercises combination but has no edge-conversion
calls. The 1,000-frame multiedge prefix contains 23 edge conversions; its full
result is checked separately against the original Python replay. Stage tests
and corpus coverage must be reported separately. All of these
adapters remain offline research tools, not the deployed Linux input path.

## Angles and report interpolation

`angles.rs` owns the 79-sample circular median/IIR history, invalid-angle hold
counter and four-sample angle-gap interpolation. The invalid sentinel is 65535;
gap filling intentionally preserves the reference's exact-36000 boundary.
`report_interpolation.rs` implements finite XY/pressure interpolation with uint8
counter wrap and signed-word denominator behavior, plus interpolation mode state.
The mode update takes an injected clock and preserves conditional/double reads
and the strict two-second timeout. Pressure output normalizes negative zero to
positive zero to match the pinned reference.

`validate_angles.py angle-check NEW_OUTPUT` checks retained history, sentinel and
wrap behavior, report arithmetic, mode state and clock requests. `angle-check`
uses float bit words. Its offline mode adapter requests missing clock samples;
`angle_bridge.py` calls the fixture clock only when requested and retries against
the original snapshot, with at most two clock reads. Clock-provider failure is
outside this replay bridge's tested contract. No real device clock is modified.

`--angles` also integrates the existing Rust pressure smoother through an
explicit previous-value snapshot. `validate_pressure.py pressure-check
NEW_OUTPUT --retained-only` checks 300 sequences / 90,000 updates from nonzero
retained pressure. Full native report scheduling/history ownership and remaining
manager, tracking and calibration flows are still pending.

`validate_angle_bridge.py angle-check NEW_OUTPUT` separately tests the actual
clock-request IPC against the reference, including zero-, one- and two-read paths.
The native angle corpus includes explicit missing-clock requests; the integrated
speed-pause prefix has no clock reads, while the multiedge prefix exercises them.


## Method-transition corrections

`transition_correction.rs` implements triangle method selection and retained
interpolation correction. Candidate tables, previous/current geometry, mode,
weight and statistics remain caller supplied. Geometry differences and squared
norms wrap at signed 32 bits; distance arithmetic uses binary32, unordered
comparisons retain the reference behavior, and ties round away from zero.
Selection preserves the first matching transition counter and wraps uint32
statistics. Disabled selection clears the delta without resetting the active
byte; report states outside 7/8 bypass triangle selection entirely.

`transition-check` accepts JSONL snapshots and action sequences for `triangle`
and `retained`, or individual `leaf` operations. Weight travels as a binary64
bit word. Native geometry/counter types bound inputs; triangle method selectors
are byte values and selection supports 0 through 10. Unsupported method values
fail when selection is reached. The retained stage accepts uint32 method values
and raw byte valid/hold flags. Error responses include any state mutations made
before the error. Arbitrary Python objects and out-of-type-range inputs are
outside this adapter's equivalence contract.

`validate_transitions.py transition-check NEW_OUTPUT` checks 20,000 leaf cases
and 80,000 stateful actions against the source modules, which are checked against
the pinned replay archive before accepting evidence. `--transitions` enables
these replacements in `replay_bridge.py` and `validate_replay.py`; the latter
requires triangle and retained-correction calls in every recording. The bridge
still delegates report scheduling, border/tracking and manager state to Python.
This is an offline substitution, not a deployed input service.

## Additional native stages (2026-11-10)

The offline bridge now supports report lifecycle and scheduling (`--tracking`,
`--outbound`, `--border`, `--scheduling`), supporting queues/history/topology
(`--support`), track input and zero-force postprocessing (`--track-input`,
`--zero-force`), tip offsets/features/centroids (`--tip`, `--features`,
`--centroid`), retained hover thresholds and edge selection (`--hover`,
`--selection`), solver transfers and processing setup (`--transfer`, `--process`),
Hasta/legacy digital processing (`--digital`, `--legacy`), stage data transfers
(`--stage-io`), interference detection (`--blackprint`) and ring history/scalar
resets (`--retained`). Matching `validate_*.py` tools compare full state snapshots.

Float arithmetic transport uses integer bit words. ARM64 musl sine/cosine and
coarse-angle math have small platform differences against the host reference;
these are recorded explicitly, not treated as bit-exact leaf validation. The
combined ARM64 multiedge output tested so far remains exactly equal. See
`docs/pen-manager-runtime.md` for evidence and scope. These components do not yet
constitute a complete native replay or a deployed live service.

Manager replay options `--identity --manager-report --manager-window --recent`
replace identity transitions, report batch output/routing, window setup and the
recent-pen cache. `--feedback` additionally replaces retained feedback assembly
and eligibility. Time/randomness are explicit providers; feedback does not send
hardware commands. These remain offline bridges over the pinned replay adapter.
See `docs/pen-manager-runtime.md` for host/ARM64 coverage and pending integration.

`--magnitude` substitutes magnitude thresholds, noise compensation, noise-state
helpers, free-axis search/decisions and blocked-axis search/decisions. Blocked
search uses ordered explicit compensation requests in the offline bridge.
`validate_replay.py` freezes scripts and binaries inside each new result directory.

`process_flow.rs` owns dispatch over a `Stages` implementation; its current probe
checker validates ordering and state mutations, not a complete native stage
implementation. `linux_events.rs` encodes bounded Linux pen events. The separate
`pen-output-check --metadata-only` binary exercises uinput creation/destruction
with release events only. Neither is an installed replacement pen service.

`--magnitude-flow` replaces the complete magnitude subflow and supersedes
`--magnitude` leaf hooks. `--power-assembly` owns window assembly/validity;
`--analog-zero` owns calibrated analog voltage and distance processing;
`--signal-clean` owns auxiliary/corner subtraction and whole tip/ring cleaning.
The complete magnitude bridge shadow-checks each invocation against the reference
and saves bounded whole-call cases. All these bridges are offline validation
adapters. Analog distance has documented ARM64 NaN-sign differences in synthetic
cases; it must not be described as bit-exact across architectures.

`--pre-solver` connects phase/trend checks, amplitude decisions and ring validation.
`--tilt-flow` connects ring centroids, centroid/model tilt, model-distance inference
and prediction dispatch. The checker takes `--models PROGRAMS.json` for the
private lowered model data; no model data is embedded in the executable.
`--feature-flow` is the in-progress whole edge/model feature bridge. Like the
magnitude/tilt adapters, it saves bounded per-call shadow comparisons. Captured
model-dependent cases can be rechecked using `validate_saved_cases.py --models`.

Whole-call integration flags added on November 10:

- `--feature-flow`, `--ink-support`, `--ink-flow`: feature/model preparation,
  border/ring support and complete ink processing.
- `--position-flow`, `--beacon-flow`, `--analog-pressure`, `--pressure-flow`:
  position and its beacon/pressure callers.
- `--track-flow`, `--filter-flow`, `--smoothing-flow`: track preparation and
  allocation, coupled IIR/Kalman selection, and complete report smoothing.

These are offline differential adapters. They retain bounded JSONL per-call
cases, compare reference and Rust state, and keep the saved recording's reference
execution as the replay driver. Native outer-flow checks invoke native nested
position processing and verify the prepared inputs. They do not install a daemon.
The `position_flow::Runtime` adapter invokes native position processing directly;
production callers do not use the JSON checker. Smoothing owns its angle histories
as vectors; its comparison normalizes the reference's vector pointer headers and
compares the actual history values separately.

`validate_saved_cases.py CASES BINARY NEW_OUTPUT --models PROGRAMS.json` rechecks
captured calls. Model input is required by `feature-flow-check` for prediction,
ink, position and their callers. Detailed evidence and ARM64 numeric limits are
in `docs/pen-manager-runtime.md` at the repository root.

`--report-pipeline` validates the complete native shared report arena;
`--post-runtime` additionally validates normal-path outer postprocessing with
real native zero-force, track, speed and report stages. The latter currently
requires `--report-pipeline --track-flow --zero-force --speed`, and captures
whole-call cases in `.post-cases.jsonl`. These remain offline oracle comparisons.
`post_flow` supplies control flow; `post_runtime` supplies concrete post stages;
`process_runtime` supplies concrete signal stages with caller-selected calibration.
These library bindings are not a deployed daemon. See `docs/pen-manager-runtime.md`
for coverage and remaining integration work.


Native startup and device transport:

```sh
# Export/verify initialized private data using offline tooling.
python tools/duo2-pen-core/export_calibration.py PRIVATE_FIXTURE.zip NEW_BUNDLE_DIR
# Replay harness accepts recorded bundles; no Python algorithm is involved.
native-replay-check BUNDLE_DIR REPORT_DESCRIPTOR < queries.jsonl
# Read-only device check: no uinput creation, controller writes or persistence.
pen-daemon /dev/hidraw0 BUNDLE_DIR --shadow 30
# Live mode requires the existing pen worker to be stopped first.
pen-daemon /dev/hidraw0 BUNDLE_DIR --emit /var/lib/duo2-rust-pen/history
```

The live daemon rejects recording-specific warm-state seeds and requires the
pinned D6 descriptor. `deploy/` contains the staged service override and fallback;
touch workers remain responsible for controller setup. Android telemetry sinks
are omitted; algorithm-facing telemetry state transitions remain native.

The 2026-11-10 device deployment is active and user-validated for hover/drawing
on both screens. Executables are in
`/usr/local/libexec/duo2-rust-pen-20261110-01`, private calibration/history under
`/var/lib/duo2-rust-pen`. The trial timer is cancelled; service failure restores
iptsd. The first shadow capture's physical-window rejection is still unexplained,
and edge/corner improvement is unverified. See `docs/pen-manager-runtime.md`.

Follow-up mapping correction is active: each native panel maps independently to
half the Linux tablet range, removing the physical hinge from desktop space.
User verified both inner edges reachable and aligned on the corrected live
trial; its timer is cancelled. The earlier startup missing-bounds failure and
long-term stability remain open.

Final switchover build also waits for the controller's first bounds section
before processing startup windows, fixing the captured zero-ROI failure.
Host corpus parity, 45 library tests and ARM64 startup/recovery replay pass.
The final daemon is installed, restarted successfully, and selected by the
persistent pen-service override; failure fallback is retained. No trial timer
remains active. Cold-boot and long-term validation remain outstanding.
