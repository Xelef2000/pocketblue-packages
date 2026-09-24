# Duo 2 iptsd RPM

This ports the accepted pmOS `iptsd-3.1.0-r33` input sources, not the later
experimental touch-edge work. It contains 25 patches and eight auxiliary files.
`SHA512SUMS` is taken from that APKBUILD and covers all imported files plus the
two upstream source archives. `%prep` verifies these checksums before patching.
Patches 0005 and 0006 were not in the accepted source list and are not imported.

The RPM is named `iptsd-surface-duo2`, provides `iptsd`, and conflicts with other
providers so that two implementations cannot own the same paths. It uses the
Fedora GSL package and the pinned CLI11 source archive. Patch fuzz 2 preserves
the original Alpine patch application behavior; no touch algorithm was changed.

The daemon is only one part of the port: the three-worker service orchestration,
udev/SELinux access, suspend ordering and compositor output mapping still need
device integration. Do not install this RPM expecting those to be supplied.

Create an SRPM locally from the repository root:

```sh
scripts/build-duo2-iptsd-srpm
```

This downloads the pinned archives, verifies every checksum, validates `%prep`,
and prints the SRPM location. It does not upload, install, or flash anything.
Dependencies: bash, curl, coreutils, tar, patch and rpmbuild. Compilation is
performed separately in a Fedora 44/aarch64 buildroot.
