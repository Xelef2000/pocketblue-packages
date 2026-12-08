# Duo 2 tablet proximity-out crash

2026-11-11 packaged deployment: the Duo now boots mutter/mutter-common
50.5-1.fc44.duo2.1 from the vendor library path. This RPM carries only the guard,
not the test-only exports. The Rust package selects vendor Mutter for user and
greeter sessions; the earlier local-library deployment below is historical and
retained for old-root rollback. Source spec/patch are in
`pocketblue-packages/surface-duo2/mutter`; image and runtime verification are in
`artifacts/touch-re-work/input-deployment-20261111/`.

`guard-tablet-proximity-out.patch` targets Fedora's Mutter 50.5 source. It keeps
surface/cursor cleanup while avoiding a NULL current-tablet sprite update.

The captured ARM64 GNOME core proves this immediate fault. It does not prove
why the tool lacked a current tablet or that an earlier desktop freeze shares
the cause. Evidence and source-device identification are recorded in
`artifacts/touch-re-work/pen-envelope-visible-20261111-01/analysis.md`.

`tablet-proximity-out-regression.patch` adds a standalone GLib test linked to
Mutter itself, with test exports for tool construction, update and destruction.
It passes a real Clutter proximity-out event to a tool with no current tablet,
then repeats cleanup. It requires no display, compositor session or input seat.
The separate `tablet-proximity-out-test.c` is the readable copy of that fixture.

`build-and-check.sh` is for an isolated Fedora 44 ARM64 container with the exact
`mutter-50.5-1.fc44.src.rpm` installed at `/tmp/mutter.src.rpm`, its build
dependencies installed, and this directory mounted at `/work`. It prepares the
RPM source, builds the regression, requires the unpatched program to SIGSEGV,
then applies the guard and requires success. Test logs are written here.
It does not install libraries or restart any services on the Duo.

The independent Rust diagnostic is `pen-transport-check` in `duo2-pen-core`.
Its udev rule assigns only its named test device to `seat-duo2-check`; it refuses
to emit unless that assignment is verified. The synthetic ARM64 kernel/libinput
check passed 40 ordered proximity cycles and 40 contact pairs including eraser
switches, leaving GNOME PID 47614 and all original input services unchanged.
This is not a replay of the crashing trial.

Build provenance: upstream Fedora source RPM SHA-256
`9da8b1f94a05b91e638d2975e1e2fa528e1f8f544e7bb0b8c0c68efde1fdcdfc`.
The working builder is `duo2-mutter-proximity-build`. For speed its GCC 16.2.1
ARM64 cc1 was replaced with a wrapper invoking the host's matching GCC 16.2.1
AArch64 cross-compiler cc1, while retaining the container headers, GCC driver,
assembler and linker. The original cc1 is retained as `cc1.arm64`. The wrapper,
native runtime dependencies and ARM64 object probe are recorded under
`artifacts/mutter-proximity-fix-20261111/`; an unmodified emulated compiler can
also run the build script, more slowly. This is a local test build, not a
reproducible or signed Fedora release package.

Verified results (2026-11-11): the unpatched test exits 139 (SIGSEGV); the
patched test passes in both debug and optimized builds. The optimized regression
also passes natively on the Duo with its existing Clutter/Cogl libraries.
`gnome-shell --version` succeeds with the candidate loaded; `ldd -r` reports no
missing dependencies or symbols. Evidence is in `unpatched-run.log`,
`patched-run.log`, `optimized-build.log`, `device-candidate-check.log` and
`staging.log` under `artifacts/mutter-proximity-fix-20261111/`.

The candidate is staged, not active. The service snippet is intended ONLY for
Felix's `org.gnome.Shell@user.service`, under that user's configuration directory.
It is currently stored beside the library and does not affect any service.
Activating it requires a logout/login; preserve open work first. The staged
rollback removes only the exact matching trial snippet and reloads user units;
returning an already running shell to the packaged library also needs a logout.
No production Rust switch or compositor restart has been performed.

2026-11-11 checkpoint: the user session now maps the guard and passed combined
Rust input trials. An additional instance-specific override is staged at
`/etc/systemd/user/org.gnome.Shell@gdm.service.d/90-duo2-tablet-proximity.conf`
for greeter validation. It has not yet been observed in a running greeter.
The rollback checks both snippets before deleting either, then reloads available
user managers. Existing processes retain their mapped library until logout.
