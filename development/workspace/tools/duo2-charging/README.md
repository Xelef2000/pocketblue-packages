# Surface Duo 2 USB charging

The charger firmware can reset USB input current to 100 mA after reconnect,
causing the battery to drain while connected. The helper restores the
qcom-battmgr USB supply's own advertised `current_max`. It does not use the
separate UCSI supply's larger value or alter thermal or battery limits.

Install the helper executable in `/etc/duo2-charging/` and the service and
timer in `/etc/systemd/system/`, then run:

```sh
systemctl daemon-reload
systemctl enable --now duo2-usb-current-limit.timer
systemctl start duo2-usb-current-limit.service
```

The persistent timer checks every ten seconds, covering boot, replug and
firmware resets without depending on a power-supply uevent. Stop and disable
the timer to undo automatic adjustment. Actual charging speed still depends
on the source, device consumption, temperature and battery charge level.

## Charger diagnostic polling

The pb3 kernel includes the optional `qcom_pmic_pdcharger_ulog_rpmsg` debug
driver built in, plus a patch printing every firmware log line. It requests
an 8 KiB ChargerPD log buffer every second through ADSP even when no trace
consumer exists. This is separate from the functional battery/charger driver.

Runtime unbinding of this driver is unsafe on pb3: a live trial blocked in
`qcom_glink_destroy_ept` -> `rpmsg_unregister_device` -> `device_del` during
its own driver removal. The trial's service and rule were removed, and the
phone rebooted. Do not install an unbind workaround. Disable the optional
debug driver in a future kernel build instead; runtime ADSP wake suppression
is a separate suspend experiment.

## Standby battery priority (December 8)

The user selected low standby power over incoming cellular calls/texts during
suspend. `90-duo2-modem-low-power.conf` overrides ModemManager's quick-resume
mode with its full low-power mode. Install in
`/etc/systemd/system/ModemManager.service.d/`. This requires the patched
ModemManager 1.24.2-3.fc44.duo2.3 currently on the Duo.

Install `duo2-modem-resume` executable in `/etc/duo2-charging` and
`91-duo2-modem-resume.conf` in
`/etc/systemd/system/systemd-suspend.service.d/`. After thaw it restores the
QRTR0 DMS operating mode and queues ModemManager restart to reprobe the modem.
It skips this when NetworkManager's WWAN radio setting is disabled. QMI online
alone did not recreate the modem object on this build. Automatic reattachment
was verified after an RTC cycle; it takes roughly ten seconds after resume.
User-selected radio-off recovery and repeated overnight operation remain untested.

The existing `surface-duo2-wake-policy` helper from the wake-policy package is
installed at `/etc/duo2-charging/duo2-wake-policy`, with its pre/post integration
in `/etc/systemd/system/systemd-suspend.service.d/90-duo2-adsp-wake.conf`.
It saves/restores ADSP wake permission without stopping firmware.

`duo2-clock-handover` uses the driver's supported `state_synced` handover on
exactly the pb3 kernel and Duo 2 hardware. Before changing it, it verifies all
GCC consumers except the known Adreno-managed GMU have bound drivers. The timer
tries after boot and retries if drivers are not ready; successful completion
stops the timer. Install executable and units in the same locations as the USB
helper/units, enable the timer, and reload systemd. Other kernels are skipped.
This is a guarded workaround for the missing GMU/platform sync integration.

Verified with normal logind suspend: RTC wake, DDR low-power residency, input
and lid services restored, cellular reconnected, no failed units. Short RTC
trials establish retention/recovery, not an overnight battery-life claim.
To undo: remove the two modem drop-ins, disable clock-handover.timer, reload
systemd and restart ModemManager. Reboot to undo the one-time GCC handover.
