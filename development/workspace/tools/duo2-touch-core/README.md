# Duo 2 Rust touch core

Rust implementation of the independently reconstructed D6 touch pipeline.
Python is used for offline reference validation only. The existing device touch
workers remain active. The first bounded visible-input trial failed user validation (no touch),
and the user confirmed the original touch path works after restoration. This crate is not the persistent touch service.

The core owns packet decoding, retained panel pairing and timing, segmentation,
feature extraction and classification, detector lifecycle and policy, firmware
handoffs, persistent tracking, coordinate filtering and native report output.
It forbids unsafe Rust. `linux_touch` adds gap-free per-panel mapping and type-B
slot events, but does not open uinput.

`pipeline` preserves the synchronized, paired Android reference path.
`independent` is a separate Linux adapter: each asynchronous receiver has its
own detector/tracker and a neutral opposite panel. It never matches unrelated
receiver cycle counters or reuses the other receiver's old contacts. This adapter
currently has heat-only, flat, inactive-pen validation; firmware-only live
coordinates, pen interaction and posture changes require further work.

`touch-shadow` is a bounded (1–60 seconds), read-only device transport. It checks
the D6 identity and descriptor, accepts only checksum-pinned private research
profiles, and initializes tracker state without native pointers. It emits no
Linux input and makes no controller or service changes. This pinned fixture
loader is for shadow testing, not the final configurable runtime profile API.
Other `*-check` executables replay validation queries on host or ARM64.

```sh
rustup run stable cargo test --offline --manifest-path tools/duo2-touch-core/Cargo.toml
rustup run stable cargo clippy --offline --manifest-path tools/duo2-touch-core/Cargo.toml --all-targets -- -D warnings
rustup run stable cargo build --offline --release --manifest-path tools/duo2-touch-core/Cargo.toml --bins
```

Full paired validation:

```sh
python3 tools/duo2-touch-core/validate_pipeline.py \
  tools/duo2-touch-core/target/release/pipeline-check \
  artifacts/touch-re-work/rust-tracker-research-profile-20261110-01.json NEW_OUTPUT
```

This compares every complete tracker output buffer on all 19 saved recordings.
`validate_tracker.py` additionally compares all persistent tracker records,
histories, flags, groups and output. Compressed queries support independent
ARM64 replay. `validate_independent.py` compares saved live Linux heat packets
against two isolated reference engines and checks Linux mapping/slot acceptance.

See [the integration log](../../docs/touch-rust-runtime.md) for exact evidence,
architecture coverage, the live receiver mismatch and remaining deployment work.

`touch-trial` is the bounded visible transport. Its staged systemd service runs
for 60 seconds, with an 85-second systemd limit and `ExecStopPost` restoration
of the original touch workers. It uses the existing D6 controller activation
sequence and pen proximity lock, and rejects unvalidated firmware-only live
coordinates. Launch only when the user is ready to observe touch behavior.

`touch-transport-check [PROFILE_DIRECTORY SHADOW_JSONL]` exercises uinput and
libinput on the separate `seat-duo2-check` seat. Without arguments it uses
synthetic tap/drag/multitouch snapshots; with arguments it replays a saved shadow
capture at recorded timing. It refuses emission unless the diagnostic udev seat
rule has applied. It never opens the controller or changes existing services.
`touch-trial --isolated-shadow` uses the normal live loop with read-only hidraw,
separate diagnostic device names, and the same required seat isolation.
