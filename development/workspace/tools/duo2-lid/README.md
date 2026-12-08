# Duo 2 lid switch (development)

This small native daemon uses the existing C libssc/GLib transport. It subscribes
only to the validated closed-end Hall SUID
`003335303235204c:4c4148204d484f52`, rejecting the folded-back sensor. libssc
0.4.4 requests APSS wakeup delivery; the SLPI must remain running and wake-enabled.
A userspace virtual input device alone cannot wake a suspended CPU.

`--observe` logs validated transitions without creating an input device.
`--emit` creates a Linux `EV_SW/SW_LID` device, which logind handles according
to its configured lid policy. No direct suspend calls or polling are used.
Malformed, missing and unreliable samples are ignored. Startup fails if no
valid sample arrives within 45 seconds. The service binds its lifetime to SLPI.

The companion logind configuration applies suspend on battery, external power,
and with both internal panels enabled (the docked policy). Deploy it only for
a readiness-gated live trial. No files here are installed/enabled automatically.

Build with the matching libssc development header/library and GLib/GIO:

```
cc -Wall -Wextra -Werror duo2-lid.c -o duo2-lid \
  $(pkg-config --cflags --libs libssc gio-2.0 glib-2.0)
cc -Wall -Wextra -Werror test-hall-event.c -o test-hall-event
./test-hall-event
```

The initial ARM64 development binary uses the upstream v0.4.4 sensor header
and the device's installed library ABI. Evidence and build inputs are retained
under `artifacts/sleep-lid-20261112/`. Physical lid closure and SLPI-interrupt opening wake passed, but exposed modem
failures. The two upstream ModemManager fixes pass an RTC sleep test with
cellular traffic afterward. Binary packages are built; patched physical lid
validation, repeated cycles and permanent image deployment remain pending.

## Resume latency recorder

`record-resume.sh ABSOLUTE_NEW_OUTPUT_DIRECTORY [SECONDS]` records a bounded
5–180 second window without initiating suspend or changing input settings.
Run as root in a transient system service so it remains outside user.slice.
It assumes the currently validated desktop user felix, UID1000.
It creates a private trace instance with the boot clock, power suspend/resume
and device callback events, and DRM vblank delivery events. Every second it
makes a two-second-bounded Shell OverviewActive property request and records
start/end times and return status. Exit/termination saves and removes only its
own trace instance. Output directory must not already exist.

Example on this device (stage the script in the dated development directory):

```sh
systemd-run --unit=duo2-resume-record /bin/sh /var/lib/surface-duo2/sleep-lid-20261112/record-resume.sh /var/lib/surface-duo2/sleep-lid-20261112/resume-diagnostic-1 180
```

Start the existing RTC-bounded lid trial only after the recorder reports active.
Use the packaged two-second touch worker for the next baseline; the one-second
candidate did not pass physical sleep/wake acceptance. Collect the output plus
the journal for the same window. Shell property replies do not prove visible
frame presentation; missing DRM events on an idle screen do not prove a hang.
Physical opening time is not directly measured by the userspace Hall log.

The awake smoke check returned five successful Shell replies in 42–65 ms,
saved trace markers, removed its trace instance and left both input services
active. Trace capture across suspend remains to be validated.

## Permanent sleep/lid deployment

`stage-sleep-deployment.py PLAN {stage|migrate|select}` follows the pinned
input deployment workflow, but enables only the packaged lid unit in the new
root's `/etc`. It validates current/retired UKI hashes and exact retired entry
names, archives inactive boot files, preserves the current working root and
rescue payloads, validates every OCI blob, and restores custom rescue entries
after bootc staging. It does not reboot. The booted root's `/etc` is untouched.
`test_stage_sleep.py` checks offline migration and its opt-in failure path.

After boot, run the existing input verifier with the new plan, followed by
`verify-sleep-deployment.py`. The latter checks the packaged emitting lid unit,
modem quick-resume flag, absence of runtime overrides, actual lid input device,
and the active GNOME Shell overlay. Neither verifier replaces a physical lid,
touch, pen and display check. The private November 12 image and evidence live
in `artifacts/sleep-lid-20261112/deployment/`; never publish its firmware layers.
