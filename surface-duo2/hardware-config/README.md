# Static hardware configuration

`surface-duo2-hardware-config` contains only the accepted r55 audio UCM and
combined pen digitizer descriptions. It does not enable services, manipulate
drivers, flash partitions or provide firmware. The source texts are identical
to the recovered package payload in `../reference/device-r55`.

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
