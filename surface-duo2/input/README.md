# Input workers and suspend recovery

The r6 helper counts CLOCK_BOOTTIME elapsed since a successful controller unbind
against the existing five-second interval, including time asleep. Missing or
invalid timestamps retain the full delay; a fresh unbind resets the interval.
A short RTC trial restored the Rust target in 1.86 seconds (previous logged
baseline 7.29 seconds). Twenty-nine lifecycle tests cover the timing paths and
existing ownership/rollback cases. Long-term reliability is not inferred from
this single cycle.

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

This package does **not** restore desktop mapping. Its suspend workaround
requires a separate `/etc/surface-duo2/enable-experimental-resume` marker, which
is not installed by the base package. The optional `surface-duo2-input-resume`
companion (since 0.1-4) owns this marker as a configuration file and explicitly
opts a testing image into recovery. It preserves active/retrying workers and sensor
proxy intent, stops readers before suspend, unbinds D6, then rebinds and starts
the saved readers after resume (also after a failed suspend). ExecStopPost only
queues recovery: a separate service ordered after systemd-suspend.service and
suspend.target does the rebind and worker startup. This avoids holding the
sleep operation open while recreating input devices in the resuming desktop.
Recovery state is
kept on error, blocking another suspend until it is recovered. It only hooks
ordinary suspend, not hibernate/hybrid sleep. It does not reset SLPI or MPSS,
restart GNOME, change Bluetooth/GPU policy, or reconnect mobile data.
The exact helper has passed observed pb3 hardware trials via temporary runtime
units. Persistent RPM/image SELinux and hardware validation remains pending;
do not equate a container installation test with an on-device resume test.

Two synchronous pb3 resume trials recovered the transport, but after the second,
left-panel UI touches were ignored despite raw/virtual events. Restarting only the
left worker restored touch. Its original resume hotplug preceded logind resume
completion by nine seconds and coincided with Shell disposed-input errors.
Deferred recovery subsequently passed bounded physical tests on 2026-09-30 and
2026-10-01. Separate Shell lifecycle guards were also needed; this is not a
claim that the helper fixes every GNOME input/OSK issue.

The helper refuses a new suspend when active input is already not ready. Its
restore path waits five seconds before binding D6, matching the manual recovery
that succeeded on pb3 on 2026-09-30. This does not prove that the shared supply
is powered off during that interval. pb4 failed the same manual recovery; neither
kernel has a validated automatic suspend fix. First test a pre/post roundtrip
without suspend, then an explicitly observed suspend. The marker remains opt-in.

The r55 rules rely on patched kernel topology attributes and compositor support.
Do not install stale mapping rules against an unverified kernel/compositor pair.
First validate the virtual event streams with a backup USB keyboard available;
do not rely on this package as the only input or disk-unlock mechanism.

The package intentionally disables generic D6 processing even without the test
marker. It is a bring-up component, not a drop-in update for a working phone.
The testing RPMs were installed only in disposable Pocketblue container images;
physical tests used a temporary runtime copy of the helper, not these new RPMs.

## Rust ownership support (0.1-5)

Recovery now preserves either the original three-worker group or the separately
installed `duo2-rust-input.target` group. It rejects mixed ownership and stops
readers from both groups before rebinding D6. Rust pen starts before touch;
recovery retains its saved state on failure. This package does not ship or enable
the Rust daemons themselves.

The same helper passed 25 lifecycle tests on the host and ARM64 Duo, and one
approximately 31-second deep suspend on pb3 on 2026-11-11. Touch and pen worked
after wake without restarting GNOME. That device used a persistent local helper
and systemd overrides, not this newly built RPM. Repeated suspend, full power-off,
and installation of the new RPM in a deployed image remain unverified.

When incorporating this revision into an image, compare the packaged helper with
the live `/usr/local/libexec/duo2-rust-input/input-sleep` before retiring the local
`/etc/systemd/system/systemd-suspend.service.d/duo2-input.conf` and
`surface-duo2-input-resume.service.d/90-rust-aware.conf` overrides. Keep the opt-in
marker and preserve the selected input target; changing packages is not a reason
to switch input ownership.

Release 0.1-7 batches service-state queries with explicit unit IDs and rejects incomplete or ambiguous results before reset. Controller timing and saved service ownership rules are unchanged.
