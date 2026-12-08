# `iio-sensor-proxy` CPU spin

On the Surface Duo 2, `iio-sensor-proxy-3.9-r58` was observed using 99.7% of
one CPU core for its entire lifetime. This is a userspace busy loop, not an IIO
interrupt storm: only the main thread is runnable, while its GLib and D-Bus
threads sleep normally.

Sampling the running process and resolving it against the r58 debug symbols
identified the blocked path:

```text
find_sensors
└─ ssc_light_discover
   └─ ssc_sensor_light_new_sync
      └─ ssc_common_wait_sync_context
```

The stock SLPI firmware does not publish the TXC `ambient_light` SUID, so SSC
light discovery does not complete. `libssc-0.4.4-r58` waits for synchronous
operations with:

```c
while (!ctx->finished)
        g_main_context_iteration(g_main_context_default(), FALSE);
```

Because `FALSE` makes the GLib iteration non-blocking, a missing SSC completion
causes this loop to poll continuously and consume a full core. The proxy remains
stuck during startup, leaving all D-Bus `Has*` sensor properties false.

## Resolution

The initial safe workaround was a late Duo 2 udev override which replaced the
generic FastRPC sensor list with only the sensors known to complete discovery:

```udev
SUBSYSTEM=="misc", KERNEL=="fastrpc-adsp*", ENV{IIO_SENSOR_PROXY_TYPE}="ssc-compass ssc-accel ssc-proximity"
```

That immediately removed the invalid light probe without disabling the other
SSC backends. Live validation changed the effective property to exactly those
three entries and eliminated the full-core spin.

Subsequent generic SUID discovery established that the firmware does expose the
standard lux payload, but under the on-change data type `ambient_light_oc`
rather than `ambient_light`. The final package therefore:

1. adds an opt-in `LIBSSC_LIGHT_DATA_TYPE` override to libssc, leaving the
   upstream default unchanged;
2. sets that override to `ambient_light_oc` in the Duo 2 systemd service
   drop-in; and
3. advertises `ssc-light` again alongside compass, accelerometer, and
   proximity in the late udev rule.

This final configuration does not enter the missing-`ambient_light` wait loop.
It was validated with low idle CPU use, `HasAmbientLight=true`, live lux
updates, and compositor-driven automatic brightness on both panels. The old
proxy process had consumed 4 h 28 min of CPU during 4 h 28 min of wall time;
neither the temporary three-sensor workaround nor the final
`ambient_light_oc` configuration reproduced the spin.

This device rule fixes the deployed failure. Independently, libssc should make
its synchronous wrappers block efficiently and implement bounded
timeout/cancellation; that would prevent a missing or unresponsive SSC sensor
on any device from causing the same busy loop.
