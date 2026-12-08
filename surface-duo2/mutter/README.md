# Mutter 50.5 Duo 2 fixes

This is Fedora's 50.5-1 source RPM spec with three runtime patches and a local release
suffix, 1.fc44.duo2.2. The proximity patch preserves cleanup when a pen leaves proximity and
skips the sprite update if its current tablet is already absent. It does not
address the separate Adreno/GMU GPU hang.

Source provenance: upstream mutter-50.5-1.fc44.src.rpm SHA256
9da8b1f94a05b91e638d2975e1e2fa528e1f8f544e7bb0b8c0c68efde1fdcdfc.
Use the tarball extracted from that source RPM. The repository retains the spec
and patch; the build artifacts retain the complete resulting SRPM.

Build in a Fedora 44 ARM64 environment with the upstream build dependencies:

```
rpmbuild -ba --define '_smp_mflags -j8' mutter.spec
```

The local emulated builder uses a matching native AArch64 cc1 accelerator.
For that builder only, add `--undefine _annotated_build` (its ARM64 annobin plugin
cannot load in native cc1) and `--define '_lto_cflags %{nil}'`. These options
leave the remaining Fedora hardening flags enabled. The local build is unsigned.
The normal unmodified ARM64 compiler does not need those accelerator options.

Install mutter and mutter-common from the same release. The runtime patch is
installed in the normal vendor library location, so the earlier user/greeter
LD_LIBRARY_PATH overrides must be retired in the new deployment. Do not remove
an active deployment's overrides before the patched package is available.

The existing regression in tools/mutter-fixes (at the parent workspace root)
reproduces SIGSEGV without the guard and passes with it, including on the Duo.
The RPM does not include test-only exports in the shipped
library. Preserve the regression evidence separately from package build checks.

## Low-brightness regression (November 13)

Restore the accepted pmOS r6 hybrid brightness implementation, including its
idle-queued color updates. Both panel backlights require the hardware-config
0.1-58 udev tag `ID_BACKLIGHT_FLICKER_FREE_MIN=640`. Below that logical value,
Mutter holds physical brightness at 640 and scales reference luminance by the
requested value divided by 640. Higher values restore reference luminance 1.
This preserves the full slider range without entering the flickering PWM range.
The property is opt-in; other backlights retain their existing behavior.

These patches target GNOME/Mutter. Plasma/KWin needs a separate implementation.
A new compositor session is required to load the library and discover the tags.
On November 13 the Fedora trial passed physical minimum-brightness and slider
transition checks on both panels at the 640 floor. The old 560 floor still
flickered on the left. Rotation and wake validation of this fix remain pending.

## Tiled refresh candidate (December 1)

The staged duo2.3 package adds `match-preferred-tiled-mode.patch` to match the
preferred tile's refresh rate, refresh-rate mode and flags to the requested
reference. The installed duo2.2 source lacks this change. The exact 50.5
functions reproduce five failures without the patch and pass all seven focused
cases with it using `scripts/test-mutter-tiled-mode.py`; this is not a full
Mutter test suite or a physical display test. Do not treat the candidate as
installed or verified on the phone until the packaged library, rollback, and
both CRTC rates have been checked in a live session.
