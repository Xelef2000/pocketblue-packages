# Experimental sensor service integration

This package connects the reconstructed FastRPC daemon, writable registry,
sensor proxy and hinge bridge. It is **not validated on Fedora hardware** and
is not installed in the Pocketblue image target yet.

The SLPI, proxy and hinge units all require the administrator-created marker
`/etc/surface-duo2/enable-experimental-sensors`. The package does not create it,
enable any service, or install a preset. Missing markers fail activation rather
than silently skipping SLPI while starting its consumers.

The daemon's private mount namespace presents `/var/lib/surface-duo2/sensors`
at the existing firmware-root sensor path. Other firmware libraries remain
read-only. Registry initialization is ordered before SLPI. Both consumers
require SLPI, and the proxy selects `ambient_light_oc`. Udev checks the exact
Device Tree compatible string before applying the Duo 2 orientation matrix.
Remoteproc start **and cleanup** also check the platform before writing sysfs.

Before a controlled Fedora test:

1. Confirm the Duo 2 kernel/DTB and the legally provisioned matching firmware
   and registry seed. None are included here.
2. Install the explicit device FastRPC/proxy packages, replacing conflicting
   generic implementations. Verify the running binaries, not just package names.
3. Disable generic `hexagonrpcd-sdsp` and `hexagonrpcd-adsp-sensorspd` listeners
   in the image preset. The SLPI unit also conflicts with them, but presets and
   existing enabled state must be reviewed before the first boot.
4. Validate SELinux and the private mount; do not disable SELinux to make this
   work. Preserve calibration state before testing writes.
5. Only then create the marker and start SLPI explicitly, followed by the proxy
   and hinge. Check registry writes, orientation, light, and service failures.
6. Test suspend separately: resume hooks and device behavior are not proven by
   this package and are not automatically enabled.

Removing the marker does not stop services that are already running. Stop them
explicitly before removing it or changing firmware/state. This is an opt-in
test gate, not an authorization or security boundary.
