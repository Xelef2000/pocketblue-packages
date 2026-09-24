# Input workers: staged bring-up package

The three accepted iptsd roles run in separate units (left, right, pen), but
select the D6 HID vendor/product from sysfs rather than assuming `/dev/hidraw0`.
Zero or multiple matching devices fail visibly. The generic iptsd template has
an ExecCondition that skips D6 devices so it cannot compete with these workers;
other device IDs retain their generic worker behavior.

No service is preset or automatically enabled. The target and each worker
assert `/etc/surface-duo2/enable-experimental-input`, which is not supplied by
the package. A controlled test would create that marker and start
`surface-duo2-input.target` after checking D6 readiness. If early startup reaches
systemd's retry limit, resolve readiness first and reset failed units before
retrying. Removing the marker does not stop running workers; stop the target.

This package does **not** yet restore desktop mapping or suspend behavior.
The r55 rules rely on patched kernel topology attributes and compositor support.
Do not install stale mapping rules against an unverified kernel/compositor pair.
First validate the virtual event streams with a backup USB keyboard available;
do not rely on this package as the only input or disk-unlock mechanism.

The package intentionally disables generic D6 processing even without the test
marker. It is a bring-up component, not a drop-in update for a working phone.
No installation has been performed on the existing pmOS device.
