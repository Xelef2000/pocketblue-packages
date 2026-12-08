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
and with both internal panels enabled (the docked policy). The package also selects the validated ModemManager quick suspend/resume mode,
with both required modem crash fixes enforced by its dependency. Installation
does not start or enable the lid service; deployment enables it explicitly.

Build with the matching libssc development header/library and GLib/GIO:

```
cc -Wall -Wextra -Werror duo2-lid.c -o duo2-lid \
  $(pkg-config --cflags --libs libssc gio-2.0 glib-2.0)
cc -Wall -Wextra -Werror test-hall-event.c -o test-hall-event
./test-hall-event
```

The initial ARM64 development binary uses the upstream v0.4.4 sensor header
and the device's installed library ABI. Evidence and build inputs are retained
under `artifacts/sleep-lid-20261112/`. Physical lid wake and three repeated RTC cycles passed with the paired input,
modem and Shell fixes. Long-sleep reliability and intermittent desktop stalls
remain under investigation.
