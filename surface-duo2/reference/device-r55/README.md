# Recovered device package r55

These are the 37 text payload files recovered from the saved
`device-microsoft-surface-duo2-0.1-r55.apk`, not a reconstruction from an old
APKBUILD. `provenance.json` records the archive SHA256, per-file hashes, original
permissions and six symlink targets. Symlinks are recorded rather than recreated;
this directory must not be copied directly into an image.

The package declares the MIT license in `.PKGINFO`. No firmware or executable
binary is included. Shell/Python helpers are retained as source text. This does
not recover the original packaging recipe, nor prove that files currently on
the phone have not subsequently received runtime overrides.

This is a porting reference. In particular:

- Do not install pmOS mkinitfs manifests or swclock masking files into Fedora.
- Do not reuse the hard-coded `/dev/hidraw0` worker selection without review.
- The suspend hook controls GPU power, Bluetooth drivers and sensor processes;
  it requires a Fedora service/dependency/SELinux audit before enabling it.
- The sensor configuration depends on the patched libssc/proxy stack.
- The backlight environment property depends on compositor integration.
- The audio and libwacom subset is packaged separately in `../../hardware-config`.

Run `python3 -m unittest discover -s tests -v` from the package repository to
verify the recovered files and the unchanged hardware/input source subsets.
