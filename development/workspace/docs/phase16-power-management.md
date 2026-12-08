# Phase 16 — Power management notes

## Current status (2026-08-20)

CPUFreq/OPPs, CPU idle, thermal-zone discovery, runtime PM, staged suspend,
and Linux suspend/resume are functional.  The first repeatability run completed
one platform test and four suspend/resume cycles without rebooting.
After the cycles, the original boot ID was unchanged, USB gadget networking
was configured, `wlan0` was up, both DSI connectors reported `connected`, and
there were no SPI-HID, DSI/DPU, or PM errors.

This functional-resume result currently depends on keeping `pcie_0_gdsc`
always on.  That is an intentional bring-up workaround, not the final
low-power implementation.  Phase 30 Qualcomm sleep statistics subsequently
proved that these cycles did not reach AOSS, CX, or DDR collapse.  Wi-Fi
continues to work, but PCIe0 keeps CX voted on and suspended drain cannot be
meaningfully characterized yet.  A proper PCIe quiesce/wake/collapse design
remains open; see `docs/phase30-suspend-drain.md`.

The Phase 16 diagnostic entry is currently the persistent systemd-boot
default at the user's request:

```text
default pmos-phase16-pm-debug.conf
timeout 3
console-mode keep
editor no
```

The normal entry remains available as `pmos-duo2.conf`, and the previous
loader configuration is backed up as `/efi/loader/loader.conf.normal-default`.
The validated diagnostic payload is kernel build `#147`, Image SHA-256
`1ab2cbdb3f83078067a88ae2704396e22279a5f644c7c89b87e9b080919bbc2d`,
with DTB SHA-256
`9d6362251a6c5670909b9091adcd0117c9f0883635a95b5422b8517260181ca0`.

## Suspend blocker investigation

The original `pm_test=platform` failure occurred in `resume_noirq` while
genpd tried to power PCIe0 back on:

```text
pcie_0_gdsc status stuck at 'off'
gdsc_enable
genpd_sync_power_on
genpd_resume_noirq
```

The SPI-HID devices had first needed explicit system-sleep callbacks to stop
their IRQ/workqueue recovery paths during suspend.  With that fixed,
`pm_test=devices` passed and exposed PCIe0 as the next blocker.

Microsoft's downstream DT describes the PCIe GDSCs as votable domains using
the shared GCC collapse register at physical address `0x152128` (GCC offset
`0x52128`), bits 0 and 1.  Mainline SM8350 lacked those collapse-vote fields.
Adding them made the HLOS vote visible and writable, but did not by itself fix
resume.

Targeted register diagnostics established the complete sequence:

* suspend vote: collapse register `0x2 -> 0x3`;
* resume vote: collapse register `0x3 -> 0x2`;
* PCIe0 GDSCR then remained at `0x68282801`;
* CFG_GDSCR remained at `0x010e0000`, without power-up-complete;
* extending the PCIe0 poll from 2 ms to 100 ms produced exactly the same final
  state, ruling out a simple settle-time problem.

Microsoft also makes the PCIe GDSCs children of its CX proxy regulator.  The
mainline experiment therefore attached GCC to `RPMHPD_CX` and added a NOM
required OPP.  Parent ordering became correct, but the failure was unchanged;
`pm_genpd_summary` later showed the GCC consumer at level 256 rather than the
downstream proxy's `0x180` level.  The NOM property is therefore not considered
the proven fix and needs cleanup before upstreaming.

The PCIe interconnect-retention experiment was also negative.  Its diagnostic
messages did not run because DesignWare reported the link as *not suspended*.
The driver intentionally kept its minimal data path active, while genpd still
powered off `pcie_0_gdsc`.  Neither the PCIe root port nor the QCA6490 endpoint
currently exposes an enabled wakeup policy in sysfs.  Preventing PCIe0 GDSC
collapse resolves that active-link/power-domain mismatch.

## Successful validation

With `pcie_0_gdsc` flagged `ALWAYS_ON` in `gcc-sm8350.c`:

1. `pm_test=platform`, synchronous PM, returned on the same boot.
2. A Linux `deep` suspend woke through the PMK8350 RTC and returned on the same
   boot after about 13 seconds.
3. Three additional RTC-woken suspend cycles returned consecutively.
4. A suspend with both RTC wake sources disabled resumed from a
   brief PMK8350 power-button press on the same boot. The `pmic_pwrkey` IRQ
   count incremented; its generic debugfs wake-source counter did not, which
   is an accounting limitation rather than evidence of a different trigger.
5. USB gadget networking, Wi-Fi, both DRM DSI connectors, and SPI-HID remained
   healthy after resume.

Evidence is archived in:

* `artifacts/phase16-platform-pass-build147.txt`
* `artifacts/phase16-deep-repeat-pass-build147.txt`
* `artifacts/phase16-power-key-wake-pass-build147.txt`
* `artifacts/console-ramoops-phase16-build144-gdsc-diag.txt`
* `artifacts/console-ramoops-phase16-cx-parent.txt`
* `artifacts/console-ramoops-phase16-cx-nom.txt`
* `artifacts/console-ramoops-phase16-pcie-long-poll.txt`
* `artifacts/console-ramoops-phase16-pcie-retain-icc.txt`

Next work:

1. Teach PCIe/QCA6490 wakeup policy and only permit GDSC collapse when the link
   and endpoint really enter a suspend-safe state.
2. Remove the temporary GDSC diagnostics, the ineffective CX NOM experiment,
   and `ALWAYS_ON` once safe PCIe collapse/resume works.
3. Confirm nonzero AOSS/CX/DDR low-power counters, then run longer cycling and
   measure suspended drain.
4. Resolve true power-off as described below.

## Power-off restarts the device

Observed on 2026-08-19: `shutdown now` completes the full systemd power-off
sequence, but the Surface Duo 2 immediately starts again, including with the
USB cable removed.  The previous-boot journal reaches `System Power Off` and
`systemd-shutdown`, so this is not a userspace reboot request or USB wake-up.

The current DTS enables the PMK8350 PON power-key input, and the kernel has
`CONFIG_POWER_RESET_MSM` and `CONFIG_POWER_RESET_QCOM_PON`.  SM8350 has no
`qcom,pshold` DT node, however, so the older direct PS_HOLD sys-off driver is
not used.  Power-off therefore reaches the platform through PSCI/firmware.

The strongest current lead is PMIC reset-type programming.  Mainline's
`pm8941-pwrkey` driver marks the `qcom,pmk8350-pwrkey` Gen3 data with
`supports_ps_hold_poff_config = false`; unlike older PON generations, it does
not program `PON_PS_HOLD_RST_CTL` to the shutdown type in its reboot notifier.
If firmware subsequently deasserts PS_HOLD while the PMIC action is still a
hard reset, the observed immediate cold boot is the expected result.

Next investigation:

1. Compare Microsoft Android's Gen3 PON shutdown sequence and relevant PMK8350
   registers with the mainline driver.
2. Determine whether shutdown programming belongs in Linux, Qualcomm secure
   firmware, or Project Mu's runtime reset path on this boot chain.
3. Add address-free register diagnostics before the final sys-off call.
4. Test from an isolated kernel entry with USB removed and preserve the normal
   entry as fallback.

Temporary operational workaround: leave Linux running and set both DSI
backlights to zero instead of requesting power-off.  The last brightness values
can be saved under `/run` and restored over SSH; this avoids the unreliable
panel runtime-disable path as well as the immediate reboot after shutdown.

## Persistent RTC wall clock

Kernel r19 makes the PMK8350 RTC the system clock. Project Mu advertises EFI
time services and its EFI RTC initially probes, but later reads return an I/O
error. The device-specific kernel therefore disables `RTC_DRV_EFI` and aliases
`&pmk8350_rtc` as `rtc0`.

The PMK8350 counter remains read-only, as expected on modern Qualcomm systems.
The standard `rtc-pm8xxx` offset mechanism stores a little-endian four-byte
Unix-time offset in an NVMEM cell at offset `0x7c` of PMK8350 SDAM41. This SDAM
block is unused by the recovered stock Duo 2 tree and was all zero before the
cell was initialized. Project Mu's efivarfs cannot retain newly created
variables, which ruled out the driver's alternative `RTCInfo` UEFI backend.

The first r19 boot registered only `rtc-pm8xxx` as `/dev/rtc0` and the kernel
set the system clock to the correct 2026 timestamp. The generic Qualcomm
`swclock-offset` service then added its old file-based offset again, producing
an incorrect 2083 time. Both swclock systemd units are now masked; device
package r25 installs those masks because `soc-qcom` still depends on the
generic package.

After removing the duplicate userspace adjustment, `RTC_RD_TIME` and
`RTC_SET_TIME` both succeeded. A five-second no-suspend alarm incremented the
`pm8xxx_rtc_alarm` IRQ, a ten-second `rtcwake -m mem` cycle entered and returned
from deep suspend through the same alarm, and subsequent reboots restored the
wall clock directly from PMK8350.

The device was then powered off for an extended period through Project Mu and
booted normally. PMK8350 retained and advanced the clock, confirming both
cold-off retention and that Project Mu does not overwrite the SDAM cell. This
also revealed that the phone's original no-NTP clock used to initialize the
offset was nine hours behind the workstation. After setting the system clock
from the workstation and issuing `RTC_SET_TIME`, the SDAM value changed from
`ed 10 85 6a` to `63 90 85 6a`. A final reboot restored epoch `1787771538`;
the workstation reported the identical epoch in the same capture. The RTC
implementation is therefore complete.

## Graphical suspend and D6 input recovery

### Interrupted-suspend recovery and folded-back validation

A failed folded-back attempt identified why an interrupted suspend could leave
the system unusable without rebooting. systemd spent 60 seconds trying to
freeze `user.slice`; `gnome-software` was blocked in an uninterruptible
Flatpak/FUSE `fchmod` request. `systemd-sleep` failed, and the input recovery
hook was configured as `ExecStartPost`, so systemd skipped it after the failed
main process. IPTSD remained stopped and the USB SSH session did not recover
normally.

Device package r33 changes the sleep-service drop-in in two ways:

* `SYSTEMD_SLEEP_FREEZE_USER_SESSIONS=0` avoids the user-slice/FUSE freezer
  deadlock. This is intentionally scoped to the current non-FDE image; revisit
  it before enabling encrypted home or suspend-then-hibernate.
* `ExecStopPost=/usr/libexec/surface-duo2-input-sleep post` runs cleanup after
  both successful and failed sleep jobs.

A deliberately failing transient oneshot executed the same pre/post hooks. Its
main process returned status 1, while both touch workers, the pen worker, and
`iio-sensor-proxy` all returned to `active`, validating the failure path without
another destructive suspend attempt.

A subsequent physical folded-back test reported `folded-back` and firmware
posture `flip-landscape-left`, entered `PM: suspend entry (deep)`, and returned
through the RTC on the same boot. systemd explicitly logged that user sessions
remained unfrozen, the sleep unit completed successfully, and GDM plus all four
input/sensor services were active after wake. A second folded-back cycle passed
with the same results. Wi-Fi radio resume also passed; a separate local DHCP
failure during mesh roaming is documented in `phase13-wifi.md`.

After installing device package r34 and removing every live `/etc` override, a
final package-owned folded-back cycle again entered deep sleep and returned on
the same boot ID. The sleep unit reported success; GDM, both touch workers, the
pen worker, and `iio-sensor-proxy` were active. Wi-Fi retained the permanent
hardware MAC and passed Internet traffic both immediately and beyond the
previous delayed-roam window using the temporary static copy of its lease.

A controlled test on kernel r19 separated compositor resume from input
recovery. The active GNOME session was terminated, the GDM greeter reached a
stable `gnome-shell --mode=gdm` process, and `rtcwake -m mem -s 10` entered and
returned from deep suspend. The same greeter process survived, GDM remained
active, no new GNOME core dump appeared, and the capture contained no DPU
frame-done/kickoff timeout. The earlier GNOME core dump instead belongs to the
artificial rapid display-topology stress test.

The same experiment reproduced the actual post-resume input failure. SPI-HID
enabled the D6 IRQ before reset was deasserted, read repeated `00 00 00 00`
headers, exhausted its error-handler attempts, destroyed the HID device, and
removed `/dev/hidraw0`. Restarting IPTSD cannot recover from that kernel state.
Stopping all three IPTSD workers, unbinding and rebinding `spi0.0`, waiting for
`ready`, and restarting the workers restored all three virtual input devices
without rebooting.

Kernel package r20 moves IRQ enable after D6 reset deassertion and the settle
delay. Device package r26 also stops IPTSD before system sleep and, after wake,
waits for the normal kernel recovery before restarting all three workers. A
bounded SPI rebind remains as a fallback so one failed cycle does not require a
device reboot. Deployment and repeated physical touch/pen validation remain.

The AP has no discrete lid input because both BU52053 Hall endpoints and the
fused hinge/posture sensors are owned by SLPI. The earlier
`sns_registry_sensor.c:154` crash was caused by an incomplete packaged
HexagonFS state: `sensors/registry`, `sns_reg.conf`, `sns_reg_version`, and
`temp.json` were absent. Restoring those paths and seeding the registry saved
from this device's matching stock firmware made the reverse-FastRPC service
stable and restored live hinge events.

The SSC hinge feeder now creates a standard `Surface Duo 2 Lid Switch` uinput
device with `EV_SW/SW_LID`; the transitional IIO injection module is optional.
Its existing closed-state hysteresis reports closed at 0--1 degrees and does
not reopen until the hinge exceeds 3 degrees. systemd-logind recognized the
device as `ID_INPUT_SWITCH=1`. A physical test recorded `Lid closed`, entered
deep suspend, woke automatically when the device opened, emitted `Lid opened`,
and restored both displays, touch, and pen. The fused stream survived suspend
without restarting SLPI or the feeder.

## Graphical suspend: display topology

The first systemd-managed graphical suspend exposed a policy collision in the
experimental Elgin panel driver.  Its backlight `bl_power` value was serving
two unrelated purposes: normal DRM/GNOME DPMS blanking and the explicit
`both|left|right` topology control.  Suspend blanked the left backlight, the
driver persisted that as `user_blank`, emitted a hotplug event, and DSI-1
subsequently advertised no modes.  Resume therefore produced a right-only DRM
topology even though both DSI panel initialization paths and TE signals ran.

Kernel package r21 stages a dedicated read/write `topology_enabled` attribute
on each MIPI-DSI panel device.  Backlight power now controls only panel
blanking; it never changes connector membership.  Device package r27 updates
`surface-duo2-display-mode` to use the dedicated attributes.  This requires a
deployment test covering dual-panel DPMS, GDM suspend/resume, and explicit
both/left/right transitions before it can be considered complete.

The first r21 deep-resume test retained both connector modes and both panel
status reads returned `0x9c`, but the visible screen still required repeated
sleep/wake attempts.  That failed cycle logged the A660 GMU timing out on its
first lazy post-resume `HFI_H2F_MSG_GX_BW_PERF_VOTE`; Mutter immediately
reported an unexpected pending native frame.  A later runtime GPU start was
clean.  Forcing both the GPU and GMU runtime controls to `on` before a second
deep-suspend cycle eliminated the HFI failure and both panels woke correctly
on the first attempt.  Device r28 therefore stages a bounded workaround in the
sleep helper: force GPU/GMU active before suspend, keep them active through the
first resumed compositor work, and restore `auto` afterward.  This avoids a
permanent idle-power penalty while the underlying A660 PM race is investigated.

D6 still returns all-zero SPI-HID headers on resume despite r21's reset/IRQ
ordering change, so the existing bounded unbind/rebind remains necessary.
The rebind does recover the controller, but its `ready` attribute becomes true
before deferred HID creation and firmware-mode setup are fully quiet.  Starting
IPTSD at that instant produced active services with delayed/no heat maps; a
manual restart after the controller settled restored touch and pen.  Device
r28 adds `udevadm settle` and a two-second delay before restarting the three
IPTSD instances.

A final deep-suspend cycle using the complete live r28 helper passed: both
panels woke on the first attempt, touch and pen returned automatically, both
connectors remained in the tiled topology, and there were no GMU/GPU,
DSI/DPU, frame, or kickoff errors.  The helper restored both runtime controls
to `auto`; GPU and GMU subsequently reached `suspended`, confirming the
workaround does not keep them powered indefinitely.  Package build/deployment
and a longer repeatability run remain.

Device r28 was then built and installed, replacing the temporary `/etc`
drop-in with the package-owned `/usr/lib/systemd/system` drop-in. Five
consecutive ten-second RTC-woken deep-suspend cycles passed on the same boot.
After every cycle both connectors were enabled in the tiled topology, D6 was
`ready`, and all three IPTSD workers were active. At the end GDM retained PID
773, GPU/GMU controls were back at `auto` with both runtime-suspended, and the
stress interval contained no GPU/GMU, DSI/DPU, frame, kickoff, timeout, or
crash errors. Physical observation confirmed correct display, touch, and pen
operation. The next reliability gates are 20 and 100 cycles.

A later clean systemd-managed cycle extended that validation to the complete
daily-driver stack. The boot ID and GDM PID were unchanged; both displays,
touch, and pen were physically confirmed; D6 and all three IPTSD workers were
healthy; SLPI, the hinge feeder, and the sensor proxy stayed active; Wi-Fi
reacquired DHCP and reached the Internet; and a direct ALSA speaker tone was
audible. This closes the functional resume gate while the longer 20/100-cycle
stress gates remain open.

That cycle also exposed a subtler sensor failure: `iio-sensor-proxy` remained
active and continued advertising `HasAccelerometer=true`, but its libssc
subscription was attached to the stale pre-suspend SSC stream. The reported
orientation stayed fixed, so GNOME's enabled rotation control had no effect.
Restarting the proxy recreated the stream, but also changed its D-Bus owner and
invalidated Mutter's existing claim; that was useful diagnostically but was not
a correct resume design.

The final implementation keeps the proxy and D-Bus owner alive. The temporary
`iio-sensor-proxy` r60 build accepts `SIGUSR1`, closes each claimed stream, and
for SSC accelerometers destroys the old `SSCSensorAccelerometer` object before
performing fresh sensor discovery and opening a new libssc client. Device r43
arms a one-shot timer after resume and sends that signal ten seconds later,
after SLPI has settled. A controlled signal test retained proxy PID 69431 and
the active GNOME session while preserving a valid orientation property.

The investigation also separated a compositor claim-state bug from the SSC
problem. On phones without a tablet-mode switch, Mutter could mark panel
orientation managed before its initial orientation event. The old code then
called `uninhibit_tracking()` before the matching inhibit, drove
`inhibited_count` to `-1`, and never called `ClaimAccelerometer`. Live GDB
inspection confirmed `count=-1`, `should_claim=0`, and `is_claimed=0`. The
generic Mutter phone fix tracks the unmanaged inhibit explicitly and keeps the
pair balanced; it is packaged in temporary Mutter r4. A clean GDM-to-user
login with r4 claimed the stream without toggling orientation lock and
physically reported all four orientations. The inactive GDM shell can still
log a denied `ReleaseAccelerometer` after the seat transfers to the user, but
the proxy removes that sender when its bus connection disappears and the new
active shell claims normally.

A first 12-second RTC-woken deep suspend retained proxy PID 69431 and GNOME
Shell PID 71239. After the delayed in-process rearm, a physical four-way test
reported every standard orientation. The final combined regression used the
clean r4 login and retained sensor-proxy PID 772 plus GNOME Shell PID 18812;
after resume it again reported `normal`, `right-up`, `bottom-up`, `left-up`,
and `normal`. This validates both clean-login claiming and autorotation across
suspend without restarting the proxy or compositor.

## Repeated suspend stress and Bluetooth recovery

The first extended RTC-woken run completed 16 cycles before WCN6855 entered
SSR. The wedged controller made `hci_uart_qca` return `-ETIMEDOUT` from
`qca_suspend()` for `serial0-0`, blocking both deep suspend and the fallback
s2idle path. Unbinding and rebinding serdev after the failure was insufficient
because the controller firmware was already stuck; a reboot was required.

Device package r42 avoids carrying that failure across suspend. Its ordered
sleep helper records the BlueZ service, powered state, and public controller
address, stops BlueZ while the controller is healthy, and unbinds
`serial0-0` before kernel PM. On resume it creates a fresh QCA serdev instance,
reapplies the public address with `btmgmt` before BlueZ claims the raw HCI
device, starts BlueZ, and restores the previous powered state. Reapplying the
address is required because a fresh firmware setup initially exposes the
placeholder `00:00:00:00:5A:AD`, which BlueZ correctly ignores. The restored
controller retains `02:00:B5:CE:FD:8F` and its normal managed state.

The reusable `scripts/duo2-suspend-stress.sh` harness programs an RTC wake,
observes the kernel suspend-success counter, waits until
`systemd-suspend.service` and its `ExecStopPost` hook have fully completed,
and then verifies boot/GDM continuity, both connectors, D6 and all IPTSD
workers, sensors and hinge services, Wi-Fi, Bluetooth, USB gadget state, and
GPU/GMU runtime-PM policy. An early version treated the service's
`deactivating` state as completion and produced a false GPU-policy failure;
the final version waits specifically for `ActiveState=inactive` and
`Result=success`.

With the Bluetooth workaround and corrected harness, a 20-cycle run passed
without errors. The final gate then completed 100/100 eight-second deep
suspends from 2026-08-29 13:11:06 through 13:44:23 (32m17s). Boot ID
`729f838d-d22e-4ba6-afab-7fdafd237687` and GDM PID 776 remained unchanged.
Every cycle reported connected Wi-Fi and a configured USB gadget; the final
state had all monitored services active, Bluetooth powered with the expected
address, and both GPU and GMU controls restored to `auto`. The kernel-only
journal contained exactly 100 `PM: suspend entry (deep)` and 100 matching
exits, with no QCA/SSR, suspend/resume, GPU/GMU, DSI/frame/kickoff timeout, or
crash signatures. Kernel suspend statistics ended at 138 successes and zero
failures for the complete boot. Physical inspection after the run confirmed
that both displays and touch remained functional.

## Suspend and resume posture matrix

The final posture validation ran on one boot, ID
`511924a9-0fd3-4fd2-808e-806963d17922`. Four open-device states used
controlled 12-second RTC-woken deep suspend, followed by an 18-second recovery
window for the ordered input, display, Bluetooth, and SSC hooks:

| Physical state | Hinge/firmware report | Result |
| --- | --- | --- |
| Book/tabletop | `book`, approximately 113 degrees | Passed |
| Fully folded back | `folded-back`, approximately 346 degrees; `flip-landscape-*` | Passed |
| Flat/open | `flat`, approximately 215 degrees; `open-dpm` | Passed |
| Tent | `convex`, approximately 247 degrees; `tent-right` | Passed |

Every cycle retained GNOME Shell PID 18812, `iio-sensor-proxy` PID 772,
and `ssc-hinge-iio` PID 914. The returned orientation matched the physical
state (`normal`, `right-up`, or `left-up`), and physical inspection confirmed
the displays and input after each cycle.

The closed-state test exercised normal product behavior rather than an RTC
shortcut. The hinge stream reported `peek -> closed` at zero degrees and
emitted `lid closed`; systemd-logind then entered `PM: suspend entry (deep)`.
Opening the device emitted `lid open` while suspended and woke the SoC, which
logged the matching suspend exit. Boot and all three process IDs remained
unchanged. Both DSI connectors were connected; the left, right, and pen IPTSD
workers plus SLPI, hinge, and sensor-proxy services were active; and both
display and touch/pen operation were physically confirmed. This closes the
Phase 30 suspend/resume-in-all-postures gates.

## Experimental touch and pen wake

Kernel r25-r32 explored leaving D6 powered and arming its active-low GPIO84
interrupt as wake IRQ147. Kernel r29 fixed callback recovery by clearing the
latched interrupt while reset was asserted and reproducing the approximately
300 ms power-cycle interval of the known-good remove/probe path. All synthetic
`pm_test` levels then returned with D6 ready and all IPTSD workers recoverable.
The remaining problem is not resume recovery but selecting a quiet, qualified
wake mode before suspend.

Three command variants were tested. The HID-over-SPI `SLEEP` value (`0x02`)
was sent first to the descriptor's output register and then to its command
register; the legacy `0x04` D3 value was also sent to the output register.
Kernels r30-r32 counted the controller interrupts for six seconds after each
command. Every variant produced exactly seven interrupts with
`pending=0, line=0` at the arming boundary, proving that D6 ignored all three
generic power requests and continued its normal periodic reporting. Arming
GPIO84 in that state inevitably wakes deep suspend on ordinary controller
traffic.

Reverse engineering the matching Android 12 artifacts explains why the generic
commands fail. Microsoft's downstream `spi-hid.ko` has a nominal
`spi_hid_ll_power()` callback, but it only checks whether the physical device
exists; it sends no power command. Closing its last HID client disables the IRQ,
asserts reset, and removes regulator power. In the Surface touch HAL,
`setTapToWakeEnable()` only updates `PowerState::canWake`, while the concrete
`SpiHidDevice::powerWake(bool)` method is a no-op. `TapToWakeDevice` watches
ordinary report IDs `0x40` and `0x42`—the descriptor's left and right
single-contact touchscreen reports—while Android is still interactive enough
to read hidraw. It does not program a separate low-power gesture mode. The
captured stock boot log also records `force disable tap to wake` before passing
`false` to the HAL.

There is consequently no known D6 firmware mode that both suppresses its
periodic IRQs during SoC deep suspend and emits only a qualified touch or pen
wake. Device r45 therefore retains the proven pre-suspend SPI-HID unbind and
post-resume rebind path for normal systemd suspend. GPIO84 wake must remain
disabled by default. A future implementation needs either a newly discovered
vendor firmware command, a separately qualified hardware wake signal, or a
platform low-power mechanism capable of filtering the controller's periodic
interrupts without waking the AP.

Kernel r33 removes the unsuccessful r25-r32 wake experiment from the deployed
kernel. In particular, the six-second diagnostic pre-arm interval and the
`wakeup-source` property are no longer present; the proven synchronous D6
resume recovery remains. A clean r34 boot emitted none of the experimental
wake messages, D6 reached `ready`, and all three IPTSD workers started.

## Base-system kernel facilities and SLPI boot noise

The initial Duo kernel inherited upstream arm64 `defconfig`, which has the
generic netfilter core but omits nftables and zram. Consequently
`nftables.service` failed with `Protocol not supported` and
`postmarketos-zram-swap.service` failed because `zram.ko` did not exist. Kernel
r33 enables the standard nftables/conntrack/reject modules plus zram,
zsmalloc, and zstd compression. On its clean boot the firewall loaded its full
38-line ruleset, `/dev/zram0` provided 10.4 GiB of zstd swap, and systemd had no
failed units.

The same boot recorded 252 false SLPI errors during its first minute:
Microsoft's firmware repeatedly toggles SMP2P bit 2, named `proxy-unvote` in
the downstream DT, after the first resource handover. Mainline names the same
bit `handover` and logged every later notification as an error even though it
already guarded the release as one-shot. Kernel r34 makes duplicate handover
notifications quiet and idempotent. Its clean boot retained running ADSP,
MPSS, and SLPI remote processors while producing zero `Handover signaled`
entries.
