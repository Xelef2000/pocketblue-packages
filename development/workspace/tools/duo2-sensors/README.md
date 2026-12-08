# Offline libssc synchronous-wait candidate

This is an **uninstalled experimental patch**, not a fix for sensor discovery.
The existing `ssc_common_wait_sync_context()` repeatedly iterates the default
GLib context without blocking. If discovery never completes and there is no
work, it can consume a full core. The candidate waits on the existing condition
for up to 10 ms only when an iteration dispatched nothing; it continues to
iterate the same context, and a completion signalled by another thread wakes
it early. It retains the existing **unbounded total wait** and does not supply
missing sensor data, cancel outstanding asynchronous callbacks, or establish
the cause of the 2026-11-25 autorotation failure. It may add up to 10 ms to
otherwise idle dispatch and needs real workload, concurrency and device review.

`bash tools/duo2-sensors/test-sync-wait.sh` copies the locally recovered 0.4.4
source into a temporary directory, applies the patch, and compiles the actual
common source against GLib. It tests main-context completion with low idle CPU
and completion signalled from a separate thread. Set `LIBSSC_SOURCE` to a
matching source checkout if the default artifact is unavailable. Running with
`LIBSSC_WAIT_ORIGINAL=1` reproduces the CPU regression and intentionally fails.
Tests use synthetic callbacks, not QRTR, SSC firmware, SELinux or the phone.
Do not add this patch to the shared package or install it until reviewed and
tested against actual sensor traffic and failure/teardown behavior. A real
bounded-timeout design also needs a cancellable callback lifetime: simply
returning while an async callback still references stack state is unsafe.

`build-libssc-srpm VERIFIED_TARBALL NEW_OUTPUT_DIR` creates a separate source
RPM with the original five recovered patches and this candidate as a sixth.
The input source and patches are checked against the existing SHA512 manifest.
Its prep stage applied all six patches; the resulting source passed the two
host GLib tests. The source RPM has not been built as a complete binary RPM or
tested against SSC hardware. It does not modify the shared package recipe.

Ambient light was physically validated on the earlier pmOS configuration using
`ambient_light_oc`, including cover/uncover and both backlights. The current
Pocketblue sensor package includes that configuration; its current device/image
behavior and startup reliability still require separate verification.
