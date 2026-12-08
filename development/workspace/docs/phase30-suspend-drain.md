# Phase 30 suspended-drain investigation

Sleep/lid follow-up (2026-11-12): physical inward closure triggered deep sleep,
and opening woke through SLPI/IPCC before the backup alarm. The reported loss
of mobile data exposed two stock ModemManager bugs: an active multiplexed-bearer
count assertion on suspend and a netlink completion use-after-free on reconnect.
The native ARM64 1.24.2-3.fc44.duo2.2 backport includes upstream fixes
0edcb916ad2b7267caf73bbd9a31e46da0727a00 and
9317cbc4702c7d6283e42a498cd9812e19eeccf3. Both targeted regressions reproduce the
original failures and pass patched, including AddressSanitizer for netlink;
all 32 package tests pass. The patched daemon with quick-resume retained PID
11747 and zero restarts across logind-managed deep sleep, 08:25:17–08:25:58 UTC.
Input restored by 08:26:00, mobile data reconnected, and three pings bound to
qmapmux0.0 passed with zero loss. No failed services; Rust remains boot-enabled.

An earlier repeat was also affected by a separate Rust service-watch timeout
before suspend (08:12:56); automatic fallback had disabled Rust startup.
Both Rust workers and their boot selection were restored, and the subsequent
RTC cycle passed. This isolated service-watch timeout remains to investigate;
it is not evidence that the shortened controller reset interval failed.

Five binary RPMs and three SRPMs are built for faster input recovery, lid handling
and both modem fixes. Current input/modem overrides are runtime-only; automatic
lid sleep was restored to disabled after the physical trial. Patched physical
lid validation, repeated cycles, and permanent image deployment remain pending.
Evidence: artifacts/sleep-lid-20261112/, especially modem/duo2-2-live-result.log.

Sleep/lid development checkpoint (2026-11-12): the closed-end Hall sensor was
verified with physical close/reopen transitions, distinct from folded-back.
The new native libssc lid daemon in tools/duo2-lid supports observation and
EV_SW/SW_LID output; output is not yet enabled permanently. An RTC-backed deep
sleep completed with the Hall-only observer subscribed and wake IRQ 228
(pm8xxx_rtc_alarm). The input helper now counts CLOCK_BOOTTIME since successful
unbind toward the existing five-second interval. Recovery took 1.86 seconds
versus the prior 7.29-second logged baseline; both Rust workers returned active
with zero automatic restarts. All 29 lifecycle tests pass. Current helper
overrides are runtime-only and disappear on reboot. A physical lid trial then entered deep sleep on closure and woke through
SLPI/IPCC on opening before the backup RTC alarm. The user confirmed sleep/wake
but reported missing mobile data: stock ModemManager asserted in bearer counting
on PrepareForSleep, restarted, and reconnected about 16 seconds after wake.
Cellular-only pings subsequently passed. The matching upstream fix
0edcb916ad2b7267caf73bbd9a31e46da0727a00 is being backported; its focused
regression reproduces the old abort and passes patched. Lid output policy was
restored after the trial. Cellular suspend validation, repeat cycles and
permanent packaging remain pending.
Evidence: artifacts/sleep-lid-20261112/.

## Result

Current status (September 10): r66 fixes ADSP codec vote release; temporary
GCC handover and SLPI-retained tests identify further retention blockers.
Removing the idle QCE crypto driver with those prerequisites allows DDR
low-power entry (45 seconds in a short RTC test); restoring QCE reverses it.
Candidate r69 is installed, combining r68 QCE runtime PM with PCIe0 hardware
retention instead of ALWAYS_ON. With temporary GCC handover and SLPI retention,
HLOS is absent while Wi-Fi remains usable. The clean r69 unplugged test lost
18 mAh over 913 seconds (~71 mA including hooks), versus the earlier r68
21 mAh over 912 seconds (~83 mA). Both accumulated about 873 seconds of DDR
low-power residency during 895 seconds of sleep. One earlier r69 repeat had
a recoverable D6 input failure; three subsequent cycles and the long test
passed. The subsequent unplugged hour lost 81 mAh over 3612 seconds
(~80.7 mA, 72→70%), so the lower 15-minute estimate is not a demonstrated
steady-state improvement. Overall drain remains high, and a controlled improvement
and overnight reliability are **not yet demonstrated**. See the chronological
results and candidate details below.

## Initial diagnosis (historical)

The overnight drain is a premature-wake loop, not one uninterrupted expensive
suspend. The device lost roughly 80% battery over about nine hours. Its journal
shows at least 33 attempts spaced by GNOME's roughly 15-minute idle timeout;
each entered Linux `deep` but returned after only 2--4 seconds, leaving the
system awake for nearly the entire night.

Kernel r57 ftrace identified IRQ 184 as the first interrupt after PSCI
`SYSTEM_SUSPEND`. Its IPCC hwirq is `0x30000`, which maps to
`IPCC_CLIENT_LPASS`/ADSP GLINK. Stopping ADSP alone was insufficient once the
normal power-supply wake configuration was restored. The three qcom-battmgr
power-supply objects are also wake-enabled and their indistinguishable periodic
property notifications can immediately resume the system.

Suppressing those sources exposed SLPI GLINK IRQ 234 (`0x40000`) next. Hardware
RTC measurements then corrected an earlier false-positive result: SSH
reconnection time and Linux wall-clock time included awake networking delay and
did not prove that the device had remained suspended.

The only confirmed bounded deep-sleep success so far is a direct 30-second
`rtcwake -m mem` cycle with ADSP, SLPI, all SSC readers, and all three battmgr
wake objects disabled. The hardware RTC advanced by about 34 seconds and the
services and remote processors recovered afterward. Leaving the Hall/hinge
reader and SLPI active advanced the RTC by only six seconds, proving that the
current Hall stream itself causes a premature wake.

The apparent immediate wake in the first systemd-managed diagnostic was a test
artifact. It used a delayed transient unit to initiate suspend, leaving its
timer pending; a later attempt launched `systemd-sleep` from an SSH session and
made the helper freeze its own `user.slice`. A dedicated system-slice runner
removed both artifacts. Two production-equivalent cycles advanced the hardware
RTC by 47 and 50 seconds and woke on `pm8xxx_rtc_alarm` (IRQ 228 before reboot,
IRQ 230 after reboot).

Stopping ADSP proved unnecessary and broke desktop audio because the recreated
QDSP6 PCM front ends remained busy. Device package r52 instead temporarily
disables the ADSP remote processor's wake permission while leaving the firmware
and ALSA state running. It still pauses all SSC readers, stops SLPI, and disables
the three battmgr wake objects. The clean-reboot validation preserved the
internal speaker sink and recovered touch/pen, sensors, Bluetooth, Wi-Fi,
displays, and autorotation. Lid-open and charger-insertion wake are temporarily
unavailable under this broad workaround.

That userspace wake setting did not mask the LPASS transport itself. The GLINK
SMEM child IRQ is requested with `IRQF_NO_SUSPEND`, while the parent IPCC irqchip
uses `IRQCHIP_SKIP_SET_WAKE`; consequently IRQ 184 could still cross the suspend
boundary. Kernel r58 adds system-PM callbacks to qcom_q6v5_pas and masks the
corresponding GLINK child IRQ whenever the remoteproc device is not wake-enabled.
A two-minute RTC test then completed cleanly, woke on `pm8xxx_rtc_alarm`, and no
longer showed IRQ 184 as the first post-syscore interrupt.

A subsequent 25-minute test returned after 956 seconds rather than the requested
1500 seconds. Its first post-syscore interrupt was the parent `ipcc_0` IRQ 13,
without a reported leaf wake IRQ. This is later than the former LPASS failure but
still proves that the long-suspend wake problem is not complete. The same resume
also exposed a separate sensor enumeration problem. Both `fastrpc-adsp` and
`fastrpc-sdsp` advertise the SSC backend, and iio-sensor-proxy may select either
GUdev device even though libssc ultimately talks to SLPI. Applying the Duo
mount matrix to only one node therefore made orientation depend on enumeration
order. Device r55 applies `-1,0,0;0,-1,0;0,0,1` to both nodes; a recreated
proxy then reported `normal` consistently in the known upright book pose.

## Evidence

### September 3–9 follow-up

Kernel r60 (`#61`) logged the pending IPCC pair at the noirq boundary:
client 3, signal 0 (`0x30000`, LPASS/ADSP GLINK). This identifies the
previously anonymous parent-only wake. Device helper r56 also suppresses
modem remoteproc wake after an earlier capture identified MPSS GLINK.

With ADSP manually offline, a three-minute alarm completed and reported RTC
IRQ 230. Suspend entry/exit in the kernel journal were 184 seconds apart;
the harness interval including recovery was 192 seconds. Wi-Fi required
manual off/on afterward. ADSP restart left the WSA883x audio runtime-PM path
returning `-EBUSY`; a reboot restored the speaker sink. Do not package ADSP
shutdown as the normal suspend policy based on this result.

Kernel r61 (`#62`) tried clearing a stale IPCC pending bit after draining
GLINK. It still woke on client 3 after about 39 seconds in the kernel
journal (48 seconds including harness recovery). Audio survived this test.
Artifacts: `artifacts/phase30-r60-ipcc-all-pending/`,
`artifacts/phase30-r60-adsp-offline/`, and
`artifacts/phase30-r61-clear-stale/`.

On September 9, source review found an untested assumption in those diagnoses:
IPCC supplies `irq_mask` but no `irq_disable`, so the generic IRQ core can
use lazy disabling. `disable_irq()` need not mask hardware until the next
interrupt arrives. The captures therefore do **not** prove that SM8350 ignores
its hardware child mask. Candidate r62 adds `.irq_disable = qcom_ipcc_mask_irq`
and drops the stale-pending experiment from the build. The proposed whole-parent
mask (0019) is retained as an unused experiment and is not built or deployed.
Validate the explicit child mask before considering broader wake suppression.

The build server was checked before starting r62: no active compilation or
package build; unrelated Romulus work and old log readers were left untouched.
The phone was still running r61 with six days of uptime. Its battery was at
6–7% and charging; it reached 14% before the deployment reboot. Kernel r62
built and booted successfully as `#63`; ADSP stayed running and the real
speaker sink was present. APK SHA256:
`cf166cfac4f6a7c9cdb187bf96876fcd91b3d2ddb951b4f5d03a91b5696c2439`.
A three-minute RTC test started at 13:40:22 CEST on September 9.
The first r62 test passed: journal suspend entry 13:40:31, exit 13:43:35
CEST (184 seconds); hardware RTC harness interval 196 seconds including
recovery; wake IRQ 233 is `pm8xxx_rtc_alarm`. The user confirmed automatic
wake. ADSP/modem/SLPI remained or returned running; the internal speaker sink,
all three IPTSD instances, iio-sensor-proxy and the hinge feeder were present.
No failed system units. SensorProxy advertised its accelerometer and reported
`right-up` (physical pose not checked). These are service checks, not a fresh
visual/input/audio interaction test.

SSH initially timed out because this laptop preferred Ethernet to the same
subnet. The phone answered ping through `wlp2s0`; a socket explicitly bound to
that interface restored SSH without changing the phone. The helper is
`artifacts/ssh-via-wifi.py`, usable as an SSH ProxyCommand. Do not attribute
this capture's SSH delay to the phone's Wi-Fi resume. The earlier September 3
manual Wi-Fi-toggle observation is unchanged.

Evidence is saved in `artifacts/phase30-r62-explicit-disable/`. One three-minute
pass supports the lazy-disable diagnosis but does not establish overnight
reliability or quantify battery drain. Repeat with a longer alarm, then measure
unplugged charge loss once the battery is adequately charged.

### One-hour unplugged test started September 9

**Completed:** the saved result reports RTC IRQ 233 (`pm8xxx_rtc_alarm`).
Kernel suspend entry was 13:59:22 CEST and exit 14:59:27: 3605 seconds.
The hardware RTC advanced from 11:59:23 before suspend to 12:59:43 after
recovery. Both charge samples (immediately after systemd-sleep and after input
recovery) were 1,386,000 uAh versus 1,551,000 uAh before suspend: 165 mAh lost,
approximately 165 mA averaged over the interval, or 4.13% of reported
3,995 mAh full capacity. UI capacity fell 39% to 35%. All captured external
power states remained offline and status remained Discharging. Gauge update
latency and preparation/recovery overhead limit interpretation as pure sleep
current. Temperature fell from 45 C to 32 C after the earlier charging period.

Evidence: `artifacts/phase30-r62-one-hour/`. Audio speaker sink, three IPTSD
instances, IIO proxy and hinge feeder were present; all remote processors
running and no failed system units. Direct Ethernet-routed SSH worked on
retrieval; the Wi-Fi-bound proxy timed out, so try both paths before declaring
a device networking regression.

A later short suspend at 15:15:02–15:15:05 was explicitly woken by
`pmic_pwrkey`, IRQ 131, with power-button activity in logind. It does not
invalidate the successful hour or demonstrate a new spontaneous wake.
The one-hour premature-wake check passes, but approximately 4%/hour drain
remains high; retained-domain/remote-firmware power and overnight reliability
still need investigation. Do not extrapolate this single hot-start interval
into an established overnight rate.

After explicit user confirmation, the phone reported `Discharging`, USB and
wireless online both zero, and 39% capacity. Started the system-slice
`phase30-one-hour-suspend-test.service` at 13:59:17 CEST with a 3600-second
RTC alarm and a 75-minute service timeout. Initial charge counter: 1,551,000
uAh; charge_full: 3,995,000 uAh; temperature: 45 C. The runner saves battery
snapshots before preparation, immediately before suspend, after systemd-sleep
returns, and after input recovery. It refuses to start unless discharging with
at least 25% capacity. SSH subsequently became unavailable; the outcome still
requires the recorded RTC wake and timing, not inference from that silence.

Expected wake is approximately 15:00 CEST. Retrieve
`/var/tmp/phase30-system-suspend-test.{result,trace,before,after}` and the boot
kernel journal using the Wi-Fi-bound SSH proxy. Check actual wake IRQ and
kernel entry/exit timing first; compute average current from charge delta
divided by measured hours, noting preparation/recovery overhead and gauge
refresh uncertainty. Do not label the drain fixed based on a short or early
wake. The service saves results locally even if SSH recovery is delayed.

`qcom_stats` remains zero for the three platform counters:

```text
             before   after
aosd Count       0       0
cxsd Count       0       0
ddr  Count       0       0
```

These platform counters are not reliable under the current Project Mu boot
chain. Diagnostic kernel r57 added an AOP `lpm_mon` reader and used the command
formats reverse engineered from Microsoft's shipped AOP firmware. During real
deep-suspend testing, AOP emitted an `AOSS boundary` record where all monitored
votes were zero. Other samples showed HLOS/TZ/HYP/L3 votes clearing at the
deepest point, with AUDIO and DDR_AUX as the persistent remote votes. Therefore
the former inference "zero `qcom_stats` means no platform collapse" was wrong.

An earlier one-hour attempt returned after 88 seconds, long before its alarm.
A later five-minute charge-counter test reproduced the 88-second interval and
advanced the `qcom-battmgr-bat` wake source. Disabling its generic wake flag
exposed the still-earlier LPASS GLINK wake. Ftrace captured the exact sequence:

```text
syscore_suspend
machine_suspend (PSCI SYSTEM_SUSPEND)
syscore_resume
irq 13  ipcc_0
irq 184 glink-smem       # hwirq 0x30000 = LPASS/ADSP
```

With ADSP stopped but battmgr wake restored, suspend still returned after
roughly two seconds. With ADSP stopped and all three battmgr wake objects
disabled, the RTC interrupt advanced and became the reported wake IRQ.

Every normal cycle logged both USB controllers failing to put their HS PHY in
L2. A reversible isolation test unbound `a8f8800.usb` and `a600000.usb`, then
performed a 15-second RTC-bounded suspend. The PHY warnings disappeared, but
`aosd`, `cxsd`, and `ddr` all remained at zero. USB is therefore not the sole
platform-collapse blocker.

The current safe kernel still deliberately marks `pcie_0_gdsc` as `ALWAYS_ON`.
This was introduced during Phase 16 because collapsing PCIe0 while its QCA6490
link was active intermittently left the GDSC stuck off during `resume_noirq`.
The awake power-domain summary corroborates the retained vote:

```text
pcie_0_gdsc  on
  1c00000.pcie  active
cx           on
```

## PCIe-collapse diagnostic

### September 9: next drain isolation

The hour-long capture has ADSP Count=1 and Accumulated Duration=24951
unchanged before/after. DDR 451-MHz duration increased by 69,160,855,980 ticks,
about 3602 seconds at 19.2 MHz, almost the whole hour. Modem accumulated sleep
increased substantially. These favor investigating ADSP and DDR retention,
but firmware statistics under Mu still need cautious interpretation.

The active command line also contains `no_console_suspend` and
`clk_ignore_unused`. The serial console at 98c000 is active with a CX vote
in the awake domain snapshot. To isolate console retention first, a 900-second
unplugged RTC test started at 15:24:31 CEST on September 9 with
`/sys/module/printk/parameters/console_suspend` temporarily changed N→Y.
The wrapper restores the original value on exit; no boot argument, kernel,
or package was changed. Baseline 29%, charge counter 1,176,000 uAh, 36 C.
Completed with RTC IRQ 233: kernel entry 15:24:40, exit 15:39:44 CEST
(904 seconds). Charge counter fell 1,176,000→1,148,000 uAh: 28 mAh,
approximately 112 mA average. Rounded capacity stayed at 29%. USB/wireless
online stayed zero; status Discharging. Temperature fell 36→30 C. The
original `console_suspend=N` was restored. No failed system units; the
speaker sink, three IPTSD instances, proxy and hinge feeder were present.

This is lower than the earlier 165 mA hour-long sample but not a controlled
same-duration, same-temperature A/B comparison. Confirm before promoting a
permanent command-line change. ADSP sleep count/duration remained unchanged;
DDR 451-MHz duration increased by 17,305,727,420 ticks, about 901 seconds.
Console suspension alone therefore did not change those retention readings.
At retrieval (15:58), the phone was already down to 24% after remaining awake
following the alarm. Recharge before another long unplugged experiment.

Harness:
`artifacts/phase30-console-suspend-test.sh` and matching service; awake domain
and clock snapshot in `artifacts/phase30-r62-console-suspend/awake-power.txt`.
Result, trace, before/after diagnostics and kernel journal are archived in
`artifacts/phase30-r62-console-suspend/`. A short
interval is an isolation measurement with proportionally larger wake/gauge
overhead, not a replacement for the hour-long baseline.

Matched-duration comparison started September 9 at 18:43:14 CEST after recharge:
97%, Discharging, both external power inputs offline, 35 C, counter
3,812,000 uAh (reported full capacity now 3,950,000 uAh). The system-slice
`phase30-console-pair.service` runs 900 seconds with console suspend N, saves
the result/trace/diagnostics, waits 60 seconds for recovery, then runs the same
900 seconds with Y. It restores the original setting on exit and stops on a
non-RTC wake. No firmware or kernel change. Results go into
`/var/tmp/phase30-console-pair.HdiHjn/{N,Y}/`; the current directory is also
recorded in `/var/tmp/phase30-console-pair.latest`. Expected final wake around
19:15 CEST. Completion and power comparison pending. Compare temperature and
gauge behavior as well as current; order-dependent cooling can still confound
this two-sample comparison. Harness and unit are in `artifacts/phase30-console-pair*`.

The first paired attempt stopped after N: the wrapper copied files retaining
the `phase30-system-suspend-test.*` basename, then attempted to read `N/result`.
The N sample survived and is archived under
`artifacts/phase30-console-pair-first-attempt/phase30-console-pair.HdiHjn/N/`.
It woke on RTC IRQ 233 after 904 seconds; presuspend charge 3,805,000 uAh,
resumed 3,787,000 uAh (18 mAh, approximately 72 mA). Including preparation,
loss was 25 mAh. Temperature 35→30 C. Y never ran, so this is not a completed
comparison. This N sample being lower than the earlier Y sample further
undermines any claim that the original two unmatched tests established a
console-related saving.

Fixed the archive destination to explicitly name each suffix and checked
both N/Y paths with preserved real results; syntax check passed. Restarted at
20:19:32 CEST September 9, unplugged at 80%, 35 C, counter 3,168,000 uAh.
New output `/var/tmp/phase30-console-pair.Caelgh/`; expected final wake around
20:52. Original console setting was N before restart and will be restored.

The restarted pair completed at 20:51:27 CEST. Both samples lasted 904 seconds
from the presuspend to resumed reading and woke on RTC IRQ 233. Both power
inputs remained offline and the battery reported Discharging throughout.

| Console suspend | Charge counter, uAh | Loss | Estimated average | Temperature |
| --- | --- | --- | --- | --- |
| N (console kept active) | 3,168,000 → 3,145,000 | 23 mAh | 92 mA | 35 → 30 C |
| Y (console suspended) | 3,138,000 → 3,099,000 | 39 mAh | 155 mA | 31 → 31 C |

These readings include the suspend/resume boundary overhead, not exclusively
steady-state sleep. Order, cooling and gauge variability remain confounders:
this does not prove that console suspension increases consumption, but it
fails to reproduce the earlier apparent saving. Leave the original N setting
in place; it was restored automatically. No permanent boot configuration changed.

ADSP count (1) and accumulated duration (24,951 ticks) were unchanged in both
samples. DDR 451-MHz duration advanced by 17,312,401,459 ticks for N and
17,303,700,153 for Y (about 902 and 901 seconds at 19.2 MHz). Investigate
ADSP/DDR retention and AOP votes next, while treating firmware statistics under
Mu cautiously; do not shut down ADSP as normal policy given the earlier audio
restart failure. Full results are in
`artifacts/phase30-console-pair-completed/phase30-console-pair.Caelgh/{N,Y}/`.
At retrieval, no failed system units were reported; all three `iptsd-duo2`
instances, sensor proxy and hinge feeder were active, and the speaker sink was
present. No physical input/audio retest was performed at retrieval.

A one-change r54 kernel removed `ALWAYS_ON`. It booted normally, and a live PCI
core remove/rescan test cleanly tore down and recreated QCA6490, MHI, `wlan0`,
NetworkManager association, and Internet connectivity. During the first
RTC-bounded suspend the GDSC diagnostics showed the HLOS collapse vote changing
and `pcie_0_gdsc` powering off and back on; Wi-Fi recovered. Nevertheless,
`aosd`, `cxsd`, and `ddr` all remained at zero.

A combined r54 test unbound both USB controllers before suspend. PCIe0 again
powered off and back on, no USB PHY L2 warning appeared, and all three platform
sleep counters still remained zero. PCIe0 plus USB therefore are not the only
barriers to platform collapse.

r54 is not safe for normal use. A later trace-enabled suspend cold-rebooted the
device instead of resuming, losing the volatile trace buffer and resetting the
genpd statistics. This reproduces the intermittent class of failure that led
to the Phase 16 workaround. r55 restores `ALWAYS_ON`; the diagnostic must not
be promoted merely because one PCIe-collapse cycle happened to resume.

## Next work

### September 9: r62 AOP retention capture

Ran three 60-second RTC tests with `rbsc`, `cxpc`, and `rdsyst` logging,
without changing the kernel or remoteproc policy. All woke on IRQ 233;
presuspend-to-resumed intervals were 65, 65 and 64 seconds. Results are saved
in `artifacts/phase30-aop-retention.FEoJMH/`. The diagnostic wrapper is
`artifacts/phase30-aop-retention-test.sh`; the base harness now accepts an
optional validated `AOP_MONITOR_MODE` immediately before arming the RTC.

The captures expose a measurement limitation, not a newly proven blocker:
the AOSS/CXPC log has 42 slots sampled at 10 ms, approximately 420 ms of
history. Our after-snapshot is taken after resume hooks and input recovery,
so it can overwrite the entire sleep boundary with awake votes. AOSS showed
TZ/HYP/HLOS/L3/AUDIO/SENSOR/DDR_AUX, and CXPC HLOS/AUDIO/SENSOR/DDR_AUX;
these must not be called persistent suspended votes from this capture.
`rdsyst` returned mode 0x24, unsupported by the current diagnostic decoder,
with no decoded rows; this is not evidence that DDR had no blockers.

Next instrumentation should capture/freeze the ring at the kernel resume
boundary before remoteproc and input restart, and validate the 0x24 firmware
format against the shipped AOP/downstream sources. Do not alter ADSP or
PCIe retention policy based on these post-resume snapshots.

Recovery check found the three IPTSD services and sensor proxy active, but
the hinge feeder had failed sensor initialization during the sequence. Its
journal also reported a restart blocked while the sleep helper masked the
unit. Explicitly restarted the feeder after the completed tests; retain this
as a repeated-cycle recovery issue rather than claiming all services passed.

### r63 early AOP snapshot candidate

Patch `0021-soc-qcom-snapshot-aop-at-syscore-resume.patch` copies the raw 1 KiB
AOP region in syscore suspend/resume into preallocated buffers. Debugfs
`sys_pm_snapshots/{before,after,before_ticks,after_ticks}` preserves the data
and architectural counter timestamps before normal device resume can replace
the ring. Callbacks do not allocate, send mailbox messages, or print logs.
The existing live decoder is unchanged; `artifacts/decode-aop-snapshot.py`
decodes only known formats and prints unknown formats as raw words.

Server occupancy was checked; no active build was found. Kernel r63 is being
built on tux's Duo 2 workdir, leaving unrelated Romulus work untouched. r62
boot files and a `pmos-r62.conf` fallback were saved on the ESP alongside r53.
Built and installed successfully; phone rebooted into `#64` (r63), with no
failed services. APK SHA256:
`77f2f424a147837ff6a8e00377b3ace46fea847556617a21ed1abd9101d39c7d`.

Two early AOSS captures (`artifacts/phase30-aop-retention.EFOpgk/` and
`artifacts/phase30-aop-retention.jghOMP/`) now show AUDIO=1 and DDR_AUX=1 in
all 42 records, while host and SENSOR votes are clear. Their timestamps are
within roughly the final 420 ms before syscore resume. This confirms these
votes at the end of the measured sleep, unlike the overwritten live logs.
The wrapper stopped after the first valid RTC wake because it hardcoded IRQ
233; after reboot the RTC is IRQ 228. The harness now records `wake_action`
and the wrapper checks `pm8xxx_rtc_alarm` instead of the unstable IRQ number.
The second AOSS test was an unintended repeat with the old wrapper after an
SSH transfer failed; updated on-device script hashes were then verified.

The corrected CX/DDR pair completed with RTC wakes and no failed services:
`artifacts/phase30-aop-retention.oGKCLn/`. Early CX shows HLOS, AUDIO, SENSOR,
DDR_AUX votes. DDR command `rdsyst` returns header `0x00002a24`, flags
`0x0100000a`, and zero record data even in the early snapshot. The stock
`origin/duo2-stock:drivers/soc/qcom/sys_pm_vx.c` decoder also knows only aa,
cc, dd, not 24; no DDR-vote conclusion is warranted from that response.

Found a harness difference worth isolating: hexagonrpcd-adsp-rootpd declares
`Conflicts=suspend.target`, but directly invoking systemd-sleep bypasses that
transaction. A bounded no-rootpd comparison stops only the userspace daemon,
retains ADSP, and restores the daemon on exit. A native suspend-target test
is also prepared; it uses the real ExecStartPre/ExecStopPost hooks rather
than calling the input helper twice. These comparisons are pending.

No-rootpd comparison completed successfully in
`artifacts/phase30-aop-retention.FImcJO/`: stopping the userspace daemon did
not change either early AOSS or CX vote set. ADSP itself was never stopped.
The trap attempted to restore rootpd, but its existing
`ConditionPathExists=!/dev/fastrpc-sdsp` now rejects startup after SDSP
enumeration. It remains inactive, matching its behavior after normal suspend
in older journals, but differs from the initial state of this test. Speaker
sink remains present; physical audio has not been retested. Do not silently
claim complete restoration of the daemon. A temporary condition override or
reboot can restore the initial state if needed; no permanent override added.

The phone was reachable through `ssh -J tux@192.168.1.250` when both local
Ethernet and Wi-Fi-bound SSH failed. Use that route before inferring failed
resume from SSH loss. The native `systemctl start suspend.target` comparison
subsequently started as `phase30-aop-native-suspend.service`, output
`/var/tmp/phase30-aop-retention.HMkpmB/`. It has not yet been retrieved; both
direct and jump-host connections later became unavailable. Do not classify
that test until its local result/journal is read.

Native comparison subsequently retrieved successfully in
`artifacts/phase30-aop-retention.HMkpmB/`: both RTC wakes passed, no failed
services, and the same early AOSS/CX votes as the direct harness. Thus the
rootpd/harness difference does not account for these retained votes.

### r64 codec hardware-vote candidate

At idle all PCMs are closed and WSA, VA, SoundWire and LPI pinctrl report
runtime-suspended. Individual debugfs clock counters show MCLK/NPL prepare
counts zero but `LPASS_HW_MACRO` and `LPASS_HW_DCODEC` each retain two votes.
Do not use full `clk_summary` as a passive idle measurement: gathering it
temporarily wakes providers and reported three votes and enabled MCLKs.

Code inspection finds WSA and VA runtime callbacks release functional clocks
but retain the macro/dcodec resource votes acquired at probe. Candidate
`0022-asoc-lpass-release-idle-hardware-votes.patch` releases these two votes
after register access is quiesced, restores them before functional clocks on
resume, unwinds partial failures, and avoids double-disable on removal of an
already suspended codec. Kernel r64 is building after an occupancy check.
This is a hypothesis under test, not yet a proven drain fix. r62 fallback
remains available; rebooting also restores the rootpd initial boot state.

r64 built, installed and rebooted as `#65`; APK SHA256
`f84015ded7ca061eebf2bb0fd1d5eac8d88444de43e9e08f1428a52b3578c083`.
Idle MACRO/DCODEC prepare counts now both reach zero (previously two), with
MCLK/NPL also zero and no failed services or clock-vote errors reported.
ADSP sleep count is still one at this point; zero codec votes alone do not
establish a drain fix. Native RTC AOSS/CX validation is now running.

r64 native AOSS/CX validation completed successfully:
`artifacts/phase30-aop-retention.BoDDJC/`, RTC action `pm8xxx_rtc_alarm`
(IRQ 230 on this boot). Presuspend-to-resumed intervals were 72 and 76 seconds,
including the native service hooks around the 60-second alarm. All three
IPTSD instances, proxy and hinge feeder were active afterward, the speaker
sink was present, and no failed units or codec vote/resume warnings were found.
However AOSS still shows AUDIO/DDR_AUX, CX still shows HLOS/AUDIO/SENSOR/DDR_AUX,
and ADSP sleep count remains one. Releasing the idle codec votes therefore
does not remove these system retention votes; no battery-life benefit is
established. Keep r64 provisional pending an audible speaker test. The next
manual checkpoint is user readiness to listen; no tone has been played yet.

September 10 speaker check failed on r64: user heard only a click from the
first test and nothing from a 20-second 440 Hz tone at 25% sink volume. Both
playback commands completed, but this is not proof of audible output.
Subsequent full audio log inspection found repeated AFE `0x100f6` responses
with status `0x1` at runtime transitions. This is the LPASS hardware devote
command. The earlier error filter missed these `cmd ... returned error` lines;
the previous "no codec errors" conclusion was too broad. Zero Linux prepare
counts do not establish successful firmware unvotes.

Rollback to r63 is in progress to separate a codec regression from routing or
gain problems. The 0022 experimental patch is retained for analysis but removed
from APKBUILD source/checksums; pkgrel 65 records its removal for future builds.
No replacement kernel build is required for the immediate r63 rollback.
Physical speaker recovery must be verified; do not mark it restored yet.

Rollback completed: device booted r63 (`#64`) at September 10 00:17 CEST,
speaker sink present, no failed units, and no `0x100f6`/q6afe errors found in
the new boot log. Awaiting user readiness for another 25% speaker test.
The r64 failure log is preserved in
`artifacts/phase30-r64-speaker-failure-dmesg.txt`.

Device package r57 additionally preserves `activating`/`reloading` sensor
services across sleep, not only `active`: systemd's on-failure restart delay
is an activating state. Previously another sleep could mask its queued
restart and then omit it from the post-sleep restoration list. This helper
change is deployed directly with a pre-change backup; packaging is updated
but the new device package has not yet been built/installed. Both ordinary
and `--ignore-depends` builds are currently rejected by the server's
pmbootstrap dependency lookup: `dependency not found: pd-mapper`. No runtime
dependency was removed to work around the repository mismatch.

### September 10: audio clarification and AFE vote-handle defect

The user confirmed audible speaker output: GNOME volume was zero. The test
cleanup had restored the prior zero/muted state, making the listening tests
inconclusive. Do not treat those tests as proof of an r64 audio regression.
The r64 firmware devote errors and unchanged AOP retention remain real;
the phone remains on r63 (`#64`). Leave the user's audio volume untouched.

Source inspection found two concrete defects in the packaged q6afe code:
the vote response is read as an opcode/status pair although Microsoft's
downstream callback reads a single u32 handle, and the mainline vote function
never writes its `client_handle` output. Consequently later devotes use zero.
The downstream implementation explicitly rejects zero handles. This explains
why software prepare counts reaching zero was not a valid firmware-unvote
test; it does not yet prove that releasing these votes fixes sleep drain.

An existing upstream submission describes the same defect:
[Val Packett, q6afe vote response fix](https://www.mail-archive.com/linux-kernel@vger.kernel.org/msg2628401.html).
New package patch `0023-asoc-q6afe-retain-hardware-vote-handle.patch` adapts it
with payload length checks and an alignment-safe copy. The r65 test retains
r63 codec runtime policy (0022 remains excluded), isolating the protocol fix.
The package source/checksums were synchronized to the idle tux build server;
build unit `duo2-kernel-r65.service` completed successfully.
Next: validate the corrected protocol, then revisit balanced idle codec vote
release and repeat the native RTC AOP snapshots before claiming a drain fix.

r65 deployment/initial validation completed: APK SHA256
`be6c5b42dd1a6b2c849f571b5344b60b28d95f58b2755f20505a406ec8dc5f1a`,
running kernel `#66`. Package triggers rebuilt the initramfs and boot-deploy
updated the ESP successfully. Both native RTC cycles completed on the same
boot (`artifacts/phase30-aop-retention.HdcFFg/`), wake action
`pm8xxx_rtc_alarm`; presuspend-to-resumed intervals 81 and 73 seconds include
service hooks around each 60-second alarm. No failed units; all three IPTSD
instances, iio-sensor-proxy and hinge feeder active after the tests. No AFE
errors found. Audio volume was not changed and no audible test was performed.

ADSP sleep count remains one, duration 25096 ticks. AOSS retains AUDIO and
DDR_AUX (this capture also includes modem MDM_SW/MDM_HW votes); CX retains
HLOS/AUDIO/SENSOR/DDR_AUX. Thus the handle fix alone does not remove retention,
as expected with idle codec vote release still disabled. Firmware acceptance
of actual devotes remains to be tested with balanced codec vote release;
successful boot alone does not validate that path. Wi-Fi SSH access was
intermittent after resume; the Wi-Fi-bound proxy retrieved the complete
artifacts and health checks. No reboot or manual wake was needed.

### September 10: r66 acknowledged idle vote-release test

User requested continued investigation until a fix or exhaustion of options.
The idle tux server is building r66: r65's handle fix plus re-enabled 0022
codec runtime vote release and new 0024. The latter waits for the firmware's
basic devote acknowledgement using the existing serialized AFE transaction
helper, and logs granted handles and acknowledged releases. Sending an APR
packet is no longer counted as firmware acceptance. This is still a diagnostic
candidate, not a validated drain fix.

r65 kernel/initramfs/DTB are also saved on the phone ESP with a `pmos-r65`
recovery entry; r62/r53 recovery entries remain untouched. Current battery at
start of work: 31%, discharging. Local health helper
`artifacts/phase30-afe-vote-health.sh` avoids the intrusive full clk_summary
read and gathers firmware transactions, individual clock counts, ADSP sleep,
PCM state and service health. No speaker volume changes are planned.

r66 built and installed successfully, running `#67`; APK SHA256
`50f7d9930190ff14b0c73509d1dccb2de59ab6ddae98793f2f7c24764a51ae75`.
First idle inspection shows granted block 3/4 handles 0x1c/0x1d and later
0x1e/0x1f, with successful firmware acknowledgement of every corresponding
devote. Unlike r64, there are no 0x100f6 errors. ADSP sleep count has reached
134 and accumulated duration 917400561 ticks (~47.8 seconds), versus the
previous stuck count 1 and ~25k ticks. Idle MACRO/DCODEC prepare counts are
zero, codecs/SoundWire/LPI are runtime suspended, all PCMs closed, all input
and sensor services active, no failed units. This establishes an ADSP idle
sleep fix; system-suspend retention and battery-drain validation are running.

Native pair launched as `phase30-r66-native-suspend.service`. The device did
not become reachable within the expected pair of 60-second RTC cycles plus
hooks. Direct Wi-Fi, Wi-Fi-bound proxy, server jump and USB-IP attempts failed.
The phone then returned without any manual wake or reboot. Both cycles passed
with RTC wake action `pm8xxx_rtc_alarm`; results are saved in
`artifacts/phase30-aop-retention.BKKPaD/`. Intervals including hooks: 83 and
77 seconds. All input/sensor services active, no failed units or AFE errors.
ADSP sleep count reached 360, duration 5353923437 ticks (~279 seconds).

**AUDIO retention is absent from both AOSS and CX snapshots.** CX still has
HLOS/SENSOR/DDR_AUX. The AOSS ring includes MDM_SW/MDM_HW/DDR_AUX and an
all-zero boundary; its older timestamps must not be interpreted as continuous
retention through the entire sleep. This is a confirmed firmware power-state
improvement, not yet an overnight battery-life result. A 900-second unplugged
native suspend measurement is now running as `phase30-r66-drain-15min`, with
RTC alarm and a 25% starting-capacity guard (29% at last completed check).

Upstream follow-up: Qualcomm has also proposed moving WSA/VA macro clocks to
the PM-clock framework, including releasing MACRO/DCODEC while idle:
[v6 series, June 23](https://lists.openwall.net/linux-kernel/2026/06/23/549).
Evaluate that broader series when preparing upstream integration; it is not
included in this measurement. Our smaller 0022 is the targeted test, while
0024's informational transaction logs are diagnostic and should eventually
be reduced. Do not change the running configuration during the drain test.

The 15-minute measurement completed successfully, saved under
`artifacts/phase30-r66-drain-15min/`. Native interval 925 seconds (includes
entry/resume hooks), charge counter 1133000 -> 1105000 uAh: 28 mAh, approximately
109.0 mA interval average. Capacity 29 -> 28%, temperature 38 -> 30 C, unplugged
through the recorded endpoints, RTC wake action `pm8xxx_rtc_alarm`. ADSP
accumulated sleep increased from 6588788399 to 23847934090 ticks, approximately
899 seconds across the interval. All input/sensor services active afterward;
no failed units or AFE vote errors. Audio was not physically retested.

This fixes a real ADSP sleep blocker, but does **not** establish a clear total
drain improvement against the earlier variable 15-minute baselines (~92 and
155 mA, different hook mode/temperature/state). Do not mark high drain fixed
or extrapolate overnight lifetime. Remaining CX HLOS/SENSOR/DDR_AUX votes
need isolation. Awake genpd inspection also shows GCC's custom nominal CX
requirement and the known `pcie_0_gdsc ALWAYS_ON` child; neither an awake
snapshot nor the nominal requirement alone proves which dominates sleep.
The existing r54 cold-reboot evidence makes blindly removing ALWAYS_ON
inappropriate. Next safe isolation needs USB networking so PCIe/Wi-Fi can be
disabled without losing diagnostic access. User must connect USB; current
capacity is 27%, and more long unplugged tests also need a recharge first.
No further test is running. r66 remains deployed, with r65/r62 recovery entries.

### September 10: USB-backed PCIe isolation

USB SSH verified at `felix@172.16.42.1`, r66 (#67), 57% at connection.
Wired r66 native 60-second RTC baseline passed (73 seconds including hooks),
saved in `artifacts/phase30-r66-usb-baseline/`. CX still shows
HLOS/SENSOR/DDR_AUX. It was charging, so this is a vote comparison, not a
battery-drain measurement.

r67 diagnostic adds 0025: disable PCIe0 host and PHY in the Duo DTS and remove
the PCIe0 GDSC ALWAYS_ON flag. Both are needed to isolate the domain without
repeating the known-broken active-link resume path. It intentionally removes
Wi-Fi; USB is required. First patch-application attempts failed before build,
then the GDSC hunk was regenerated against the exact packaged source. Nothing
was deployed by the failed builds. Build unit: `duo2-kernel-r67-build` on tux.
Do not promote this no-Wi-Fi diagnostic as a normal-use kernel.

r67 built, installed and booted as `#68`; APK SHA256
`190dad7a2970fa0dcd426136e65c736ab769b2588730c039c97bfbc332734f04`.
USB works, wlan0 absent as intended, PCIe0 GDSC confirmed `off-0`, no failed
units. Wired RTC test passed (84 seconds including hooks), but CX retained
HLOS/SENSOR/DDR_AUX (also transient modem vote). Saved metrics and snapshots:
`artifacts/phase30-r67-usb-test/`; raw trace transfer timed out and may be
partial. PCIe0 retention is not the only blocker.

With PCIe0 still disabled, console_suspend=Y also passed RTC (84 seconds) and
left HLOS/SENSOR/DDR_AUX unchanged. Console setting restored N. Full compressed
archive: `artifacts/phase30-r67-console-y.tar.gz` and extracted directory.

Next combined isolation is running in `phase30-r67-pcie-usb-isolation`:
`artifacts/phase30-pcie-usb-isolation.sh` verifies PCIe0 is off, suspends the
console, unbinds both exact USB controller drivers, runs native RTC sleep,
archives locally, and restores drivers/gadget/console in its exit trap.
USB SSH is intentionally unavailable during this test. No battery inference
from the wired tests. r66 APK is retained at `/var/tmp/` for rollback afterward.

Combined PCIe-off/USB-unbound/console-suspended test passed RTC (75 seconds),
archive `artifacts/phase30-pcie-usb-isolation.KDjgFP.tar.gz`. HLOS/SENSOR/DDR_AUX
persisted. Primary USB returned; secondary USB rebind failed with a GDSC
power-on timeout and remained unbound (primary SSH usable). A reboot is needed
to restore that controller; do not call the complete USB restoration successful.
Before suspend, primary USB domain stayed on without attached devices, as did
the unused UFS-card and four MMU-TBU domains.

**Second concrete blocker: GCC sync_state is pending on the driverless GMU.**
GCC and GPUCC platform `state_synced` were both 0; GMU has no bound platform
driver although it is initialized through Adreno. The generic-domain framework
retains boot-on domains until the provider's synchronization callback clears
`stay_on`. Generic genpd pseudo-device `state_synced=1` does not prove GCC's
callback ran: the callback is assigned to the real GCC platform device.

One-time supported sysfs handover (`printf 1` to GCC `state_synced`, no newline)
turned off all four unused TBU domains and UFS-card, without new kernel errors.
It is a diagnostic only, reset on reboot, not a packaged workaround. Source:
`artifacts/phase30-gcc-sync-test.sh`; data in `phase30-gcc-sync.djBMCO` inside
the next archive. Post-handover RTC test passed (70 seconds), and **HLOS is now
absent**, leaving SENSOR/DDR_AUX. Archive:
`artifacts/phase30-r67-synced-suspend.tar.gz`. Secondary USB was still unbound,
PCIe disabled, console temporarily suspended; this is not yet a normal-kernel
or battery-life validation. Upstream has a matching GMU binding fix proposal:
https://www.spinics.net/lists/kernel/msg5891344.html and newer series
https://lore.gitlab.freedesktop.org/drm-ai-reviews/20260513-gmu-sync-state-fix-v1-0-6e33e6aa9b4f%40oss.qualcomm.com/

Next SENSOR isolation is running: leave SLPI running while sensor readers and
its FastRPC service stop, mask SLPI wake along with ADSP/modem, and take another
RTC snapshot. A bind-mounted diagnostic sleep hook and `/run` service drop-in
are removed by the test exit trap and disappear on reboot. No persistent sensor
policy changes. Scripts: `artifacts/phase30-keep-slpi*`; unit
`phase30-r67-keep-slpi`. Need verify recorded pre-sleep SLPI state and result.

SLPI-retained cycle passed RTC; archive
`artifacts/phase30-keep-slpi.cDoaCI.tar.gz`. Journal explicitly records
`SLPI retained state=running` before suspend. **SENSOR is absent from the CX
snapshot**, leaving only DDR_AUX (AUDIO and HLOS also absent). Original sleep
hook SHA256 `4d31ba860f325e4ff990ae3df6f34221a7c2884d0ea955154f00e6565dcd4560`
was restored, runtime drop-in removed, all input/sensor services active.
This implicates forced SLPI shutdown as a retention source; no permanent
sensor-policy change has been deployed yet.

Next manual checkpoint: unplugged 900-second combined test. Current battery
72%. `phase30-wait-unplugged-drain.sh` waits up to 10 minutes for three
consecutive unplugged/discharging samples, requires at least 35%, and verifies
GCC is still synchronized before running the temporary SLPI-retained test.
It arms the RTC through the established harness, saves logs locally and
restores the temporary sleep hook/drop-in afterward. USB must be reconnected
after about 17 minutes to retrieve results. **Do not reboot before this test:**
the diagnostic GCC handover is reset by reboot. r67 intentionally lacks Wi-Fi.
Secondary USB remains unbound after its failed rebind; the connected primary
USB port works. Restore the normal r66 kernel and reboot after diagnostics.
No claim of full deep-sleep or overnight drain resolution yet.

Wait-for-unplug service is armed as `phase30-r67-unplugged-drain`; no sleep
measurement starts until USB is disconnected. Local pmaports APKBUILD r68
excludes diagnostic 0025 again so ordinary future builds retain Wi-Fi and the
PCIe workaround. r68 is not built; server recipe remains the diagnostic r67
until explicitly resynchronized. Patch 0025 and r67 APK remain for reproduction.

### Combined unplugged result (2026-09-10)

`phase30-r67-unplugged-drain` completed successfully. Evidence is archived in
`artifacts/phase30-keep-slpi.emlFCp.tar.gz`. The native suspend transaction took
923 seconds including hooks, with approximately 898 seconds between the sleep
and return journal messages. RTC was the recorded wake source; USB and wireless
charging were offline at both battery samples. Charge counter fell by 25 mAh
(97.5 mA interval average), temperature 35 → 30 C, capacity stayed at 74%.
Percentage alone would have hidden this loss.

The late-suspend CX snapshot contains only DDR_AUX throughout its sampled ring;
AUDIO, HLOS and SENSOR remain absent. SLPI was explicitly recorded running.
This supports the retention isolation findings but does **not** demonstrate a
resolved drain problem: 97.5 mA is still high, and the difference from r66's
109 mA single trial is insufficient to establish a reproducible saving.
The diagnostic configuration also disabled PCIe, unbound secondary USB and
forced GCC handover, so it is not a normal-use validation.

After retrieval there were no failed systemd units, the sensor services were
active, the original sleep-hook hash matched and the temporary drop-in was
gone. Installed the verified r66 APK successfully (including mkinitfs and
boot-deploy) and requested reboot to restore Wi-Fi and reset temporary hardware
isolation. Post-reboot r66/#67 was verified reachable over USB and Wi-Fi
(192.168.1.146 via build-server jump), with no failed systemd units. Initial
SSH attempts timed out while startup completed; recovery required no manual
intervention. The remaining investigation
should distinguish DDR_AUX retention from other current draw; an AOP vote alone
does not establish its contribution to battery loss.

Counter deltas provide a more specific next lead: at 19.2 MHz, ADSP accumulated
902.9 seconds asleep, SLPI 921.3 seconds, and the DDR 451 MHz frequency bucket
896.1 seconds across the measurement. The journal sleep interval was about
898 seconds. DDR low-power counters remained zero (their validity under Mu is
not established). Investigate why DDR stays at that operating point rather
than attributing the entire battery loss to the remaining vote without proof.

### Crypto-engine isolation (2026-09-10)

The running qcrypto driver has no PM callbacks and holds a permanent
393600 kB/s average/peak memory vote. Paired 60-second RTC tests on normal r66
with console suspend enabled passed, first with the module loaded and then
with it removed. Removal was guarded by its zero module reference count and
used normal `modprobe -r`; the exit trap reloaded it successfully. No persistent
kernel/package changes. Archive: `artifacts/phase30-qce-isolation.CiDgHg.tar.gz`.

Tracing proves final EBI aggregate average/peak fell from 393600/393600 to 0/0.
The QCE-off cycle also programmed additional zero RPMh sleep commands. However,
DDR still accumulated time at 451 MHz, and HLOS/SENSOR/DDR_AUX persisted in the
late-suspend CX snapshot. Thus the unnecessary QCE vote is real but not the sole
blocker. Both tests were USB-powered: battery deltas are not drain measurements.
The helper `artifacts/summarize-suspend-icc.py` reports observed updates, not a
complete vote inventory, and request values can remain nonzero on disabled
paths; check final aggregates and the actual RPMh sleep commands too.

Relevant proposed upstream runtime-PM fix (not yet applied here):
https://patchew.org/linux/20260729110455.641256-1-kuldeep.singh%40oss.qualcomm.com/
Next isolated test retains normal r66 PCIe/Wi-Fi, applies one-time GCC handover,
keeps SLPI running with its wake masked, and temporarily unloads qcrypto.
Unit `phase30-qce-combined`; all module/sleep-hook changes restore on completion,
while GCC handover remains until reboot.

**DDR low-power entry confirmed with the combined normal-r66 configuration:**
`artifacts/phase30-keep-slpi.GAImGa.tar.gz` also contains the GCC handover
snapshot `phase30-gcc-sync.oCIPNM`. RTC cycle passed; DDR LPM state 0xd4 advanced
from count 0/duration 0 to count 10/duration 868748288 ticks (45.25 seconds).
DDR_AUX and SENSOR disappeared from CX, leaving HLOS (PCIe0 remains on).
Linux's final EBI aggregate was zero. No failed services after recovery.

Control test with qcrypto restored, but the same GCC handover and SLPI-retained
policy, also passed RTC: `artifacts/phase30-keep-slpi.haFoBo.tar.gz`. DDR_AUX
returned, DDR 451 MHz residency grew by about 53 seconds, and the 0xd4 counter
and duration did not change. This reversal isolates QCE as a DDR low-power
blocker once the other tested prerequisites are satisfied. It does not yet
measure unplugged savings or fix HLOS/PCIe retention.

Candidate r68 adds `0026-crypto-qce-runtime-pm.patch` to normal r66 policy
(Wi-Fi enabled). Based on the upstream v9 proposal, with runtime references
held through asynchronous DMA completion rather than only submission, so the
autosuspend delay is not relied on to protect a long request. Build launched
on the idle tux server. First attempt failed due to the newly inserted checksum
being out of source order; source archive hash was verified unchanged, checksum
order corrected, and retry launched. No new kernel deployed yet.

r68 build subsequently completed, APK SHA256
`797441ae641660d66e292c2bd2d7db76ce2c1f6a3c7614c875009f56d506bcd9`.
Installed with successful mkinitfs/boot-deploy and reboot requested.
Before installation, a baseline r66 `tcrypt mode=400 alg=sha256-qce sec=1`
benchmark completed the first digest case but hit a kernel Oops in
`test_ahash_speed_common`/`wait_for_completion` during the next streaming case.
Saved `artifacts/phase30-r66-qce-tcrypt-oops.txt`; this is **not** a result from
the new patch. Do not count the benchmark as a pass or continue suspend testing
on that tainted boot. The attempted userspace AF_ALG SHA test was unavailable
because CONFIG_CRYPTO_USER_API_HASH is disabled; the Python helper has not
passed and is not evidence of functionality. Further crypto validation remains
necessary before treating r68 as a fully validated driver fix.

r68/#69 booted and passed a native RTC cycle with the QCE module **loaded**,
GCC handover and the temporary SLPI-retained hook. QCE runtime state was
`suspended` before/after, kernel taint 0, no failed units and Wi-Fi connected.
Archive `artifacts/phase30-keep-slpi.Knpioc.tar.gz`: DDR LPM 0xd4 advanced from
zero to count 5/duration 218897408 ticks (11.4 seconds), and DDR_AUX was absent
from the late-suspend CX ring, leaving HLOS. Journal sleep interval was about
50 seconds; this does not establish continuous DDR collapse throughout it.
Temporary diagnostic module source in `artifacts/qce-selftest/` is being built
against the exact base commit and captured running-kernel config, to check
known SHA-256 digests directly without enabling obsolete AF_ALG interfaces.

The temporary direct test module passed on r68: 16 idle-separated SHA-256
digests of `abc` plus streaming `a`/`b`/`c`, each checked against the known
digest. QCE returned to runtime suspend afterward. It was built in `db_mu`
using `--clean-path`, the exact base source archive and captured r68 config,
with matching module vermagic and CONFIG_MODVERSIONS disabled. Since no full
Module.symvers was available, modpost unresolved-symbol warnings were allowed;
the normal module loader resolved its exports successfully. This adds only the
expected out-of-tree taint bit (4096), not a kernel Oops. The diagnostic is not
part of pmaports. A 180-second RTC cycle followed by the same crypto test is
running as `phase30-r68-verify`; its exit trap unloads the diagnostic module.

**r68 verification passed.** Archive
`artifacts/phase30-r68-verify.DCHEKf.tar.gz` includes the native suspend result
`phase30-keep-slpi.nLCoIg`: 200-second total interval, RTC wake, DDR LPM 0xd4
duration delta 2826204160 ticks (147.2 seconds). The single-worker direct crypto
test passed again after resume and QCE returned to runtime suspend. A subsequent
four-worker test passed all four sets of 16 digests plus streaming input (68
known-digest checks), exercising concurrent queued requests. Evidence:
`artifacts/phase30-r68-qce-four-worker-result.txt`. Temporary module unloaded.
No failed services; SLPI, sensor proxy and hinge reader active; original
sleep-hook hash restored. Wi-Fi is connected. This validates QCE's DDR-blocker
fix, not the entire deep-sleep/battery issue or the unrelated tcrypt failure.

Manual checkpoint: `phase30-r68-unplugged-drain` armed at battery 92%.
It verifies r68/#69, QCE present/idle and no test module, then waits up to ten
minutes for the cable to be disconnected before starting a 900-second native
suspend with GCC already synchronized and SLPI temporarily retained. Reconnect
USB after about 17 minutes to retrieve `/var/tmp/phase30-keep-slpi.latest`.
Do not reboot first: that resets GCC handover. Wi-Fi/PCIe remain enabled in this
test, unlike r67. No permanent SLPI or GCC startup workaround was packaged.
Normal post-test hooks restore automatically. The retained PCIe workaround
still produces HLOS retention; battery improvement and overnight validation
remain open. Server/local package recipes are now r68 (normal Wi-Fi plus QCE
patch), not the old PCIe-off diagnostic r67.

### First long r68 result: retention passes, battery sample contaminated

`phase30-r68-unplugged-drain` completed successfully; archive
`artifacts/phase30-keep-slpi.conkMO.tar.gz`. Native transaction lasted 925
seconds; journal sleep interval 12:15:07–12:30:02 (895 seconds), RTC wake.
DDR LPM 0xd4 accumulated 871.995 seconds (roughly 97% of that sleep interval).
The late-suspend CX snapshot contains HLOS only; DDR_AUX remains absent.
Sensor services recovered, QCE is runtime-suspended, original sleep-hook hash
matches, and no systemd units failed.

**Do not use this as a drain measurement.** Initial sample was unplugged and
discharging, but the resumed sample at 12:30:23 was already USB-online/Charging.
Charge counter fell 3694000 → 3673000 uAh (net 21 mAh), but charging contaminated
the endpoint. The summarizer correctly warns it is not a verified continuously
unplugged interval; its raw 81.7 mA arithmetic is not a valid sleep-drain result.
Capacity 94 → 93% and temperature 35 → 32 C are descriptive only.

Repeat with the same configuration; leave the cable disconnected for a full
20 minutes **from physical unplug**, then reconnect. No reboot first. This
provides margin beyond the 15-minute RTC interval and post-resume hooks.
Repeat is armed as `phase30-r68-unplugged-repeat` (30-minute service limit;
the existing helper waits up to ten minutes for unplug before beginning).

**Repeat did not run:** unit started at 12:32:18 and timed out waiting for
unplug at 12:42:28. On reconnection at about 13:27 the latest result pointer
still referenced `phase30-keep-slpi.conkMO`; do not count it as a new sample.
The old watcher did not log individual power-supply states, so we cannot tell
whether unplug happened after the window or charger reporting remained stale.
The only failed unit is this diagnostic watcher; sensor services are active,
QCE is runtime-suspended, GCC state_synced remains 1, battery 94%.

Updated and copied `phase30-wait-unplugged-drain.sh`: default wait is now
3600 samples (roughly one hour), configurable by UNPLUG_WAIT_SECONDS, with
state-change and once-per-minute USB/wireless/battery-status logging. Syntax
check passed. No new measurement is armed: await the user's readiness first.
When arming, use a 90-minute service limit to accommodate the longer wait plus
the 15-minute measurement, and ask for 20 minutes disconnected from actual
unplug. Do not reuse the former 30-minute service limit with the new default.

User readiness received; rearmed as `phase30-r68-unplugged-repeat2` with the
90-minute service limit. Preflight: r68/#69, battery 96%, GCC synchronized,
QCE runtime-suspended and diagnostic module absent. Initial USB SSH commands
timed out before creating the unit; verified it was absent, then successfully
started it over Wi-Fi via the tux server. Await unplug and the new result;
do not reuse the previous `conkMO` measurement.
`systemd-run` confirmed launch (invocation
780d34885676419a83b07749f227d4f4), but subsequent SSH checks timed out and the
Wi-Fi route became unavailable. This is compatible with the test entering
suspend if USB was already disconnected, but actual test entry is not yet
verified. Do not wake it merely to query status; retrieve the unit journal and
new unique result after the requested 20-minute interval.

### Clean r68 drain result (retrieved over Wi-Fi September 10)

`phase30-r68-unplugged-repeat2` succeeded. Its watcher observed USB=0,
wireless=0 and Discharging immediately at 13:36:04, started the test at
13:36:06 and completed at 13:51:22. Therefore the connection loss after arming
was consistent with actual test entry, not another expired watcher.
Archive: `artifacts/phase30-keep-slpi.NeFeLb.tar.gz`.

Both measurement endpoints were unplugged/discharging. Charge counter fell
3787000 → 3766000 uAh over 912 seconds: **21 mAh, 82.9 mA interval average**,
including hooks. Percentage stayed 96%; temperature 32 → 31 C. Native sleep
journal interval 13:36:17–13:51:12 (895 seconds); RTC was the wake source.
DDR low-power 0xd4 duration advanced 16767351808 ticks, about 873.3 seconds.
The late-suspend CX snapshot contains HLOS only, with DDR_AUX absent.

This is a valid new interval, but not a matched before/after comparison with
the earlier r66/r67 runs (different temperature, charge level and diagnostic
configuration). Do not claim a precise percentage improvement. Drain remains
high despite confirmed DDR low-power entry. Next target is remaining HLOS
retention; the normal PCIe0 ALWAYS_ON workaround is a leading suspect, not yet
isolated as the sole cause in this configuration.

At retrieval, the phone remained on r68/#69, Wi-Fi reachable via tux at
192.168.1.146, USB offline, battery 86%, GCC synchronized, QCE runtime-suspended.
Sensor services are active and the original sleep hook hash matches. The only
failed systemd unit is the historical ten-minute unplug watcher, not a device
service or the successful repeat. No new test armed. Before a PCIe/Wi-Fi
isolation that could remove the current SSH path, reconnect USB for debugging.

### Combined PCIe-off/QCE-off isolation (September 10)

After USB reconnection, reused the verified r67 diagnostic APK rather than
building another kernel. It disables the PCIe0 host/PHY and removes that
domain's ALWAYS_ON flag. Booted #68, PCI bus empty as intended; USB SSH works.
`phase30-r67-qce-combined` ran the existing GCC handover, unloaded unused
qcrypto, retained SLPI, and ran a native 60-second RTC test. Its exit traps
restored qcrypto and the normal sensor sleep hook.

Archive: `artifacts/phase30-keep-slpi.mNgNej.tar.gz`. Test succeeded, RTC IRQ
187 (`pm8xxx_rtc_alarm`), 84 seconds including hooks; native sleep was
17:07:36–17:08:34. All 42 late-suspend CX records have zero client votes,
with advancing timestamps close to the syscore capture. HLOS is absent in
this combined configuration. This strengthens the PCIe retention diagnosis,
but is not a strict one-variable comparison against r68 (QCE unloaded versus
runtime-suspended, and a fresh boot). It does not prove CX collapse: cxsd/aosd
counters still read zero. DDR 0xd4 advanced only 167740416 ticks (~8.7 seconds),
so continuous DDR low-power residency is not demonstrated in this wired run.
Battery was charging throughout; no drain inference is valid.

Restored and rebooted the normal r68/#69 kernel after collection. USB SSH,
Wi-Fi at 192.168.1.146 and all three sensor services returned; the original
sleep hook checksum matches. GCC's temporary handover resets on reboot.
No test remains armed. Next engineering work is
the PCIe/GCC suspend/resume sequencing, not shipping the Wi-Fi-disabled
diagnostic as a fix. Unplugged combined measurements remain necessary.

### r69 PCIe0 retention candidate

Source review identified the missing distinction between explicit GDSC OFF
and hardware retention. Our PCIe driver can retain an active link in suspend,
whereas the former PWRSTS_OFF_ON domain attempted to collapse it. ALWAYS_ON
avoided that failure but retained a parent vote. Upstream uses PWRSTS_RET_ON
for comparable PCIe domains:
https://lists.openwall.net/linux-kernel/2024/12/19/1122

r69 adds `0027-clk-qcom-sm8350-pcie0-retention.patch`: change PCIe0 only to
PWRSTS_RET_ON and remove ALWAYS_ON, retaining the vote-register/flip-flop
configuration. PCIe1, PHY, interconnect policy and DT stay unchanged. Unlike
r67, Wi-Fi remains enabled. This is a candidate, not an established SM8350
fix; hardware retention must be validated on the device. r68 remains the
rollback APK. Build server was idle before starting `duo2-kernel-r69`.

Validation script: `artifacts/phase30-r69-retention-test.sh`, staged platform
test then RTC-bounded native suspend with temporary GCC handover/SLPI
retention and packaged QCE runtime PM.

Build succeeded; r69 APK SHA256:
`baacb158bb6f2698725498edd6bfd07eba2cfae729309ca43c4ff685ce6503b9`.
Installed and booted #70 with USB and wlan0 at 192.168.1.146. Staged platform
and native deep tests passed on the same boot, no failed services or PCIe
timeout. Archive `artifacts/phase30-r69-retention.DcfoFk.tar.gz`.
The real sleep interval was 17:22:02–17:22:57; wake IRQ228 was the RTC.
All 42 late-suspend CX records had zero votes, now with Wi-Fi enabled and QCE
loaded/runtime-managed. DDR 0xd4 advanced 520531968 ticks (~27.1 seconds).
This is encouraging but not a drain measurement (USB charging) or proof of
continuous CX collapse. Repeat script `artifacts/phase30-r69-repeat.sh` stopped
on its second cycle: native sleep resumed, but ExecStopPost failed because D6
SPI-HID returned zero headers and never became ready. The first repeat cycle
passed and wlan0 gateway ping had 0% loss. The failed cycle also retained USB
and associated Wi-Fi, with no PCIe GDSC timeout or reboot, and its late CX
snapshot again has all-zero votes. Do not count that as a successful complete
resume. Archives: `artifacts/phase30-r69-repeat.GdHNfh.tar.gz` and
`artifacts/phase30-keep-slpi.BGGAbd.tar.gz` (failed-cycle raw harness files and
kernel/journal logs; no complete after sample).

Re-running the existing input post hook succeeded without reboot. Whether the
D6 failure relates to newly permitted parent retention or the existing input
recovery race is not established. r69 remains an experimental candidate;
further input recovery validation and unplugged drain testing are required.
No test is armed. Original SLPI hook is restored; GCC handover remains until
reboot. Do not mark the overall drain or suspend-reliability task complete.

User confirmed pen and touch recovered. The next run, unit
`phase30-r69-repeat2`, passed all three native RTC cycles on the same boot,
archive `artifacts/phase30-r69-repeat.hAOJAg.tar.gz`. D6 reports ready and no
new suspend failure occurred. The only failed unit is the preceding repeat
test. HLOS remains absent in all three snapshots; each contains a single
DDR_AUX=1 record among otherwise zero votes. Gateway ping loss was 0%, 0%,
then 66% (1/3 replies), so connectivity returned but was not lossless.
USB was connected for cycle 1 and disconnected for cycles 2 and 3. Missing
USB SSH was resolved via Wi-Fi; the device reports USB offline/Discharging.

At 97% battery, preparing the first r69 900-second unplugged drain run via
`phase30-r69-unplugged-drain` and `artifacts/phase30-r69-wait-unplugged.sh`.
Same temporary GCC/SLPI prerequisites and QCE runtime PM as the clean r68
interval. Await completion before any drain claim; request 20 minutes without
touching or reconnecting the device.

### r69 clean unplugged result

`phase30-r69-unplugged-drain` succeeded; archive
`artifacts/phase30-keep-slpi.mNHpjP.tar.gz`. Both endpoints were Discharging,
USB=0 and wireless=0. Charge counter 3820000 → 3802000 uAh over 913 seconds:
18 mAh, **71.0 mA interval average including hooks**. Capacity 97→97%,
temperature 34→29 C. Native sleep 17:50:45–18:05:40 (895 seconds), RTC wake
IRQ228. DDR 0xd4 accumulated 16757483520 ticks, **872.8 seconds**. All 42
late-suspend CX records have zero votes; HLOS and DDR_AUX are absent there.

D6 reports ready; SLPI, hinge and sensor proxy active, QCE runtime-suspended,
original SLPI sleep hook checksum matches. Post-test Wi-Fi gateway ping
returned 5/5 packets. The only failed unit remains the old r69 repeat with
the D6 error, not this measurement. No test is armed.

The lower observed current versus r68 (~83 mA) is encouraging, but different
temperature and non-paired trials prevent assigning a precise saving to the
PCIe patch. High drain, permanent GCC/SLPI policy and long-term reliability
remain unresolved; retain r68 rollback and do not close the drain checklist.

### r69 broader AOSS check

Allowed `phase30-keep-slpi-test.sh` to accept AOP_MONITOR_MODE, retaining cxpc
as default. Unit `phase30-r69-aoss` ran a 180-second rbsc test with the same
kernel/GCC/SLPI/QCE prerequisites, unplugged. It passed RTC wake and D6/input
and sensor recovery. Archive `artifacts/phase30-keep-slpi.CFDlmp.tar.gz`.

AOSS mode 0xaa's last record is an all-zero boundary at timestamp 0xd5172943.
Its age at syscore resume is 175.296 seconds; syscore before/after ticks
72294489831/75660226053 span 175.2988 seconds. Thus the preceding nonzero
TZ/HYP/HLOS/L3/DDR_AUX rows are from immediately before entry, not persistent
late-sleep blockers. Unlike CX monitoring, this AOSS ring stopped advancing
at the entry boundary. This is consistent with a deeper low-power transition,
but is not a direct continuous AOSS-residency measurement.

DDR 0xd4 accumulated 3289266176 ticks (~171.3 seconds). Short battery interval
lost 7 mAh over 202 seconds, dominated by transition overhead and gauge
granularity; do not compare its derived current to the 15-minute tests.
Pen charger reads disabled, so no enabled charging-transmitter load was found.
Wi-Fi via build-server jump was intermittent; direct wlp2s0-bound SSH worked.
All three IPTSD services and SLPI/proxy/hinge are active after retrieval.
No test is armed. Next: a one-hour unplugged interval to separate persistent
sleep draw from entry/exit overhead before additional kernel changes.

### r69 one-hour test armed

User approved a 65-minute untouched interval. Preflight September 10 20:27:
r69/#70, 72% battery, Discharging, USB offline, D6 ready, GCC synchronized,
no other running phase30 tests. Added validated DRAIN_SECONDS (60–3600,
default still 900) to the unplug watcher. Unit `phase30-r69-unplugged-hour`
uses DRAIN_SECONDS=3600, UNPLUG_WAIT_SECONDS=60, RuntimeMaxSec=4500.
Invocation: `9df4042994ca45bf8bc8e6f3566a5bf0`.
It observed USB=0/wireless=0/Discharging and started the 3600-second test at
20:27:48. Unique output `/var/tmp/phase30-keep-slpi.pKJkAG`.
Results pending. Leave untouched/unplugged for 65 minutes; expected retrieval
after about 21:33 local time. Do not infer success merely from unit startup.

### r69 one-hour result

`phase30-r69-unplugged-hour` completed successfully. Archive:
`artifacts/phase30-keep-slpi.pKJkAG.tar.gz`. Both endpoints Discharging,
USB=0/wireless=0. Charge counter 2829000→2748000 uAh: **81 mAh over 3612
seconds, 80.7 mA interval average**. Capacity 72→70%, temperature 33→27 C.
Native journal sleep 20:28:08–21:27:58 (3590 seconds), wake IRQ228/RTC.
The final sample was captured at 21:28:06, so time spent awake before later
retrieval does not affect this measurement.

DDR 0xd4 duration increased 67354242048 ticks (~3508 seconds), count +408.
All 42 late-suspend CX records have zero votes. D6 reports ready and SLPI,
sensor proxy and hinge services are active after retrieval.

This rules out short-test transition overhead as the sole explanation for
the remaining ~80 mA draw. It does not establish savings from r69 versus r68,
and a clean final vote ring cannot exclude other hardware loads or activity
earlier in the interval. Further subsystem/peripheral isolation is needed;
do not mark high drain fixed. r69 remains installed; no test is armed.

### Diagnostic-overhead isolation in progress

At 23:37, r69 remained on the same boot, 46% battery, Wi-Fi-only access,
pen charger disabled. ModemManager reports the SIM locked and modem power
state off; no cellular connection was changed. ADSP/modem/SLPI duration
counters all advanced substantially over the hour, so broad processor
shutdown is not the first next experiment.

Unit `phase30-r69-rbsc-drain` starts a 900-second unplugged interval with
AOP_MONITOR_MODE=rbsc, retaining all other r69/GCC/SLPI/QCE settings. Purpose:
compare the AOSS monitor (which stops at the sleep boundary) with the CX
monitor whose 10 ms samples continued during the earlier high-drain runs.
Do not attribute overhead to monitoring until the comparison completes.

Read-only firmware disassembly is reproducible with
`artifacts/inspect-aop-monitor.py`, guarded by the backup's SHA256. The ARM
ELF loads at physical 0x0b000000 but uses zero-based internal pointers.
Monitor timer control is at 0xe10c, boundary handler 0xe16c, message parser
0xe374, and log_once's stop path near 0xe352. The parser recognizes log_once
and defaults it to zero; no unvalidated firmware command has been sent.

Local-only harness improvements preserve diagnostic files on a failed native
suspend transaction and still return its error. These are not yet deployed
and do not change the running comparison.

Upstream lead for later review: GCC runtime-PM support with a CX parent:
https://lists.openwall.net/linux-kernel/2026/08/19/1124
Our DTS already links GCC to CX and adds a custom NOM requirement, but its
descriptor lacks use_rpm. This is not yet established as a drain cause.

### Monitor comparison and peripheral-rail trace results

The rbsc 900-second interval passed: archive
`artifacts/phase30-keep-slpi.pDEJeo.tar.gz`, RTC wake and D6 recovery.
Discharging/USB=0 at both endpoints, 1787000→1758000 uAh over 912 seconds:
29 mAh (~114.5 mA), temperature 34→31 C, capacity45→45%. Switching to the
AOSS monitor did not reduce the observed drain. Because temperature, battery
voltage and time differ, this is not a precise monitor-overhead estimate,
but it does not support CX monitoring as the main cause.

Deployed the harness error-capture improvements after that run completed.
Then `phase30-r69-regulators` passed a 60-second RTC cycle, archive
`artifacts/phase30-r69-regulators.HBhoBC.tar.gz`. Regulator trace enabled only
for this test and disabled by its exit trap. It confirms complete disable
events before machine_suspend for D6 vreg_l3c_3p0, panel DDIC/vddio/vdd rails
(vreg_l1d_ddic_1p216, vreg_l12c_1p8, vreg_l13c_3p0), shared 3.07V panel/USB
vreg_l2b_3p07, and refgen. UFS vcc also disables. The shared vreg_l5b_0p88 and
vreg_l6b_1p2 do not have complete-disable events; their awake consumer lists
include PCIe PHY alongside USB/DSI. WCN PMU supplies remain enabled.
Consumer load values in regulator_summary are requests, not measured current.

Next controlled comparison needs the PCIe host/PHY disabled with QCE idle/off,
GCC handover and SLPI retained, now measured for drain rather than just votes.
Reconnect USB before deploying the no-Wi-Fi diagnostic; Wi-Fi is the only
current connection. r69 remains installed, no test is running. High drain is
not solved; no further remote-processor or regulator state was changed.

### PCIe-off unplugged comparison armed (September 11)

USB access verified. Installed the existing r67 diagnostic APK (SHA256
`190dad7a2970fa0dcd426136e65c736ab769b2588730c039c97bfbc332734f04`),
with successful mkinitfs/boot-deploy, then rebooted to build #68. PCI devices
are absent as intended; D6 is ready and all three iptsd units plus SLPI are
active. Battery 45%. Normal r69 APK remains in /var/tmp for restoration;
Wi-Fi is intentionally unavailable on this diagnostic kernel.

`phase30-r67-pcie-off-drain.service` runs the new local harness
`artifacts/phase30-r67-wait-unplugged.sh`. GCC handover is verified at 1,
qcrypto is unloaded (restored by exit trap), and the service is waiting for
physical unplug before a 900-second rbsc/keep-SLPI native suspend test.
The unplug watchdog is one hour; no drain result exists yet. Ask the user to
unplug, leave untouched for 20 minutes, then reconnect USB for collection.
Restore r69 after collecting results. This is isolation, not a permanent fix.

### PCIe-off drain result (September 11)

Saved `artifacts/phase30-keep-slpi.JJoamb.tar.gz` and extracted directory.
Native suspend passed, RTC alarm IRQ188; input ready after return. The test
recorded 1830000→1813000 uAh over 912 seconds: **17 mAh, 67.1 mA** including
hooks. Both endpoints discharging with USB/wireless charging offline,
capacity47→46%, temperature36→27 C. Machine sleep lasted 889 seconds
(09:06:53–09:21:42). DDR low-power accumulated 16669898752 ticks, ~868.2 s,
about 97.7% of that interval. No premature wake is evident.

PCIe/Wi-Fi/PHY removal therefore does not eliminate the remaining drain.
This reading is lower than the recent r69 rbsc result, but not a matched
thermal comparison and close to the earlier r69 71 mA interval: do not claim
a quantified Wi-Fi saving. The broad cause remains unresolved. r69 was
reinstalled successfully through apk/mkinitfs/boot-deploy and reboot requested
after collection. Recovery verified: build #70, USB SSH reachable, wlan0 UP
at 192.168.1.146, D6 ready, all three iptsd units plus SLPI/proxy/hinge active,
QCE runtime-suspended. Original sleep-hook checksum restored. No test armed.

1. Validate candidate r62's explicit IPCC child hardware disable with repeated
   RTC-bounded tests, keeping ADSP running. Check audio, input, sensors and Wi-Fi.
2. Reduce the remaining drain: the unplugged one-hour r62 test completed but
   lost 165 mAh. The matched console N/Y trial found no reproducible saving.
   Investigate ADSP/DDR retention and AOP votes with one-variable tests.
3. Repeat overnight and confirm that the 15-minute premature-wake loop is gone.
4. Move from the broad temporary wake suppression to event-aware handling:
   periodic battmgr property updates must not wake APSS, while cable/pad state
   changes should remain valid wakes.
5. Investigate why Microsoft's ADSP firmware emits LPASS GLINK traffic at the
   suspend boundary. Prefer masking/deferred processing of non-wake messages
   over restarting the remoteproc once a safe distinction exists.
6. Fix the PCIe0/CX resume sequence before removing `ALWAYS_ON` permanently.

The known-good kernel and initramfs are retained as the `pmos-r53`
systemd-boot entry. Older pre-r18 through pre-r38 snapshots were moved intact
from the full ESP to `/home/felix/boot-backups/` on the device root filesystem.

### Patched physical lid repeat, 08:43 UTC

The user confirmed inward closure slept and reopening woke the device, with
noticeable wake and touch delays. Deep suspend ran 08:43:34.981–08:43:47.645 UTC;
SLPI/IPCC IRQ234 client4 signal0 woke it before the backup alarm. ModemManager
retained PID11747 with zero restarts; three cellular-only pings passed.
Input recovery service finished at 08:43:49.887, but touch only logged started
at 08:43:51.892: 4.25 seconds after kernel resume. Thus service completion is
not touch readiness. About two seconds are the explicit D6 touch-mode arming
wait in Rust enable_touch(), inherited from the original workers; reducing it
requires controller validation. Pen logged started at 08:43:50.440 but no pen
frames were recorded, so physical pen acceptance remains pending. Exact
physical-open-to-display latency was not measured. Trial lid policy/alarm were
removed afterward; runtime modem and input fixes remain active. Evidence:
`lid-repeat2-result.log`, `lid-repeat2-timing.log`, `lid-repeat2-acceptance.json`.

Follow-up: user confirmed pen and mobile-data indicator worked after the patched lid cycle. A default-preserving 1000 ms touch-arm trial is staged but not active; hardware timing validation remains pending.

### One-second arm lid trial: physical acceptance failed

At 09:23 UTC the user reported a frozen-feeling desktop for more than ten
seconds after reopening, with delayed touch and Wi-Fi; it later recovered.
Kernel resume was logged at 09:23:57.343, touch started at 09:24:00.556
(3.21 seconds later, daemon startup 1103 ms), and Wi-Fi activated at
09:24:02.825 (5.48 seconds later). Both panels subsequently produced finger
and pen contacts, with zero touch timeouts. ModemManager remained PID11747
with zero restarts. GNOME logged network-menu updateForConnection exceptions;
no causal link to the perceived freeze is established. The recorded readiness
times do not measure physical opening to usable display, and cannot refute
the reported delay. This is NOT acceptance of the shorter arm delay.

Restored the packaged two-second worker and removed temporary lid policy,
alarms and trial timers. User confirms the desktop is responsive. Further
work must distinguish kernel wake latency, compositor responsiveness and
actual event delivery before promoting faster initialization or permanent lid
policy. Evidence: touch-timing-lid-{result,kernel,health,warnings}.log and
touch-timing-lid-acceptance.json.

Before this trial, the stock worker hit another pen-service-check timeout
during setup at 09:22:23, triggering fallback before the candidate started.
Rust services and boot selection were restored. The trial script now stops
the input group before daemon-reload, to avoid overlapping that reload with
its bounded systemctl health check. This avoids one setup overlap, but does
not establish a general fix for the service-watch timeout.

### Diagnostic repeat 2: normal return confirmed

User reported “returned fine” with packaged two-second arm timing. Logind
suspend ran 09:42:12–09:42:40 UTC. Touch started at 09:42:45.004 (~4.5 s
after userspace resume), Wi-Fi activated at 09:42:45.717 (~5.2 s). All 90
bounded GNOME property probes succeeded; the slowest took 0.693 s just after
resume. Trace retained all 6818 events, including 1920 DRM delivery events.
This cycle did not reproduce a prolonged GNOME response stall. It does not
resolve the earlier physical report or measure physical-open-to-visible-frame
latency. The slowest device resume callback was ath11k early resume, 1.309 s;
its normal resume callback added 0.207 s.

ModemManager retained PID11747, zero restarts. Cellular-only ping: 3/3. Both
Rust workers active, no failed units. Recorder stopped, trace saved and private
instance removed; temporary lid policy/timer and RTC alarm cleared. Evidence:
resume-diagnostic-2/ and resume-diagnostic-2-result.log. The one-second setting
remains experimental and disabled.

### Batched input service queries, 09:50 UTC

Changed input sleep helper to fetch Id and ActiveState for all relevant units
in one systemctl call per check, validating exact membership, states and
duplicates before any controller reset. All 35 input tests pass. Read-only
Duo benchmark (five pairs) returned identical states and reduced a query
from 165–254 ms sequential to 77–112 ms batched. Full two-second Rust touch
arming and the five-second unbound safety interval remain unchanged.

Built input/resume 0.1-7 RPMs and SRPM, retained under input-batch-packages/
with SHA256SUMS. Staged helper atomically at the existing runtime override
path; rollback copy is device BASE/input-sleep-before-batch. Reboot still
reverts to the installed packaged helper. No permanent image deployment.

RTC/logind suspend validation passed: suspend 09:49:27, resume09:50:08.024;
recovery service finished09:50:10.127 and touch started09:50:12.167 (~4.14 s
after resume). Modem PID11747 unchanged, zero restarts; direct cellular ping
3/3, Wi-Fi subsequently connected, no failed units, alarm cleared. This one
cycle does not establish an end-to-end latency improvement; user physical
confirmation after this automated cycle is pending.

Wi-Fi investigation: live WoWLAN and PCI wake disabled; driver has no runtime
pm_policy parameter. Local ath11k core default late suspend powers down the
HIF; early resume powers it up. The alternative ATH11K_PM_WOW is selected at
probe by policy (DMI in the inspected source), not by merely enabling a
NetworkManager wake trigger. No Wi-Fi setting or kernel changed. A retained
firmware path would need kernel/platform validation before adoption.

### Lock-screen nonresponse after batch RTC cycle

The user subsequently reported that the screen went off, double-tap woke it,
but touch appeared unresponsive. Before intervention, D6 reported ready; both
Rust workers were active, pen_blocked=false, and touch contact counts had
increased on both panels. GNOME answered D-Bus and reported LockedHint=yes.
A bounded independent libinput reader recorded touches on both panels. User
then confirmed “Lock screen responds now”. No input or desktop restart was
performed: touch PID23446 and pen PID23445 remained unchanged with zero
automatic restarts and no failed units. Diagnostic reader stopped.

This is spontaneous recovery, not a demonstrated fix. Service health and
startup timestamps alone are insufficient for physical acceptance. The cause
of intermittent lock-screen nonresponse remains unresolved. Evidence:
touch-unresponsive-*.log and touch-unresponsive-acceptance.json.

### GNOME network callback fix prepared (not active)

Inspected the exact installed Shell 50.5 GResource and confirmed existing
keyboard/unlock lifecycle overlays are active. ScreenShield uses input-blocking
lightboxes during blanking and hides them on user activity; this alone does not
explain prolonged touch nonresponse. No lock/authentication behavior changed.

Repeated resume errors in status/network.js have a concrete lifecycle cause:
NMDeviceItem._addConnection subscribes to connection changed signals, while
_removeConnection destroyed/deleted the item without disconnecting. Patch0004
releases the owner's callbacks and guards a late invocation with no item.
Focused tests fail on original and pass on patched removal/re-add/late events.
All three extracted-Shell regression suites and RPM syntax checks pass.
Built surface-duo2-shell0.1-2, preserving both existing patches and version pin.
RPM/SRPM, hashes and overlay in network-shell-candidate/. Device staging path:
BASE/network-shell-overlay. Current running Shell still uses packaged old
overlay. Local 95-duo2-network-shell-trial.conf is prepared, not installed.
A fresh graphical session is needed for live validation; user must be ready
to sign back in. Removing the runtime override and starting another session
restores the packaged overlay. This is not a demonstrated touch-freeze fix.

### Network Shell v3 resume follow-up

User reported back online. Logs contain two sleep periods, 10:18:12–10:18:47
and 10:19:15–10:19:54, rather than one ten-second test. First resume aligns
with backup RTC10:18:45; second has SLPI/IPCC IRQ234 client4 signal0 and
Hall-open. Shell PID31839 and modem PID11747 survived both; modem restarts0.
Touch started about4 seconds after each userspace resume, both input workers
active, Wi-Fi/cellular connected, cellular-only ping3/3, no failed units.
Neither patched network callback error recurred. A separate IBus engine
selection timeout appeared at10:20:04 while opening OSK; no cause established.
Physical touch/pen/lock-screen confirmation pending. Recorder completed and
its trace was collected; temporary lid policy/timer/alarm cleared. V3 Shell
overlay and runtime batched input helper remain active. Evidence:
resume-network-v3-result.log, resume-network-v3/, and acceptance JSON.

### November 12: accepted v3 trial and repeated RTC cycles

The user confirmed normal response after the v3 trial. Three more 30-second
RTC cycles at 10:29–10:31 UTC passed with the same GNOME and ModemManager PIDs,
working Wi-Fi/cellular-bound traffic, recovered Rust workers and bounded Shell
DBus responses. These checks complement the physical result; they do not prove
long-sleep reliability or resolve the intermittent lock-screen freeze.

Permanent private image preparation pairs input/resume 0.1-7, lid 0.1-2,
Shell 0.1-3 and ModemManager 1.24.2-3.fc44.duo2.3. The modem rebuild uses baseline
GLib 2.88.0 after dependency checks rejected the earlier RPM built on 2.88.4;
the phone keeps GLib 2.88.3. All 32 modem tests passed again. The lid package
selects quick modem suspend/resume and is enabled only in the new deployment.
Normal two-second touch arming remains; the unsuccessful one-second experiment
is excluded. The pb3 kernel, initramfs and device tree are retained.
Deployment and physical post-reboot acceptance are still pending.

Installed-image follow-up: the device booted the pinned 594e257a… root and both
post-boot verifiers passed with vendor services/overlays, SELinux enforcing and
no failed units. The bounded RTC check recovered both Rust workers, retained
Shell/modem PIDs, and passed Wi-Fi/cellular traffic. It woke early: deep entry
10:52:27, exit10:52:32 with IPCC virq234 client2 signal0 (ADSP), before the
10:52:57 alarm. Therefore this is a recovery pass, not a full 30-second sleep
pass. The alarm was cleared. Touch started10:52:36 (~4 seconds after resume).
Physical closure/reopening, touch/pen and stable closed sleep remain pending;
early ADSP wake and intermittent lock-screen stalls remain open.

### Physical installed-image acceptance, 10:57 UTC

User confirmed “pen and touch recovered fine”. Hall closed at10:55:50,
deep entry10:55:53 and reopening/resume10:57:19. There was no intervening
resume; wake was SLPI/IPCC virq235 client4 signal0. This demonstrates about
86 seconds in the suspend interval and wake on reopening on the installed
image. Modem, lid and both Rust services remained active with zero restarts;
no failed units, Wi-Fi/cellular connected. Display behavior and mobile-data
indicator were not explicitly described by the user. The earlier post-boot
ADSP wake and intermittent lock-screen stalls remain separate open issues.

## Early-wake follow-up (November 12, 11:00 UTC onward)

Three unchanged-policy cycles reached their 45-second RTC alarm deadlines
and passed recovery checks. Kernel suspend intervals were11:00:08–11:00:55,
11:01:13–11:02:01,11:02:19–11:03:06. No early ADSP wake recurred.
The broad ADSP wake-suppression package remains uninstalled.

The built-in CONFIG_QCOM_PMIC_PDCHARGER_ULOG=y debug driver polls ADSP
every second and produced555 chargerpd journal lines in one awake minute.
This is a possible source of unnecessary traffic, not a proven early-wake
cause. A reversible logger-only unbind trial blocked before suspend. Saved
stack shows rpmsg_dev_remove -> qcom_glink_destroy_ept ->
qcom_glink_remove_rpmsg_device -> rpmsg_unregister_device -> device_del.
Inspected source confirms endpoint destruction attempts device removal inside
the driver's existing removal path. Do not repeat live unbind on this kernel.
The timeout cannot unwind this uninterruptible kernel path. Charging status
and input services remained available; no RTC alarm had yet been armed.
The restore marker was retired to prevent a conflicting rebind during shutdown,
and a synchronized forced systemd reboot requested. No persistent driver,
kernel, package or wake-permission change was installed. Recovery verification
is pending. Evidence: early-wake-followup/ in the dated artifact directory.

Recovery update11:09 UTC: reboot has stalled with USB networking still responding, SSH closed, and no ADB/fastboot device. A physical power-button force-restart is required. Trial was transient; the installed sleep/lid image remains selected and will restore the normal logger at boot. Verify new boot ID, packaged services and physical login after recovery.

Recovery verified after the user force-restarted: boot40ecd3be-b5de-49a3-a68e-5c1aba2ff424, correct installed594e257a… root, both packaged verifiers pass, no failed units. The original logger is bound again, ADSP wake permission enabled and RTC alarm empty. Lid reports open without restarts. No further live logger unbind should be attempted on this kernel. Physical login/responsiveness confirmation pending.

### Installed-image unplugged trial armed (November 12)

`duo2-unplugged-30min.service` is waiting for USB and wireless charging offline,
then60 seconds settling before one1800-second RTC-bounded suspend. Device
output `/var/lib/surface-duo2/unplugged-30min-20261112/`; host script/evidence
in `artifacts/sleep-lid-20261112/unplugged-30min/`. Installed stack unchanged,
ADSP wake enabled and original logger restored. Leave device open to avoid
closed-lid resuspension; reconnect USB after35 minutes. Early wake ends the
measurement and is explicitly reported. Before/after charge and thermal data
plus firmware counters saved before reconnect. Awaiting user unplug; no result.

### Unplugged test failed physical recovery (November 12, 12:03 UTC)

The scheduled measurement ended after12.9 seconds with early_wake=true and
zero charge-counter delta. Both endpoints were unplugged/discharging at42 C,
but this is not a valid30-minute drain result; the raw0mA estimate is quantized
and must not be interpreted as zero drain. assessment.json marks it invalid;
the next harness version suppresses drain rates for early wakes/zero deltas.
The script did not resuspend, but later desktop idle sleeps occurred11:40:49–
11:43:08 (modem/IPCC client3 wake) and11:58:10–12:01:33.

User reports both touch and pen unresponsive. D6 ready; packaged daemons active
and recording touch/pen input, no recovery pending. GNOME responds over DBus
and session is locked. GNOME logged repeated touch-downs for an already active
slot; this is evidence to investigate, not an established root cause. Kernel
logged GMU HFI bandwidth-vote timeout at11:28:01. Input target restart produced
fresh pen/touch PIDs13215/13216 but user confirms still unresponsive. Graphical
session restart requested after preserving diagnostics. Physical recovery
pending. Files in artifacts/sleep-lid-20261112/unplugged-30min/.

Recovery follow-up: user confirms desktop/input recovered after GDM restart,
but auto rotation fails. New user Shell PID15267, active session42; old session2
is closing/inactive. Orientation lock is false and Mutter reports
PanelOrientationManaged=true. Proxy PID13218 reports right-up. Installed
iio-sensor-proxy-surface-duo2-3.9-1 includes the SIGUSR1 rearm patch and has
a handler installed; sent SIGUSR1 without restarting desktop/input. Live
accelerometer monitoring and physical rotation confirmation pending.

Rotation recovery confirmed by user: SIGUSR1 rearm alone did not recover
rotation. Restarted only iio-sensor-proxy with temporary debug logging;
accelerometer samples were received and user subsequently confirmed rotation
works. Evidence saved in unplugged-30min/rotation-proxy-debug.log. Removed
temporary /run debug drop-in and restarted proxy with normal logging; sensor,
touch, pen and lid services active. This establishes recovery, not the cause
of the earlier rotation failure or a permanent sleep reliability fix.

During debug cleanup at12:11:52, Rust touch exited with "Pen service check
timed out" and its failure handling stopped pen. This coincided with
systemd daemon-reload/proxy restart; causation is unproven. Started
duo2-rust-input.target again; touch, pen, lid and sensor proxy all active.
The health-check timeout remains a separate reliability follow-up.

### Input health-check timeout candidate (November 12)

Built and staged Rust input 0.1.0-3 to tolerate a transient systemctl timeout
without tearing down pen and touch. Touch releases contacts and pauses output
while health is unknown; resumes after a successful retry, fails closed for
confirmed service failure or 30 seconds unknown. 63 package tests and three
ARM64 watcher tests pass; non-emitting device preflight passed. No activation
yet: waiting for physical trial readiness. Evidence and rollback scripts:
artifacts/sleep-lid-20261112/input-health/. Separate desktop freeze unresolved.

Health candidate physical trial completed: first attempt rejected by SELinux
file label (not a valid candidate test). Corrected labels and verified actual
candidate PID20297 before second cue. User confirms second trial normal; logs
show both touch receivers, both pen receivers, pen blocking and touch return,
zero contact timeouts. Automatic vendor restoration verified12:23:45 with
no runtime override remaining. Candidate RPM0.1.0-3 is not yet installed.
Evidence: input-health/trial-result.json and trial-complete.log.

### Current-image integration verified (November 12, 15:15 UTC)

Subsequent Plasma Mobile image work already integrated Rust input0.1.0-3.
Current boot4ff2d79a-e6c4-47e7-a616-93bf12029dda uses root2d620b19…;
GNOME is the current desktop. Full packaged input verifier passes against
the Plasma deployment plan, including both binary hashes and vendor paths.
No local input overrides or failed system units. No duplicate image build or
reboot performed here. Original pre-sleep rollback was archived by the newer
image work; current pre-Plasma rollback and rescue entries remain present.
User ready for a recorded60-second RTC cycle on this image; artifacts under
current-image-rtc/. Sleep/desktop reliability remains unproven.

Current-image RTC result: recovery pass, duration fail. Boot4ff2d79a uses
input0.1.0-3 and the GNOME desktop. Kernel suspend15:16:48–15:16:53,
before15:17:48 alarm; IPCC client3 signal0 modem wake. User confirms normal
touch, pen and rotation. Shell/modem PIDs unchanged, five services active,
Wi-Fi/cellular connected, no failed units. Longest device resume callback:
ath11k_pci early resume1.21s. Frame delivery events appear in the trace.
Alarm cleared and recorder finished. No persistent change. This differs from
previous ADSP wakes and does not resolve sustained sleep or the earlier
intermittent desktop freeze. Evidence: current-image-rtc/assessment.json and
raw trace under device/. No long-sleep or drain claim is justified.

Wake-source correction (15:23 UTC): client3 is ADSP/LPASS, not modem;
client2 is modem. Confirmed against live device-tree interrupts-extended
and qcom-ipcc.h. Earlier prose labeling client3 modem/client2 ADSP is wrong;
raw IRQ IDs remain valid. Do not use those old subsystem labels for policy.

### ADSP channel capture and unplugged comparison (November 12, 15:26 UTC)

Repeated early wake with IPCC client3 (ADSP). First received ADSP data after
syscore_resume is16 bytes on PMIC_RTR_ADSP_APPS, followed by24-byte
property request/reply traffic. The charger debug logger was active before
suspend, but its reply is not the first post-resume message. Exact PMIC
notification payload was not captured; charger/USB involvement is a hypothesis.
No driver unbind or wake masking was performed. Captures: adsp-channel-trace/.

User ready for unplugged comparison. duo2-adsp-unplugged-trace.service armed
at15:26:30; waits up to10 minutes for20 consecutive seconds without external
power, then records one60-second RTC cycle and10 seconds after recovery.
User instructed unplug, leave open/untouched3 minutes, reconnect. Raw results
will be under /var/lib/surface-duo2/adsp-unplugged-trace-20261112.
Current result pending; no sustained-sleep claim yet.

Unplugged comparison follow-up20:13 UTC: wait expired without observing
20 seconds external-power offline. No suspend attempted or alarm armed;
no comparison result. Diagnostic failed-unit state cleared after recording.
User requested Bluetooth next; live address provisioning restored adapter
and discovery (see docs/phase14-bluetooth.md). Sleep issue remains open.

November12 20:27 follow-up: user initially reported unresponsive after sleep,
then confirmed recovery without any service restart or reboot by the agent.
Kernel logs deep entry20:18:55 and exit20:25:41 with SLPI client4 wake.
These are journal wall times; chronyd also reported a forward time adjustment.
Rust touch emitted contacts on both receivers after resume, GNOME DBus answered,
and Bluetooth Adapter1.Powered remained true. No new HCI/GMU timeout in the
captured sleep interval. Exact duration/cause of perceived delay unresolved.
Do not call this a fixed wake issue. Evidence: bluetooth-enabled-freeze/.

November13 recurrence: user reports touch unresponsive after sleep, then
confirms spontaneous recovery. Both touch receivers recorded contacts and
GNOME DBus answered while investigated. No restart/reboot or recovery change
made. New clue: broker PID8352 disconnected several peers for receive-resource
exhaustion12:20:07–28, with GNOME DeviceNotTaken warnings at resume. These
are correlated observations, not an established cause. Bluetooth remains
powered; paired headphones disconnected (power/readiness not yet known).
Evidence: artifacts/wake-failure-20261113/.

PID8352 identified as at-spi-dbus-bus.service (accessibility bus), not the
main user session bus. Its journal explicitly reports bytes quota exceeded.
Preserve that distinction when investigating the wake delay.

November13 connected-headphone RTC trial: user confirms post-wake audio
but touch delayed/frozen again. Both input services active; GNOME DBus
responds. Prior accessibility-bus quota errors were12:20 (not new errors in
this12:25 cycle). The bus retained ~271MB. Restarted only user
at-spi-dbus-bus.service12:26:58 as a scoped recovery diagnostic; new process
uses~13MB, GNOME PID8279 unchanged, input and Bluetooth services active.
Physical recovery result pending. Do not infer causation from retained memory
or old quota logs alone. Evidence: bluetooth-20261113/connected-sleep/.

User confirms touch responds after the accessibility-only restart. This is
one positive scoped recovery observation with GNOME/input/Bluetooth unchanged,
not proof of causation. Do not deploy periodic accessibility restarts as a
permanent workaround without testing.

Follow-up configuration/log capture: at-spi2-core2.60.7-1, dbus-broker37-8;
accessibility configuration already has very large queue/message limits.
Do not simply raise quotas. GPU GMU HFI bandwidth-vote timeouts also logged
12:27:09 and12:27:22 after the accessibility restart. Thus GPU instability
remains an independent lead; the restart observation does not isolate cause.
Evidence: connected-sleep/accessibility-config.log.

### November 13: resumed reliability investigation after brightness deployment

User reports intermittent touch failure after fresh boot and sleep. On current
boot356a0387… both touch and pen currently work. Captured healthy startup and one
60-second RTC sleep: deep13:25:48–13:26:50, helper complete13:26:52, Rust touch
started13:26:53 and pen13:26:54. User reports both respond immediately. No new
GNOME DeviceNotTaken, accessibility quota or GPU HFI timeout in this interval.
One initial D6 zero header on rebind recovered. This is a passing baseline, not
a fix or proof that the intermittent issue is resolved.
Evdev diagnostic removed old node handles but failed to reopen new nodes during
this capture. Added explicit open-error logging and pen-name support before a
second trial. Do not infer missing pipeline output from this incomplete reader.
Evidence: artifacts/input-reliability-20261113/. No production policy changes.

Second controlled trial (90-second alarm): user felt about one second of delay
then recovery. Input services restarted; the expanded recorder reopened both
touch nodes and pen, with no open errors, and captured touch down/up on both
panels. No pen frames during the recorded window. Shell PID remained unchanged.
The shell responsiveness probe timed out once (4.017s wall elapsed including
timeout/process overhead) and later took1.196s and1.645s. GPU GMU bandwidth-vote
ack timed out13:33:15, about15 seconds after resume. No new accessibility quota
error. This supports investigating compositor/GPU stalls, not attributing the
entire delay to D6 startup; temporal correlation does not establish sole cause.
Evidence: artifacts/input-reliability-20261113/cycle-02/. No production changes.
Next useful diagnostic: capture GNOME thread wait states/stacks during the slow
response interval alongside input and frame events. Avoid blind input/accessibility
restarts, which would obscure the failing layer.

Third controlled trial (90-second alarm), with read-only GNOME thread stacks:
deep13:37:48–13:39:19 UTC; helper complete13:39:21. Shell PID2808 unchanged.
All72 DBus probes succeeded, maximum0.460s including launcher overhead.
297 thread samples had no read errors; KMS samples show panel-disable/enable
and DSI-reset sleeps around the transition, without a prolonged probe stall.
No new GPU acknowledgement timeout reproduced. All three input nodes reopened
without errors, but no touch or pen events were captured. User confirms touch and pen respond immediately on both screens. This physical
confirmation is separate from instrumented input validation: no input events
were captured in this window. The intermittent failure remains unresolved.
No failed units at completion; RTC cleared and resume state removed. No
production changes. Evidence: artifacts/input-reliability-20261113/cycle-03/.

Follow-up diagnostic preparation: record-resume now optionally enables six
MSM GPU frequency, power and submit/retire tracepoints in its private instance,
and saves per-CPU overrun/drop counters. Shell stack samples also carry realtime
for journal correlation. Five-second on-device preflight passed: all six events
available, no buffer overruns or drops. Idle preflight did not exercise GPU work.
Trial04 is staged but not started, awaiting physical readiness. No GPU governor,
frequency, input service or production sleep policy changed.

Trial04 completed with GPU tracing: user reports a brief delay then normal
response (duration unspecified). Deep13:47:34–13:49:05 UTC; pen started13:49:08,
touch13:49:09 including configured2000ms arming. All73 shell probes succeeded,
maximum0.598s. All478 traced GPU flushes matched retire events, longest8.927ms;
no GMU acknowledgement timeout, no trace overruns/drops. Thus this short delay
was not accompanied by the earlier graphics timeout. Startup readiness remains
a possible explanation, not proven without a precisely timed physical symptom.
Evdev reopened all three nodes with no errors, but captured only one touch
stream and no pen frames; physical confirmation remains separate. No failed
units, RTC cleared, resume state removed. No production changes. Preserve the
conservative arming delay pending targeted evidence: earlier shortening trials
were unreliable. Evidence: artifacts/input-reliability-20261113/cycle-04/.

November14 follow-up: same boot356a0387… and input worker PIDs12345/12347
survived overnight. Recent progress counters show both touch receivers active,
without contact timeouts. Kernel history shows recurring GMU frequency-vote
ack timeouts well after the last recorded system suspend (Nov13 13:49:05),
including Nov14 11:01:47. Therefore investigate normal GPU runtime transitions
as well as system resume. This does not by itself establish the freeze cause.
GPU debugfs idle_clamp is already N; no GPU settings changed.

Added bounded watch-gpu-stall.py to retain pre-timeout GNOME thread stacks and
GPU trace during ordinary use. Five-second normal-expiry and explicit SIGTERM
preflights passed on device and removed their trace instances. Trigger-path
acceptance awaits a real timeout. Transient duo2-gpu-stall-watch-20261114.service
is active for at most3600 boot-clock seconds (systemd limit3700), nice10 and
128MB memory limit. It exits ten seconds after its first GPU timeout; no input
or desktop restart, sleep or boot changes. Remote evidence directory:
/var/lib/surface-duo2/input-reliability-20261114/watch-01. Retrieve and inspect
status/overrun counters on follow-up; do not assume a timeout was captured.

November14 12:41 recurrence: user reports frozen after waking, then spontaneous
recovery before any service/input/desktop restart. SSH stayed available; same
GNOME2808 and input worker PIDs12345/12347. Touch counters increased on both
receivers12:40:13–28 and later on one receiver through12:41:13; no pen frames.
No kernel suspend/resume or GMU timeout in12:30–12:42 journal window. Thus this
occurrence differs from a deep-suspend D6 restart or the observed GPU timeout.
Stopped the diagnostic watcher only, preserving its complete trace:2344 flushes
matched2344 retire events, maximum13.257ms, zero buffer overruns. No GPU trigger.
Manual shell-stack capture12:41:41 onward shows KMS/input threads polling and
main thread polling/runnable, without a sampled blocked GPU ioctl. These samples
may overlap recovery; they do not establish GNOME's state throughout the freeze.
Clutter ENTER/LEAVE propagation warning12:41:14 is correlated, not proven causal.
Asked user what was visible and how they woke it to distinguish lock-screen
handling from desktop/display failure. Production settings unchanged.
Evidence: artifacts/input-reliability-20261114/frozen-1241/.
The watcher originally discarded rolling stacks on non-trigger stop; fixed to
save them on manual stop/expiry too. That fix cannot recover the earlier history.

User clarification: frozen screen was the lock screen after pressing Volume
Down. GNOME's input-blocking fade/user-active-watch path is a hypothesis to
investigate, not a confirmed cause. Added bounded read-only record-lockscreen.sh
for Mutter idle time, ScreenSaver active state, virtual touch counts and explicit
power/volume key events (no text keys or coordinates). It does not lock, blank,
suspend, grab input or change settings. Next physical reproduction should use
Volume Down wake and check whether idle time resets with touch/key release.

Volume Down lock-screen trial01 recording finished normally: opened both touch
nodes, pen and hardware button nodes; no key/touch events, open errors or
ScreenSaver active=true transition captured. Both production input services
remain active. Physical response pending; this is not a passing reproduction.
Evidence: artifacts/input-reliability-20261114/lock-trial-01/.

Lock-screen trial02: user confirms immediate swipe response on both screens.
Power press/release and Volume Down press/release captured, with idle timer
reset after activity. Crucial distinction: Power caused actual deep suspend
12:51:29–12:51:43; helper completed12:51:45. The earlier12:41 freeze had no
recent deep suspend, so this is a healthy full-suspend wake baseline, not an
exact reproduction of display-only wake. No production changes. Next targeted
reproduction should blank/lock the screen without invoking system suspend.
Captured touch output covers one node; physical both-panel report is separate.
Evidence: artifacts/input-reliability-20261114/lock-trial-02/.

November14 ~12:57: user reports double-tap wake followed by a couple of seconds
frozen, then spontaneous recovery. Recent five-minute logs contain no system
suspend, input restart or GPU HFI timeout. Input PIDs43181/43182 are unchanged
since12:51 resume. Touch timeout counter[1,0] was already present12:53:52, so
cannot attribute this incident to a new timeout. Clutter ENTER/LEAVE propagation
warning12:57:11 again correlated only. No live evdev/idle-state recorder was
running during this recurrence; no exact-layer conclusion. This shows the
reported display-only wake symptom is not specific to Volume Down. No recovery
action or production changes. Evidence: input-reliability-20261114/double-tap/.

Next display-only test prepared (not started): lock through ScreenSaver.Lock,
set Mutter DisplayConfig.PowerSaveMode=3, retain idle/lock/key/touch capture,
restore display-on after75 seconds or exit. Planned transient sleep inhibitor
prevents an unrelated system suspend during this bounded test. Record suspend
success counter before/after. Added read-only PowerSaveMode probes to recorder.
Await user readiness before locking/blanking. No persistent configuration change.
Local runner: artifacts/input-reliability-20261114/display-only/run.sh.

Display-only trial01 reproduced the freeze. Locked/blanked via GNOME13:01:11;
user double-tapped and reported still frozen. Suspend-success counter stayed5:
no system suspend. Touch evdev captured52 balanced contacts on event9 and40 on
event8, without needing reader restart. Eight ScreenSaver.GetActive probes
failed13:01:57–13:02:49 (about4s elapsed each including timeout/launcher cleanup).
Mutter idle-time and display-property probes still replied slowly. Initial
20-second kernel-stack capture showed main thread runnable, KMS/input polling.
GNOME logged Unexpected non-NULL onscreen_native->next_frame13:01:09, before
explicit blank; no contemporary GMU timeout or accessibility quota error found.
Fallback display-on did not immediately clear the probe failures.

Downloaded/extracted Fedora gdb-headless and required libraries into the private
artifact directory, without installing RPMs or changing deployment. Brief gdb
attach/backtrace/detach later found main thread in normal main-loop ppoll;
Python helper path warnings limit that snapshot. At13:05:29 ScreenSaver query
succeeded again. No service/desktop restart, but debugger briefly paused GNOME:
do not claim recovery was entirely intervention-free or caused by the debugger.
Physical recovery confirmation pending. The timed sleep inhibitor and recorder
ended; display-on cleanup completed. Evidence: input-reliability-20261114/display-only-01/.

User confirms lock-screen swipes respond again after trial01. No service
restart was performed; debugger attachment occurred before confirmation, so
its possible timing effect remains a limitation. Display-only stall reproduced
and evidence retained; cause and permanent fix remain unresolved.

Display-only trial02 with automatic backtrace: user reports immediate response
on both screens. New GNOME PID68529 (session changed before this turn). One
ScreenSaver query timed out13:59:48, triggering GDB at13:59:52 UTC; snapshot found normal main-loop ppoll, not the busy
state. Correct GDB data-directory removed prior Python-helper warnings;
return0 and TracerPid0 verified after detach. Touch evdev recorded balanced
contacts on both nodes. Suspend count6 unchanged. No production changes.
Manual stop ended the trial before its natural completion and did not produce
the runner's after-counter file; independently verified display-on, count6,
input workers active, no recorder processes, and transient unit inactive.
Evidence: input-reliability-20261114/display-only-02/. A query timeout alone
does not imply a perceived freeze. Four-second probe timeout/cleanup delay can
miss short stalls before debugger attachment; busy userspace path unresolved.

Prepared continuous userspace sampling for next display-only trial03. Extracted
Fedora perf into private debugger directory (no RPM installation). Five-second
idle GNOME test ran but had no CPU samples; disposable Python workload produced
152 samples with decoded userspace call chains, validating recording/unwinding.
Planned trial uses49Hz cpu-clock:u, dwarf8192,120s, bounded output, GNOME PID only.
It keeps the idle/lock/display and evdev recorder, with automatic GDB disabled:
no debugger-stop timing perturbation. Existing display-on fallback retained.
Runner syntax checked and staged; not started, pending physical readiness.
Evidence: perf-workload-preflight.txt and display-only/run-03.sh under
artifacts/input-reliability-20261114/.

Display-only trial03 reproduced user-visible freeze with continuous perf,
without debugger attachment. Suspend count6 unchanged;3666 userspace CPU samples,
zero lost. Repeated ScreenSaver query timeouts while both touch streams reached
evdev. Queries later recovered; physical recovery confirmation pending.
Profile provides first concrete busy-path lead: AT-SPI bridge emit_event appears
in48.12% of sampled call chains, actor add31.21%, actor destroy24.90%, with
substantial libdbus serialization and st_button_set_label activity. Inclusive
percentages overlap and are not additive. Likely UI rebuild/accessibility work;
initiating JS code and causal fix not yet established. Keyboard construction
is a candidate to investigate, not a confirmed culprit. Do not disable
accessibility or deploy periodic service restarts based solely on this profile.
Normal timed cleanup completed; display-on fallback ran; no production changes.
Evidence and raw30MB perf.data: input-reliability-20261114/display-only-03/.

User confirms swipes respond again after trial03. No input/desktop restart
or debugger attachment was used in this trial.

Follow-up: native perf stacks cannot identify the JS initiator. Source review
shows OSK _updateLayout builds/replaces actors, but this is still a hypothesis.
Running /org/gnome/Sysprof3/Profiler is Mutter compositor tracing; GJS startup
profiling would need environment/FD setup at session start. Prepared narrower
one-shot breakpoint at st_button_set_label with gjs_dumpstack, to capture the
native UI hot-path's JavaScript caller after blank. Source-defined GJS debug
function prints stacks to Shell stderr/journal. Both symbols resolved on the
Duo and preflight debugger detached. Actual breakpoint/call not yet exercised.
Runner04 and capture-ui-caller.sh staged; awaiting readiness. This diagnostic
briefly pauses GNOME and executes its stack printer, so timing may be affected.
85-second timeout, one hit, no persistent breakpoint or production config change.

Caller trial06: user confirmed freeze then recovery. Debugger hit and detached
(TracerPid0), and gjs_dumpstack captured clickGesture->_showPrompt->
_ensureAuthPrompt->_updateAuthBlocked->AuthPrompt.setAuthBlocked->
ParentalControlsShield construction. Installed authPrompt.js extracted from
libshell ELF resource verifies that stack; the shield is constructed lazily on
first setAuthBlocked even if not displayed. This identifies one UI creation,
not the bulk CPU cost or a confirmed cause. No authentication policy changed.
Trials04/05 stopped before blank because Lock reply timed out; GetActive later
reported already locked. Trial06 verified locked state and skipped redundant
Lock. Suspend counter6 unchanged; normal cleanup complete. Evidence includes
display-only-06-caller/shell.log and authPrompt.js.

Next runner07 targets clutter_actor_destroy_all_children to identify the costly
teardown caller. It checks lock state, requests Lock only if inactive, and
verifies active state even if Lock's reply is delayed. Staged, syntax checked,
not run pending readiness. No event injection: live desktop currently unlocked.

2026-11-16: runner07 failed its immediate GetActive check after asynchronous
Lock; no display blank or caller capture occurred. Runner08 polls for locked
state after one Lock request. It completed normally, with user-visible freeze
and subsequent user-confirmed recovery. Suspend success3->3; debugger detached
with TracerPid0. Both virtual panels delivered balanced touch contacts. No
production change or input-service restart. Evidence remains under the original
input-reliability-20261114 directory, display-only-08 and display-only-08-caller.

Teardown breakpoint captured network.js1254 item.destroy(), called by
WirelessNetwork.destroy (970), _removeAccessPoint (1274), and the device's
access-point-removed handler (1108). Local network-shell-v3 overlay matches the
installed SHA256148b79c2307acf721c4f85012eda8ce67638afe725a4df7f046be931209957ce.
This identifies Wi-Fi menu teardown as one actor-destruction caller, but a
single breakpoint does not show that it dominates the earlier perf profile.
Do not treat ordinary AP removal as a proven bug or deploy a speculative fix.

Prepared runner09: same display-only recording without debugger, temporarily
turning Wi-Fi off20seconds before locking. Verified SSH route uses usb0 and
Wi-Fi initially enabled. Exit cleanup restores Wi-Fi and displays; independent
180second systemd timer restores Wi-Fi even if the runner is killed. Normal
sleep inhibitor and75second display-on fallback retained. Syntax checked and
staged; not started, pending physical readiness. This tests the Wi-Fi lead;
a single successful wake cannot establish a fix for an intermittent problem.

Trial09 completed 2026-11-16 11:08:55UTC; Wi-Fi restoration verified enabled.
User reports delay, but recording contains no touch/key events and no display-on
transition before automatic fallback11:08:17UTC. Rust touch report counters
also unchanged throughout; both input services remain active. No probe timed
out. Suspend3->3. This is inconclusive, not evidence excluding Wi-Fi: awaiting
clarification of physical gesture timing relative to cue/fallback. Initial
conversational inference that Wi-Fi-off reproduced the same stall was premature.
Saved display-only-09/assessment.json and raw recording. No production changes.

Trial09 clarification: user acted late after cue; do not classify as a valid
Wi-Fi-off reproduction. Repeated with runner10 (180second recording,
135second display fallback, independent240second Wi-Fi restore timer).
DISPLAY_OFF confirmed2026-11-16T12:16:37UTC, then cue sent. User reports phone
will not wake or respond to any input. Remote recovery attempt could not connect:
SSH timeout; host has no Duo USB network interface or Duo USB enumeration.
Therefore current failure cannot be attributed to GNOME from available evidence.
No remote display-on command reached the phone; trial10 logs still on device,
cleanup/Wi-Fi restoration unverified. Need physical recovery, then preserve
trial10 artifacts and previous-boot journal/pstore before another trial.

Trial10 recovery: user reports spontaneous wake; USB SSH returned, no reboot
required (uptime4h). Saved full journal in display-only-10-recovery/journal.log
and raw display-only-10 capture. Lid closed12:17:22.786UTC, opened12:17:23.407;
logind started suspend12:17:23.641, kernel deep entry12:17:26.647. Resume at
12:26:09.989, suspend count3->4. Fallback display-on delayed until12:27:33.
Both Rust workers active and Wi-Fi enabled on recovery. This is NOT a valid
display-only Wi-Fi comparison. Current logind uses default
LidSwitchIgnoreInhibited=yes, so --what=sleep did not block lid action.
Future display-only diagnostics MUST use --what=sleep:handle-lid-switch
for their entire bounded lifetime. Do not change normal production lid policy
just to isolate a diagnostic. User asked whether Duo was briefly closed or
remained open, to distinguish real lid operation from a false Hall transition.
Reopening preceded actual suspend entry, a possible missed-wake race; source
and wake-source evidence still needed before a production change.

User confirms brief physical closure/reopening during trial10; Hall transition
was real. Prepared runner11 with sleep:handle-lid-switch inhibition acquired
inside the runner, preventing accidental omission by the launcher. A bounded
preflight verified both inhibitors are registered, then released immediately.
Same180second recording and135second display-on fallback, Wi-Fi restoration
on exit plus independent240second timer. Both Rust services active; Wi-Fi
enabled; suspend counter4. Local/remote shell syntax checks pass. Staged only,
awaiting readiness; production lid policy unchanged.

Trial11: user confirmed immediate response to double-tap wake. Both virtual
panels recorded touch; full capture saved in display-only-11. Normal cleanup
completed (unit success/inactive), Wi-Fi enabled again, diagnostic inhibitor
released, suspend counter4->4. This is the first valid successful Wi-Fi-off
comparison in this series, not proof of causality for an intermittent stall.
Runner12 staged for matching Wi-Fi-on control, identical settling/recording/
fallback windows and internal sleep:handle-lid-switch guard. Syntax checked;
not started pending readiness. No production changes.

Trial12 (Wi-Fi on): user reports short delay, then response. Both panels have
balanced evdev contacts; no probe timeouts. Around wake, GetActive took up to
1.365s and DisplayConfig0.981s in the captured sample. This establishes a brief
responsiveness delay, not the prior long stall or its cause. Kernel logged an
unexpected GPU HFI response before blank; relevance unproven. One Wi-Fi-off/on
pair separated by substantial elapsed time is insufficient to establish Wi-Fi
causality. Do not disable Wi-Fi or patch network.js on this basis.
Normal completion20:57:20UTC, suspend4->4, Wi-Fi enabled, input services active,
diagnostic inhibitor released. Saved display-only-12 recording, journal, and
assessment. No production changes. Added explicit display-only inhibitor and
validity checks to tools/duo2-input/README.md.

Follow-up source review: installed at-spi2-core2.60.7, dbus-libs1.16.2. Saved
matching upstream tarball from
https://download.gnome.org/sources/at-spi2-core/2.60/at-spi2-core-2.60.7.tar.xz
under atspi-source. atk-adaptor/event.c signal_is_needed intentionally passes
cache-update events, including state/children changes, regardless of explicit
event subscriptions. Current registry reports no registered events; Shell still
emits these cache events. This is not sufficient evidence of a bridge bug.
Do not disable accessibility to avoid the observed cost.

Added record-a11y-events.sh: bounded, size-limited Shell-sender-only D-Bus
profile header capture, no event bodies or debugger. Ten-second on-device idle
preflight a11y-idle-01 completed with expected timeout124 and valid eight-field
headers; no input or session changes. Prepared runner13 pairing it with49Hz
CPU-clock DWARF perf sampling and the existing180second input/DBus recorder.
Wi-Fi stays enabled; both sleep and lid handling inhibited during trial only.
Normal135second display fallback retained. Local shell syntax checked and
staged, not run pending readiness. This measures event timing and CPU cost
together instead of relying on a single arbitrary UI breakpoint.

2026-11-19 cold boot after battery depletion: user reports right touch absent,
left works, still at GDM greeter. Both Rust services active from boot; both
controller report/contact counters increase, no reported timeouts or pen block.
Udev matrices correct for tiled output (left0.5x, right0.5x+0.5); current GDM
DisplayConfig one tiled monitor, transform3. Do not assume UID1000 session:
active Shell UID60578 gdm-greeter. Input event numbers changed across boot.
Boot journal and touch log preserved in input-reliability-20261119.
120second evdev capture empty despite overlapping daemon counters; diagnostic
inconsistency unresolved, not proof of absent output. User confirms right still
unresponsive. Restarted only duo2-rust-touch at12:58:18UTC; startup completed
12:58:20, both workers active. Awaiting physical right-panel recovery check.
Prior proposed wake trial13 remains staged, not run.

User confirms right-panel touch responds after the touch-only restart on
2026-11-19. Recovery successful without restarting pen, GDM, or the device.
This narrows recovery to reinitializing controller/touch state or recreating
virtual devices (both occur on restart); it does not distinguish those causes.
No permanent fix or automatic restart policy introduced. Assessment saved in
input-reliability-20261119/assessment.json. Retain cold-boot right-panel failure
as an open issue distinct from the display-only GNOME wake stall.

2026-11-23 continuation: USB SSH available, Linux booted and felix logged in;
both Rust input services active. Battery46% and charging, /var25GiB available,
Wi-Fi enabled, ScreenSaver.GetActive responds false. Pending runner13 remains
unrun; remote shell syntax and profiler availability checked. Awaiting user
confirmation that both panels work and readiness before blanking displays.
2026-11-20 fastboot recovery had explicitly reset active slot a from unbootable
 to bootable with retry count7; this did not implement permanent boot-success
marking. Keep slot-success handling as an unresolved separate reliability item.

2026-11-23 trial13: user was interrupted after waking and requested repeat;
physical responsiveness result inconclusive. Unit completed successfully,
suspend0->0, accessibility monitor expected timeout124. Preserve artifacts on
device; do not count as pass/fail. Started identical fresh runner14 on request,
using separate artifact paths and same bounded sleep/lid inhibitors.

Trial14 user report: brief freeze, touch recovered, but cannot unlock. Collected
recording, AT-SPI headers and perf.data locally; unit completed successfully,
suspend0->0. On later inspection found Rust touch had exited at12:45:09UTC with
"Contact escaped its independent receiver surface", before trials13/14 began.
Rollback stopped Rust pen, disabled Rust target and restored original target.
Thus13/14 are fallback-input recordings, NOT Rust validation. Initial preflight
had seen Rust active, but failure occurred before recording launch. Future
runners must verify active input stack at launch and completion, and monitor
service changes. Failure journal saved input-reliability-20261123/rust-failure.log.
Current session2 remains active/locked; Shell GetActive responds. No unlockDialog
or gdm-password error found in collected journal. Asked user which unlock stage
fails; no session restart or authentication change performed. Source throw is
in touch-trial.rs independent receiver geometry validation; root cause pending.

Unlock clarification: prompt appeared undersized, as if lock dismissal animation
had not completed, and accepted no input. Relocking recovered normal behavior.
No evidence establishes a causal link to the earlier Rust crash.

Implemented defensive receiver-surface recovery in touch-trial.rs and
linux_touch.rs: wrong-panel snapshots emit releases only on the owning panel,
reset that independent engine and log active/inactive wrong-panel counts.
Other engine state is retained. Original offending frame unavailable; the
coordinate trigger remains unknown. No automatic whole-stack restart added.
Regression covers active and inactive wrong-panel records, release of held
slots, no opposite-panel press, and successful next contact for both receivers.
Host14 core+4 daemon tests passed;14 core tests passed on Duo ARM64. Private
surface-duo2-rust-input0.1.0-5.fc44 RPM/SRPM built, staged source tests passed.
Artifacts: input-reliability-20261123/receiver-recovery. Candidate SHA256
91afed9d6ce577e4805122590966342b6a18a6ab8576a81d663f8a0fd501b44d.
Candidate and bounded trial/restore scripts staged under
/usr/local/libexec/duo2-rust-input-receiver-recovery; not activated. Original
services and boot dependency remain selected. Trial uses runtime-only unit
 override,120second capture and independent180second fallback restoration.
Awaiting physical readiness before switching input ownership.

2026-11-25 recurrence after battery depletion: fastboot reports current slot a,
unbootable=yes, successful=no, retry-count=0. Reset with set_active a;
verified unbootable=no and retry-count=7, then fastboot reboot acknowledged.
USB SSH did not return on two bounded probes. Permanent success marking remains
unimplemented; must identify actual Duo2 boot metadata backend before writing
it (do not assume standard misc layout versus Qualcomm GPT attributes).
This confirms exhausted retry state, not why battery depletion exhausts attempts.
Follow-up: second SSH probe succeeded; Linux recovered. Earlier statement that
both probes failed was premature. Read-only GPT snapshot and misc prefix saved
under artifacts/boot-success-20261125. boot_a flags48,49,50,52,53 (active,
6 retries, success bit54 absent); boot_b49,52,53. misc standard boot-control
area2048 is zero. Qualcomm's published partition schema identifies bit54 as
successful; Android Qualcomm bootctrl uses GPT attribute updates. Need verify
Duo2-specific update scope/backend before implementing persistent marking.
No raw GPT or misc writes performed. User should confirm normal desktop boot
before marking this boot successful.

### Nov 25: rotation recovery and stock boot-control evidence

After the slot retry reset and normal Linux boot, autorotation failed. GNOME
orientation-lock was false, SLPI and sensor proxy were active, and proxy
reported an accelerometer. Restarted only iio-sensor-proxy; discovery initially
reported no accelerometer, then returned true and right-up. User confirmed the
display rotates again. The underlying intermittent failure remains unknown.

Located the stock Duo 2 OTA vendor image already extracted under
artifacts/input-android-roundtrip-20261018/stock-logical-images. Extracted its
boot HAL and libboot_control_qti.so read-only to artifacts/boot-success-20261125.
The stock library contains both Qualcomm GPT and misc paths and references
ro.vendor.bootctrl.enable. Its compiled partition-name table includes many
firmware partitions, so writing only boot_a based on a generic example is not
yet justified. Determine actual stock backend selection and exact compiled
update behavior, establish reliable current-slot identification, and verify
primary and backup GPT handling before any write. No boot metadata was written
in this investigation; the retry reset is still not a persistent fix.

Further stock-binary analysis: the HAL delegates to libboot_control_qti.so
(SHA256 99750d42b11fb0c84b09f167d11cb36e7a0b53d0f4e096ed460648bd7cffa48a).
Disassembly of initialization at 0xc0b8–0xc150 selects the alternate misc
path for ro.build.product msmnile_gvmq/msmnile_gvmgh or
ro.vendor.bootctrl.enable=true; otherwise the mark-success path at 0xc488
calls the GPT updater. Stock system build.prop says ro.build.product is
ssi_arm64_qcom; vendor build.prop/default.prop contain no bootctrl property.
Other property sources still need checking before treating that as conclusive.
The binary's 72-byte-stride partition table at .rodata 0x8841 lists xbl,
xbl_config, sbl1, rpm, tz, aboot, abl, hyp, lksecapp, keymaster, cmnlib,
cmnlib32, cmnlib64, pmic, apdp, devcfg, hosd, keystore, msadp, mdtp,
mdtpsecapp, dsp, aop, qupfw, vbmeta, dtbo, imagefv, ImageFv, multiimgoem,
multiimgqti, vm-bootsys, shrm, cpucp, boot, system, vendor, odm, modem and
bluetooth. The saved GPT shows listed sde A partitions already have successful
bit 54 except boot_a; nonlisted vendor_boot, uefisecapp, sfsecapp and
featenabler do not. This is useful corroboration, not proof of current slot
or authorization to guess it. Determine startup slot independently and check
all relevant disks and primary/backup tables before implementing writes.

### Nov 30: slot A recovery and success marker

Battery depletion led back to fastboot with slot A unbootable, unsuccessful,
and retry count zero. Other USB Android devices were connected; all fastboot
commands explicitly used the Duo serial. `set_active a` restored retries to
seven and a normal reboot returned Linux. Battery rose from 5% charging to 20%.

Read-only inventory and the stock Duo 2 `libboot_control_qti.so` GPT path show
that the success operation sets bit 54 in both GPT copies for its compiled
A/B list. All other present listed slot-A entries already had that bit; boot_a
was the sole exception. GPT active slot A and UFS boot LUN 1 agree with the
fastboot state immediately before boot. The kernel command line still does not
provide an authoritative slot suffix. Implemented a slot-A-only guarded marker
in `tools/duo2-boot-success`, validating both GPT CRCs and matching entries,
active slot/LUN, and every other present stock-listed pair before writing.
A disposable 4 KiB GPT test and refusal tests passed. `--check` passed on the
phone. Saved full leading/trailing GPT sectors and inventory to
`artifacts/boot-success-20261130` before changing anything.

The installed systemd oneshot successfully set boot_a bit54; full primary and
backup GPT readback passed, and an idempotent second invocation passed. Enabled
`duo2-boot-success.timer` for subsequent graphical boots; `/etc` and `/usr/local`
are mutable, and no new image was installed. Slot B remained unchanged. Byte
comparison also revealed util-linux normalized the protective MBR CHS start
and protective size from 0xffffffff to the actual 577535 sectors; this was not
intended as a separate change. No restoration was attempted; the original full
sectors remain in the evidence directory. Hardware bootloader fastboot reporting
of `slot-successful:a` has not yet been checked after this write, and no reboot
was performed. Do not call the bootloader-level fix verified until that check.

### Nov 30: private image and rescue follow-up

Packaged the guarded slot-A marker in the package repository and integrated it
into private image stages, without changing the live trial unit. A fresh base
resolved GNOME 50.6; Fedora-signed Shell/Shell-common 50.5 archive RPMs were
used to match the tested shell overlay, and the local Duo runtime RPM transaction
resolved with dependency checks. The private source-built OCI and UKI
independently reproduced their root digest. A stopped builder was provisioned
and its partition export passed ext4, first-boot, SELinux-label and all 1,325
sensor-file comparisons, plus sparse-to-raw comparison. The isolated QEMU copy
booted that root with a QEMU UKI, longer device timeout and hardware-specific
boot marker masked; SSH, enforcing SELinux, vfat /boot, expected digest and no
failed units passed. No phone installation or reboot was performed.

Detected a PAX long-path bug in the November 26 state mapper: eleven private
seed paths landed outside deployment state. The old bundle and its derived
smoke export were marked superseded. Mapper now drops PAX path overrides and
has a long-path regression test; the new export additionally compares every
sensor file. Current source-built bundle is private under
`artifacts/duo2-image-batch-20261130/source-bundle`.

Rescue compatibility was reproduced in a disposable VM: adding version fields
alone passes parsing but causes bootc to attempt an incompatible legacy entry
migration. Two standalone EFI/Linux UKIs were recognized by bootctl while
bootc status passed; one was the existing recovery UKI, the other rebuilt
from the exact legacy rescue payload and RAM-only arguments. Neither UKI was
boot-tested on hardware and upgrade/garbage-collection preservation was not
tested. Live phone ESP had only 47,636,480 bytes free, less than one rescue
UKI, so no live migration or removal was attempted.

The all-in-one private release command subsequently ran through OCI build,
independent digest verification, isolated fs-verity VM installation, corrected
private-state provisioning, 1,325-file seed and first-boot audits, sparse
round-trip and checksums. Its root digest matched the separately VM-booted
source build; the end-to-end filesystem copy itself was not booted. No phone
write or reboot occurred during this batch. Source RPM and private artifacts
are under `artifacts/duo2-image-batch-20261130`.

### Nov 30: read-only follow-up and offline candidates

The connected Duo was inspected without changing its services or boot state.
The live `/etc` boot-success timer is enabled and active, and its existing
helper's `--check` reported `slot a is already successful`; that remains a
Linux-side GPT observation, not a fastboot confirmation. SLPI and sensor
proxy were active. The proxy reported accelerometer and ambient-light presence
and a 16.3075 lux sample; its process had accumulated about ten seconds of CPU
over 3h35m. The original input target was active and Rust target inactive.
Battery was at 86% and USB charging. These are observations at one instant,
not proof of sustained sensor/input reliability.

Correction to earlier task-list wording: ALS is not simply missing. The
Phase 12 physical cover/uncover test already validated `ambient_light_oc` and
GNOME adjustment of both backlights on pmOS. The Pocketblue package has the
same endpoint configuration and the current proxy reports a lux value;
physical response and automatic-brightness behavior on this image remain
separate checks.

The same boot's kernel log contained three GMU HFI bandwidth-vote timeouts,
paired in each case with an unexpected response carrying the same logged
sequence number. The locally retained `a6xx_hfi.c` times out waiting for the
message queue interrupt and logs responses whose sequence does not match the
current request; a late reply is a plausible interpretation, not proof of the
firmware's cause or of a link to a GNOME freeze. No GPU, display, clock, or
session setting was changed. Raw read-only evidence is in
`artifacts/duo2-offline-work-20261130/live-readonly-reliability.log`.

An offline libssc wait candidate in `tools/duo2-sensors` avoids the known idle
spin by sleeping briefly on its condition only when no GLib work was dispatched.
The original used 0.248 CPU seconds in a 250 ms synthetic wait and failed the
idle-CPU assertion; the patched source passed that test and a cross-thread
completion test. It deliberately does not provide an overall timeout or
cancellation and has not been packaged, installed or exercised with SSC.

Boot-success package 0.1-3 strengthens checks of GPT geometry, both header
bodies, disk identity and every partition-entry byte after sfdisk returns. A
sparse replay using the captured Duo GPT and nine isolated tests passed. The
replay confirmed sfdisk still changes the protective MBR. The new candidate
has not been installed on the device, does not solve MBR normalization or
concurrent non-cooperating GPT writes, and does not establish firmware-level
slot success. Binary and source RPMs are in
`artifacts/duo2-offline-work-20261130`; the original live 0.1-1-style local
helper is unchanged.

### Nov 30: Bluetooth runtime recovery, guarded candidate

The current Duo's Bluetooth daemon was active, `hci0` existed and rfkill was
unblocked, but BlueZ listed no adapter. The management configuration reported
a Qualcomm controller missing its public address. A private, read-only,
`noload` mount in a temporary mount namespace confirmed the known factory
record's 9-byte header; no device address was printed or saved. Its six bytes
are in wire order: the reversed display-order prefix matched Microsoft in the
local OUI database, while the forward interpretation was not public unicast.
Inspection of the stock `libbtnv.so` and QTI Bluetooth HAL corroborated that the
record bytes are copied into the vendor's internal address buffer.

The staged helper's read-only controller/record checks passed. Its runtime
management command then supplied the address for this unconfigured controller.
BlueZ listed it, `Powered=true`, and its address matched the factory record;
the boolean check did not save the address. A repeated check made no change.
No discovery, pairing, audio test, reboot, persist write, permanent unit or
package installation was performed. This is runtime recovery only.

An opt-in udev/systemd/package candidate and six management/record tests are in
`tools/duo2-bluetooth` and `pocketblue-packages/surface-duo2/bluetooth`. The
service is staged, not installed or enabled. It mounts persist read-only in a
private namespace and never places the identifier in command-line arguments or
logs. Its event ordering, retry behavior, SELinux permissions, reboot and
rebind handling remain to be tested before deployment. Candidate RPM, SRPM,
container build log and sanitized evidence are in
`artifacts/duo2-offline-work-20261130`.

The staged Rust receiver-recovery core was also rerun as an ARM64 unit binary
without starting either daemon; all 14 tests passed. This is not a physical
input trial and does not identify the original escaped contact.

The same read-only inventory found relevant camera, NFC and GNSS kernel options
available as modules, but no `/dev/video*`, `/dev/media*`, `/dev/nfc*`, or
`/dev/gnss*` nodes at the time. This does not prove that hardware is absent or
that every possible interface is missing; those subsystems still need device
and driver investigation. `/sys/power/mem_sleep` selected deep, which alone
does not prove that sleep is entered or retained. No failed systemd units were
reported. Receiver mixer controls were present and its DAC was off; the DT
routes Receiver and left speaker from WSA_SPK1, so an isolated earpiece UCM
route needs careful exclusive routing and a physical low-volume test, not an
untested change to the live mixer.
