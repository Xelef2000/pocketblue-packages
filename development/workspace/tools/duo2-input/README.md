# Combined Rust input deployment

## Wake diagnostics (2026-11-13)

`record-evdev.py SECONDS` observes virtual input nodes without grabbing them or
emitting input. It reopens nodes after the suspend helper recreates them and
records event counts, not coordinates. No recorded events alone does not prove
input failure; correlate with the user's actual interaction window.

`record-shell-stacks.py GNOME_PID SECONDS` reads thread kernel stacks and wait
states every 250 ms, pins process identity, and records realtime and boot-clock
timestamps. It does not attach a debugger or stop the process.

`../duo2-lid/record-resume.sh ABSOLUTE_OUTPUT_DIRECTORY SECONDS` records PM,
frame delivery, available MSM GPU frequency/power/submission tracepoints, and
GNOME D-Bus response times in a private trace instance. It saves per-CPU buffer
statistics to identify overwritten or dropped events, then removes the instance.
It does not initiate suspend or alter GPU/input policy. Successful D-Bus probes
do not establish visible rendering or input delivery.

`record-a11y-events.sh ABSOLUTE_NEW_DIRECTORY SECONDS` (5–180 seconds)
resolves the current GNOME Shell connection on the user's accessibility bus
and records only its signal headers using `dbus-monitor --profile`. It records
no event bodies or accessibility labels, does not register an accessibility
event listener, and does not pause GNOME. The recording is size-limited; inspect
`returncode.txt` (124 is expected timeout), `monitor.log`, and `sender.txt`.
A replaced Shell invalidates the sender filter. Monitoring still has overhead;
correlate event timestamps with CPU samples and physical observations rather
than inferring causality from an event burst alone.

For display-only wake trials, hold a bounded
`systemd-inhibit --what=sleep:handle-lid-switch --mode=block` for the entire
trial. The ordinary `sleep` inhibitor alone does not block lid handling with
this device's logind policy. Keep an automatic display-on fallback, verify the
suspend-success counter is unchanged, and confirm the inhibitor is released.
If the counter changes, classify the run as a suspend trial rather than a
display-only comparison. Match physical gesture timing to the recording;
no events can also mean that the gesture window was missed.

All three tools are bounded diagnostics, separate from the live Rust pipeline.
The latest passing and slow-wake evidence is under
`artifacts/input-reliability-20261113/`; the intermittent failure remains open.

`watch-gpu-stall.py GNOME_PID SECONDS ABSOLUTE_NEW_DIRECTORY` watches new kernel
GPU bandwidth-vote timeout messages for up to one hour. It retains at most 120
thread-stack samples in memory, then saves that history, a private rolling GPU
trace and up to ten seconds after the first trigger. Normal expiry and SIGTERM
remove its trace instance and journal reader. It pins GNOME's process identity
and exits on replacement. It changes no input, GPU power or sleep policy; this
is a diagnostic script, not a recovery service. Inspect `status.json` and buffer
overrun counters before interpreting results. A suspend may exhaust its boot-clock
deadline, and a silent freeze without the watched kernel error will not trigger it.

The packaged stack is installed and boot-enabled on the Duo as of 2026-11-11.
It booted root `82ad890059c6bb99…` with surface-duo2-rust-input 0.1.0-2,
surface-duo2-input/resume 0.1-5, hardware-config 0.1-57 and
mutter/mutter-common 50.5-1.fc44.duo2.1. Automated post-boot checks pass;
the user confirmed login, finger taps/drags, pen hover/drawing on both screens
and alignment after rotation. Deployment acceptance is complete; evidence is
tracked in the runtime docs.

## Runtime ownership and paths

`duo2-rust-input.target` owns separate pen and touch services. Touch starts after
pen; both wait for conflicting original workers to stop. A daemon failure stops
the Rust group and restores the original group and its explicit multi-user boot
dependency. Deliberately stopping the Rust target does not trigger fallback.

Units and launchers now come from `/usr/lib/systemd/system` and
`/usr/libexec/duo2-rust-input`. `/etc/surface-duo2/rust-input.conf` selects:

- Touch profiles: `/var/lib/duo2-rust-input/touch`.
- Private pen calibration: `/var/lib/duo2-rust-input/pen-calibration`, currently a
  symlink to the validated 20261110-01 calibration directory.
- Pen history: `/var/lib/duo2-rust-pen/history`.

The RPM excludes private calibration and runtime profiles. Continuous touch uses
`--daemon 0`; bounded diagnostic modes remain available. Pen health checks are
asynchronous, and queued input drains before touch timeouts are applied.
The owner and proximity locks retain their existing `/run` paths.

The packaged suspend helper preserves either Rust or original ownership across
suspend/rebind. It retains the opt-in marker, rejects mixed ownership and keeps
recovery state on failure. It does not reset the desktop. The same helper passed
25 lifecycle tests and one physical deep-suspend/RTC-wake cycle before packaging.

The Rust package requires the patched Mutter release. Its user and greeter
instance drop-ins unset LD_LIBRARY_PATH so GNOME loads the vendor library.
Shared home-directory trial files remain for booting the previous image, whose
vendor tree has no such drop-ins. Local unit/suspend/libwacom overrides were
removed only from the new deployment's /etc. The explicit tablet-output mapping
is retained; no coordinate or hinge-compensation changes accompanied packaging.

## Builds and image migration

Builders live in `pocketblue-packages/scripts`: `build-duo2-rust-input-rpm`,
`build-duo2-input-rpm`, and `build-duo2-mutter-rpm`. The Rust source RPM includes
locked vendored dependencies and small packet regression fixtures. Mutter uses
the pinned Fedora 50.5 source with only the production proximity-out guard.
See `pocketblue/tests/README.duo2-rust-input.md` for the six-package image recipe.

`stage-packaged-deployment.py PLAN stage` verifies OCI blobs and UKI hashes,
archives the specified inactive image, stages through bootc and restores custom
rescue entries. It leaves the old default selected. `migrate` changes only the
new deployment's /etc, using a temporary per-mount writable /sysroot and restoring
read-only state afterward. `select` selects the audited candidate without reboot.
Plan values must come from the image audit and live preflight, not guessed hashes.

After reboot, `verify-packaged-deployment.py PLAN` checks the root digest, RPM
payloads, executable hashes, vendor unit/library paths, suspend helper paths and
non-emitting D6/profile preflight. Physical alignment remains a separate check.

Deployment evidence, source RPMs and rollback plan are under
`artifacts/touch-re-work/input-deployment-20261111/`. On the Duo, backups and the
plan live in `/var/lib/surface-duo2/rust-input-20261111`. The old diagnostic boot
entry retains its original /etc and local runtime. Both rescue entries remain.
The inactive wake-policy UKI was archived to free ESP space; no data partition
was flashed. The `deploy/` files remain the reference local bundle used for
rollback; package building adjusts vendor paths and adds runtime configuration.

## Remaining platform work

The separate Adreno/GMU GPU hang and Android slot-success/retry-counter issue
remain. Full power-off cold boot, repeated/long suspend and true folded
single-screen display disabling are not established by this package deployment.
The prior combined input, rotation and deep-suspend checks remain recorded in
`docs/touch-rust-runtime.md` and `docs/pen-manager-runtime.md`.

## Pending health-check candidate (2026-11-12)

Release 0.1.0-3 is built and staged, not installed. Timed-out asynchronous pen
service checks pause touch output and retry instead of immediately stopping
the group. Active contacts are released and tracking reset before resumption;
confirmed failure or 30 seconds unknown health still fails closed. Validation
and trial state: `artifacts/sleep-lid-20261112/input-health/README.md`.
