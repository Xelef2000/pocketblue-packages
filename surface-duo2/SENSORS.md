# Sensor migration candidates

The available sources are not proven identical to the phone's r60/r4 builds.
Do not describe a successful RPM compilation as restored sensor functionality.

| Recipe | Recoverable behavior | Source baseline |
| --- | --- | --- |
| common/libssc | Error propagation, hinge, posture, diagnostic SUID discovery, opt-in light endpoint | Four r58 patches plus locally preserved 0005 light override |
| surface-duo2/iio-sensor-proxy | Capability broadcasts, accel retries, discovered-sensor reuse, SIGUSR1 stream rearming | Two r58 patches plus locally preserved 0003 resume patch |
| surface-duo2/ssc-hinge-iio | Hinge/posture to transitional kernel IIO interface | Local r3 source; installed r4 still needs reconciliation |

The proxy has a device-specific RPM name, provides `iio-sensor-proxy`, and
conflicts with the distribution provider. There is no automatic replacement;
the image must explicitly select it. Pocketblue's existing common proxy recipe
is unchanged. libssc extends the shared fork package with opt-in light selection
while retaining `ambient_light` as the default for other devices.

## Build order

Use `scripts/build-duo2-sensor-srpm NAME` from the repository root. It downloads
the pinned archive, verifies SHA512SUMS and applies the patch series before
creating an SRPM. It never installs, uploads or accesses the phone.

1. Build libssc in `xelef2000/pocketblue-common`.
2. Wait for libssc-devel 0.4.4-2 or newer to appear in that repository.
3. Build the proxy and hinge SRPMs in `xelef2000/pocketblue-surface-duo2`, which
   has the common repository configured as a build dependency.

Build 11020185 (libssc 0.4.4-2) succeeded on Fedora 44/aarch64. Dependent builds
11020464 (proxy) and 11020465 (hinge) have been submitted. Runtime testing has
not been performed.

Both dependent builds succeeded, as did 11020473 (sensor-state). FastRPC daemon
candidate 11020485 is now submitted. See `hexagonrpcd/README.md` for provenance.

The proxy's hardware-dependent test suite is disabled in the build recipe.
Runtime QRTR/SSC tests remain required on the device; local patch preparation
does not cover them. The proxy retains Alpine's patch fuzz allowance (2).

## Required device integration, not yet enabled

The r55 reference configuration documents the service contract:

- `surface-duo2-slpi.service` needs a compatible patched hexagonrpcd supporting
  `-f`, `-d`, `-s`, `-R`, the firmware registry tree and remoteproc control.
  Do not assume Pocketblue's newer generic hexagonrpc package is compatible.
  Source review of upstream 0.5.0 confirms these command-line options exist;
  this alone does not establish the custom registry/pre-arm behavior. In
  particular, our recovered patches implement registry writes and renames
  below the configured device directory. The old `/usr/share/qcom/...` location
  cannot be assumed writable in a bootc deployment. Design writable state under
  `/var` before enabling this service; do not make `/usr` writable as a workaround.
- Both proxy and hinge must require/start after SLPI.
- The proxy needs `LIBSSC_LIGHT_DATA_TYPE=ambient_light_oc`; probing upstream's
  absent `ambient_light` endpoint can spin indefinitely in the synchronous wait.
- Both FastRPC nodes need the r55 mount matrix so discovery order cannot flip
  rotation. Those rules must be device-scoped when ported to shared packages.
- Resume recovery has a dependency on the proxy's SIGUSR1 handler and kernel
  stream behavior. Never send this signal to an unpatched proxy.
- Review Fedora SELinux, service lifecycle, registry firmware permissions and
  kernel hinge interface before enabling any of these services in an image.

Service files are packaged without a device preset here. Full-device presets,
firmware and suspend hooks remain outside these three candidate recipes.

The `sensor-state/` package now provides a tested first-use initializer for
`/var/lib/surface-duo2/sensors` and a dependency-activated preparation unit. The
private-mount drop-in is documentation only, not automatically installed into
the daemon unit. Seven synthetic-state tests and the local RPM build pass;
actual DSP writes, mount integration and SELinux still require validation.

`sensors/` now packages the private mount and service ordering, but every sensor
entry unit asserts the opt-in marker `/etc/surface-duo2/enable-experimental-sensors`.
The marker is not supplied. Platform checks protect start/cleanup and scope the
udev matrix to the exact Duo 2 compatible string. The package is not in the image
target yet. See its README for testing prerequisites and generic-listener policy.
