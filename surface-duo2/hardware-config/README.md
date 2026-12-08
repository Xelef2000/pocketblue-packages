# Static hardware configuration

`surface-duo2-hardware-config` contains the accepted r55 audio UCM and
combined pen digitizer descriptions, plus a speaker-only WirePlumber format
rule since release 56. It does not enable services, manipulate
drivers, flash partitions or provide firmware. The UCM and tablet texts are identical
to the recovered package payload in `../reference/device-r55`.

On October 18, matched -20 dBFS playback was silent through PipeWire's default
S24_LE hardware format but audible through direct 16-bit ALSA. Selecting
S16LE in WirePlumber restored comparable audible playback without changing
amplifier or digital gain. The rule matches both the internal speaker node
and the exact Duo 2 card name; microphones, Bluetooth and USB audio are not
affected. This is a format workaround, not a proven kernel/DSP root-cause fix.
Post-install activation requires restarting the user's WirePlumber or reboot;
the RPM deliberately does not restart services in scriptlets.

Build on a Fedora host, without root:

```sh
work=$(mktemp -d /tmp/duo2-hardware-rpm.XXXXXX)
rpmbuild -ba --define "_topdir $work" \
  --define "_sourcedir $PWD/surface-duo2/hardware-config" \
  surface-duo2/hardware-config/surface-duo2-hardware-config.spec
```

The package is noarch. `%check` verifies the installed files and UCM symlink.
Building it successfully does not validate audio or pen behavior on Fedora;
the matching kernel, input pipeline, compositor and firmware are still required.

Release 58 restores the two panel backlight udev tags selecting a flicker-free
physical minimum of 640. The tags require the matching Mutter hybrid-brightness
patches; they do not clamp sysfs brightness or implement KWin dimming themselves.

## Haptics candidate (December 1)

The 0.1-59 candidate adds a rule before the seat-access rules to identify the
`PM8350B haptics` input device as a feedbackd vibrator and grant active-seat
access. On the current Pocketblue Plasma session the device had EV_FF but no
`FEEDBACKD_TYPE` or user ACL, while Plasma logged vibration failures. This
association is a plausible fix, not yet proof of the failure's cause. The rule
passed `udevadm verify` and the RPM built, but it has not been applied or
physically tested; the USB connection dropped before staging.
