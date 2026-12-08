# Phase 12 — General sensors

## Architecture and initial inventory

The general sensors use the same stock SLPI sensor-PD and Qualcomm SSC
transport validated for the Phase 11 hinge work. The physical buses remain
owned by SLPI firmware; Linux clients consume calibrated or fused virtual
sensors through `libssc` rather than binding the physical I2C devices.

The persistent Phase 11 startup path was active during these tests:
`remoteproc0` was `running`, `surface-duo2-slpi.service` was active, and the
SSC registry service was reachable.

Initial `ssccli` tests established working live streams:

| Function | SSC data type | Observed result |
| --- | --- | --- |
| Accelerometer | `accel` | Continuous three-axis samples around `(1.20, 0.14, 9.89)` m/s² while stationary |
| Gyroscope | `gyro` | Continuous three-axis samples around `(0.0014, -0.0053, -0.0081)` in the units currently printed by `libssc` |
| Magnetometer | `mag` | Continuous calibrated samples, initially around `(95.9, -159.3, -361.8)` µT |
| Compass | fused heading | Continuous heading around 202.6 degrees |
| Proximity | `proximity` | On-change stream opened and reported `FAR` |

The firmware-supplied mount matrices for the three-axis sensors are all zero,
so `libssc` initially fell back to the identity matrix. A console-only D-Bus
test produced all four orientation names, but could not establish their
relationship to the physical display. Graphical validation later showed that
the raw X/Y axes are rotated 180 degrees relative to the panels: after resume,
Mutter applied the identity-derived `normal` transform and turned an upright
Duo upside down. The device udev rule now supplies
`ACCEL_MOUNT_MATRIX=-1,0,0;0,-1,0;0,0,1`. A clean reboot and GNOME login
validated that automatic rotation leaves the display right-side up.

## Hall endpoint sensors

Generic SUID discovery found an on-change `hall` sensor at
`003335303235204c:4c4148204d484f52`. The identifier bytes describe the ROHM
BU52053 Hall path. A standard generic `libssc` open request was accepted and
returned normal attribute/configuration responses. The raw report also
contained message ID 770 with payload `08 00 10 03`. Per the stock
`sns_hall.proto`, this decodes as `SNS_HALL_EVENT_TYPE_FAR` with
`SNS_STD_SENSOR_SAMPLE_STATUS_ACCURACY_HIGH`, proving that the default Hall
endpoint is operational.

The stock registry contains both `bu52053nvx_0` and `bu52053nvx_1`, using SLPI
interrupts 38 and 80. Stock Android identifies their SUIDs as
`003335303235204c:4c4148204d484f52` and
`003335303235204c:4c4148204d484f53`. Generic discovery selects the first,
default SUID.

Phase 30 completed endpoint identification with an opt-in diagnostic selector
in libssc r59. `LIBSSC_DISCOVER_ALL=1` returns the candidates in the opposite
order from the registry default: index 0 is SUID `…4f53` and index 1 is SUID
`…4f52`. Two concurrent on-change clients were held open while a physical
flat -> fully closed -> flat -> fully folded-back -> flat sequence was
performed with lid-triggered suspend temporarily inhibited. SUID `…4f52`
changed only at fully closed and back to flat; SUID `…4f53` changed only at
fully folded-back and back to flat. Together with each initial FAR event, this
validates both independent FAR -> NEAR -> FAR endpoint paths. Normal libssc
behavior remains unchanged unless both diagnostic environment variables are
set.

The reusable arbitrary-data-type tools are:

* `tools/ssc-suid-probe.c` for SUID and attribute discovery;
* `tools/ssc-raw-probe.c` for enabling a generic sensor and recording raw SSC
  event payloads; and
* `tools/ssc-hall-probe.py` for selecting either Hall candidate through the
  libssc r59 diagnostic environment and timestamping its transitions.

## Ambient-light blocker

No `ambient_light` SUID is currently published. Alternate probes for `light`,
`als`, `rgb`, `xyz`, and `color` also returned no sensor, so this is not merely
a `libssc` data-type mismatch.

The stock A12 registry files for both TXC instances are present and were
generated successfully. Each TXC instance defines both `.als` and `.prx`, and
the proximity half is operational. The missing ALS stream is therefore narrowed
to TXC firmware-driver initialization or publication rather than missing
registry data, a missing physical bus, or a generic SSC failure.

The working proximity SUID identifies itself as `PA22A OC` from vendor `TXC`,
confirming that the TXC device, driver, registry, and at least one interrupt
path are operational. The missing `ambient_light` SUID is specifically the ALS
function of that otherwise-live TXC stack. The deployed ALS factory-calibration
tables were compared with the stock persist extraction and match exactly. A
later full TXC registry comparison found only two differences, both unrelated
to ALS: the generated proximity cross-talk defaults are `10`, whereas the
stock calibrated persist values are `180` for both instances.

Existing SSID-125 DIAG captures were decoded to complete the firmware-side
triage. The TXC driver reads device ID `0x11`, parses the ALS registry, and
reaches `publish_sensors=2, als_polling=0, ps_polling=0`. Earlier in startup it
also logs a transient failure to obtain the registry SUID. Together with the
working proximity sibling, this isolates the remaining failure to TXC sibling
sensor publication/state inside the stock SLPI firmware. It is not an AP-side
I2C, regulator, registry-file, `libssc`, udev, or `iio-sensor-proxy` failure.

Phase 30 resolved the AP-side integration by enumerating the additional light
datatypes embedded in the same stock SLPI image. Although `ambient_light`
remains absent, the firmware publishes `ambient_light_oc`, `ambient_light_sm`,
and `lightfusion`. A generic libssc SUID probe resolved all three, and a
temporary configurable light-class build showed that all three return the
standard libssc lux protobuf. `ambient_light_oc` produced one stable on-change
sample, while `ambient_light_sm` streamed at roughly 10 Hz; the former is the
appropriate low-power desktop endpoint.

Temporary libssc r60 therefore adds `LIBSSC_LIGHT_DATA_TYPE`, defaulting to the
upstream `ambient_light` name when unset. Device package r48 sets it to
`ambient_light_oc` only for `iio-sensor-proxy` and restores `ssc-light` in the
Duo 2 udev backend list. Live D-Bus state changed from
`HasAmbientLight=false` to `HasAmbientLight=true`. After enabling GNOME's
`org.gnome.settings-daemon.plugins.power ambient-enabled` setting, the proxy
reported `536.78936767578125` lux and GNOME moved both tiled panel backlights
together from raw `1035` to `1372`. This validates the complete automatic
brightness path without polling or a synthetic userspace light source.

A final physical cover/uncover capture validated actual sensor response rather
than only endpoint plumbing. Starting near 75 lux, covering the sensor drove
reported light through 1.95 lux to 0.18 lux. GNOME reduced both physical panel
backlights together to the flicker-free raw floor of `560`. Uncovering restored
the reading to approximately 75--80 lux and both panel values recovered in
lockstep, settling at `772/772` after the desktop's normal smoothing delay.

## Deferred integration work

1. Validate compositor-driven rotation after installing a graphical image.

## `iio-sensor-proxy`

The SSC-enabled `iio-sensor-proxy-3.9-r55` test package was installed with its
systemd and udev subpackages. Its D-Bus object reports
`HasAccelerometer=true`, `HasProximity=true`, and `HasAmbientLight=false`.
Claiming the accelerometer produced live tilt events and every standard
orientation during a physical rotation test:

`normal`, `left-up`, `bottom-up`, and `right-up`

This validated that the stream could classify all four states, but not their
physical panel convention. The later graphical test identified and corrected
the required 180-degree X/Y mount transform described above.

The first proxy build did not expose compass even though the direct `libssc`
compass client continued to stream a stable fused heading. Verbose startup
traced this to an iio-sensor-proxy SSC backend lifecycle bug: each driver
constructs a sensor for discovery, sends a disable request despite never
enabling it, destroys it, and immediately constructs the same sensor again.
On this firmware the second proximity construction stalls enumeration before
the light and compass drivers are reached.

The first r56 package exposed a patch-formatting error during runtime
validation: only the four static cache declarations had applied, so its binary
still performed duplicate construction. The patch was corrected and verified
in the r57 debug binary, which contains all four retained-sensor objects and
the corresponding transfer paths.

With r57, verbose enumeration no longer showed a second accelerometer or
proximity construction and no longer stalled. The remaining initial
`HasCompass=false` result was a stale udev database entry left from installing
the udev subpackage after `fastrpc-sdsp` had already appeared. Re-evaluating
the rules yielded the intended property:

`IIO_SENSOR_PROXY_TYPE=ssc-light ssc-compass ssc-accel ssc-proximity`

After that refresh, D-Bus reported `HasCompass=true`, and a claimed compass
stream produced continuous headings around 266.8 degrees.

A full reboot validated the real startup path without a manual udev
trigger. The SLPI, hinge feeder, and sensor proxy services were all active;
the four udev tags were present; and D-Bus reported accelerometer, proximity,
and compass available. Ambient light remained unavailable, consistently with
the missing firmware SUID rather than a proxy or udev problem.

The original Phase 12 rootfs had no graphical compositor. The later GNOME
image now validates the complete path from physical movement through SSC and
`iio-sensor-proxy` to Mutter's output transform, including the corrected
device mount matrix. Posture-dependent desktop policy remains Phase 30 work.

Clean-boot testing exposed one final ordering race. D-Bus could activate
`iio-sensor-proxy` while SLPI was still performing asynchronous registry
discovery; the proxy then exited successfully with `No sensors or missing
kernel drivers for the sensors`. The Duo 2 device package now orders the
proxy after `surface-duo2-slpi.service` and uses `Restart=on-success` with a
three-second delay. On the forced-race validation boot it retried once and
then remained active with `HasAccelerometer=true`; the final package-owned
reboot discovered SSC on its first invocation. An explicit service stop still
suppresses automatic restart.

For later SLPI diagnostics, `tools/diag-tcp-broker.py` pairs the outbound
`diag-router -s` connection with QCSuper's outbound `TcpConnector`. The mask
installer in `tools/phase11_diag_messages.py` now programs SSIDs 122--125 as a
small extension instead of the rejected 0--199 request.
