# Phase 15 — Battery and charging

## Current status

The Surface Duo 2 battery and wired/wireless input supplies are available through
the upstream Qualcomm PMIC-GLINK battery manager.  The stock ADSP firmware boots,
publishes `PMIC_RTR_ADSP_APPS`, and provides the `msm/adsp/charger_pd` service.
Battery presence, capacity, voltage, current, temperature, health, charge
counter, state of health, and USB source telemetry have been read successfully.

The battery was full during the initial validation, so it reported
`Discharging` and zero battery current even though the USB supply was online.
Active charge current still needs to be verified after partially discharging
the device.

The same state was observed later at 97%: both PMIC-GLINK and UCSI wired
supplies were online, UPower correctly reported that AC power was present, but
battmgr still supplied `Discharging` with zero battery current. GNOME therefore
showed a non-charging battery icon. This is not yet evidence of a UI bug; retest
below the firmware's recharge threshold and only change the driver if positive
charge current still has the wrong battery status.

UCSI, connector orientation, data role, power role, and USB gadget networking
now operate with ADSP running.  The firmware handoff initially left the USB2
UTMI PHY in overridden, non-driving mode, which prevented the device pull-up
even though DWC3 still had device role and valid VBUS.  Reapplying device mode
now releases those overrides.  USB SSH survives a cold boot and recovers after
a live ADSP stop/start.  UCSI reports `usb_power_delivery`, but the negotiated
PD contract has not yet been measured independently.

## Kernel and device-tree changes

The device tree now contains a PMIC-GLINK platform device:

```dts
pmic-glink {
	compatible = "qcom,sm8350-pmic-glink", "qcom,pmic-glink";
};
```

ADSP is enabled for automatic boot.  Its exact stock firmware is included in
the test initramfs so it is available before the internal root filesystem is
mounted.  The kernel profile enables:

- `CONFIG_QCOM_PMIC_GLINK=y`
- `CONFIG_BATTERY_QCOM_BATTMGR=y`
- `CONFIG_TYPEC=y`
- `CONFIG_TYPEC_UCSI=y`
- `CONFIG_UCSI_PMIC_GLINK=m`

The primary SM8350 controller was converted from the legacy wrapper plus child
DWC3 representation to the flattened `qcom,snps-dwc3` representation.  This
allows the Qualcomm glue's role notification to reapply device mode to the
USB2 PHY.  Entering `PHY_MODE_USB_DEVICE` now clears three firmware-owned UTMI
controls:

- `OPMODE_NONDRIVING` in `USB2_PHY_USB_PHY_UTMI_CTRL0`
- `USB2_SUSPEND_N_SEL` in `USB2_PHY_USB_PHY_HS_PHY_CTRL2`
- `UTMI_PHY_DATAPATH_CTRL_OVERRIDE_EN` in `USB2_PHY_USB_PHY_CFG0`

Enabling ADSP changed remoteproc enumeration: ADSP became `remoteproc0` and SLPI
became `remoteproc1`.  The old SLPI service incorrectly addressed
`remoteproc0` by number and started ADSP.  It now resolves the remoteproc whose
`name` is `slpi`, so SLPI starts correctly regardless of enumeration order.

## Validated telemetry

Initial battery validation used kernel build `#135`:

- Image SHA-256: `ca86278bb0fb08765a2007b31394b9065bb05458b23dcf6ec673378659a1ed62`
- DTB SHA-256: `e50477e6549e4ee9e03311ec813ddf681f31643c9923d0c7d118cd3c9d54ac7d`

After starting ADSP:

| Property | Observed value |
| --- | --- |
| ADSP | `running` |
| Charger RPMSG endpoint | `PMIC_RTR_ADSP_APPS` |
| Battery present / health | `1` / `Good` |
| Capacity | `100%` |
| Voltage | `4.339470 V` |
| Current / power | `0 A` / `0 W` at full charge |
| Temperature | `40.0 C` |
| Charge counter | `3.579 Ah` |
| State of health | `100%` |
| USB online | `1` |
| USB type | `SDP` |
| USB voltage | approximately `5.2 V` |
| USB current | approximately `0.4-0.9 A` during sampling |
| Advertised USB current limit | `3 A` |
| Wireless input | offline |

The battery temperature is also registered as thermal zone
`qcom-battmgr-bat` and reported `40000` millidegrees Celsius.

An unplug/replug test produced the expected source transition:

```text
13:41:31 usb=1
13:41:33 usb=0 voltage=0 current=0
13:41:35 usb=1 voltage=5.206 V current=0.506 A
```

This confirms physical wired-source detection and notification after ADSP and
charger service startup.

## USB firmware-handoff finding

Before the fix, the USB gadget disappeared immediately after stock ADSP
startup.  Three isolation tests produced the same result:

1. UCSI driver disabled.
2. UCSI disabled and `pmic_glink.altmode.0` unbound.
3. Complete `qcom_pmic_glink` platform driver unbound before starting ADSP.

In every case ADSP authenticated, reached `running`, and the gadget disappeared
while Linux and Wi-Fi remained alive.  QSCRATCH was unchanged across the
failure and showed valid VBUS.  A full Qualcomm-wrapper reprobe restored the
gadget, narrowing the fault to the PHY.

A temporary read-only register probe then found the failed PHY state:

```text
UTMI_CTRL0    (0x03c) = 0x09090909
HS_PHY_CTRL2  (0x064) = 0x0e0e0e0e
CFG0          (0x094) = 0x01010101
```

Clearing only the three bits listed above changed those values to
`0x01010101`, `0x06060606`, and `0x00000000`; the UDC immediately moved to
`configured` and `usb0` came up.  The integrated fix produced the same clean
values after cold boot and after an ADSP stop/start, without the diagnostic
module or a wrapper reprobe.

The integrated validation image and flattened DTB are:

- Image SHA-256: `96d7fd36dfa416b9dee1bbee4bd1f27408d70d1854a9693a791fbaacbf79ad61`
- DTB SHA-256: `b1c7e530a9cf580adca569195ae2122740bcc5b4382dd1b1e34fc2b88857edd0`
- Initramfs SHA-256: `b37dc38cacbc6561a7a2eddafa0f8315895beb51a6287ad0587202f90846b506`

Cold boot reached ADSP `running`, UDC `configured` at high speed, `usb0` up,
and direct USB SSH.  A detached ADSP stop/start test again returned the UDC to
`configured`, restored USB SSH, and left the three PHY registers in the clean
state.  Runtime ADSP restart does, however, leave battery RPC reads temporarily
returning `EAGAIN` and UCSI logged a failed write; service restart recovery is a
separate remaining issue.  Unbinding and rebinding only the `ucsi_glink` and
`qcom_battmgr` auxiliary clients did not recover either RPC interface, so the
missing recovery lies at the PMIC-GLINK/RPMSG service or SSR-notification layer.
USB networking remained configured throughout that reprobe attempt.

The normal systemd-boot default remains `pmos-duo2.conf`; the fixed Phase 15
kernel is still isolated in `pmos-phase15-adsp-autoboot.conf`.

## SM8350 charge-level and desktop validation

Kernel r36 backports the August 2026 upstream qcom-battmgr charge-level series.
SM8350-class firmware does not send `BATTMGR_BAT_INFO`, so the driver previously
left its unit at mWh and rejected valid charge-domain properties with
`ENODATA`.  The firmware's `BATT_CHG_COUNTER` is also remaining charge on this
class, not a monotonic lifetime counter.  r36 selects mAh for this firmware and
exposes that value as `CHARGE_NOW`.

Kernel r37 additionally rejects the firmware's transient `0xffffffff` sentinel
for full/design charge as `ENODATA`, rather than exposing an impossible
negative capacity.

The Duo 2 independently confirms the upstream observation.  Before r36 at
37%, `charge_counter` was `1376000` uAh, `charge_full*` returned `ENODATA`,
`charge_now` was absent, and UPower reported zero energy.  After r36/r37:

| Property | Observed value |
| --- | --- |
| Capacity / charge now | `38%` / `1.404 Ah` |
| Learned/design full charge | `3.685 Ah` / `4.340 Ah` |
| UPower energy / full | `5.66 Wh` / `14.85 Wh` |
| Battery current | `+1.559 A` |
| Battery status | `Charging` |
| UPower estimate | about `1.5 hours` to full |
| UPower icon | `battery-good-charging-symbolic` |

This also resolves the desktop charging-indicator report.  The earlier test
had online line-power supplies but zero battery current and a genuine firmware
`Discharging` state; line power alone cannot be rewritten to `Charging`
without lying when the active load exceeds the available input.  With a real
positive charge current, the firmware and UPower report charging correctly.

The first r36 read observed the transient `0xffffffff` learned-full sentinel as
`-1000` uAh; r37 now returns `ENODATA` for that value.  On the clean r37 boot
the firmware subsequently supplied a valid `3.685 Ah` learned-full value, so
UPower used it normally.

## Sustained charging and fuel-gauge bus ownership

A later regression test found that charging began normally after boot but
stopped after roughly 70 seconds.  ChargerPD's high-rate diagnostic log showed
that its first full heartbeat became stuck reading both BQ27Z561 pack gauges:
each register failed with status 512 after about 8.35 seconds, the state
machine walked the registers serially, and input fell to the device's
approximately 0.3 A running load.

Several controlled tests excluded the Linux property API, SLPI, USB-PD type,
temperature policy, the Microsoft OS-mode value, and its downstream 200 ms
startup delay.  Caching every Linux battery/USB/wireless property after its
first read did not change the failure.

The hardware ownership differed from Android.  Stock Android leaves QUP
I2C10 and I2C11 disabled, but the mainline Duo 2 DTS enabled both even though
neither had an HLOS client.  Linux therefore bound two empty `geni-i2c`
adapters and claimed GPIO44/45 and GPIO48/49, while ChargerPD uses those buses
for the two pack gauges.

A live proof unbound both controllers and restarted ADSP.  Both gauges then
initialized immediately, firmware heartbeats completed every ten seconds in
about 0.6 seconds, and nine consecutive heartbeats retained charging with
1.956--2.170 A requested.  Kernel r49 makes that ownership permanent by
disabling I2C10/I2C11 in the device DTS.  It also removes the diagnostic
one-shot property cache and the high-volume ChargerPD-to-kmsg relay.  On a
clean r49 boot no adapters appeared for those controllers, ordinary live
power-supply properties remained responsive through 165 seconds, and status
remained `Charging` rather than entering the former timeout path.  After more
than three minutes the live interface reported `+1.608 A` battery current and
`1.337 A` USB input at 92% and 42.0 degrees C, confirming that sustained
charging—not only telemetry—was restored.  A complete lower-state charge
remains required to validate capacity increase, termination, and recharge
behavior.

## Remaining work

1. Make battery-manager and UCSI clients recover cleanly after an ADSP runtime
   restart.
2. Validate host enumeration, repeated cable orientation/role changes, and the
   actual negotiated USB-PD voltage/current contract.
3. Add charge-threshold support.  The upstream SM8350 descriptor is read-only;
   writable start/end thresholds currently exist only for newer variants.
4. Validate thermal charging limits, low-battery handling, and complete
   charge/discharge cycles.
5. Complete a lower-state charge through termination and verify automatic
   recharge without rebooting.

Evidence is summarized in `artifacts/phase15-battery-validation.txt` and
`artifacts/phase15-usb-handoff-validation.txt`.
