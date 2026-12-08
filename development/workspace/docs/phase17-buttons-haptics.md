# Phase 17 — Buttons and haptics

## Result

Phase 17 is complete on kernel build `#149`. Power, Volume Up, and Volume Down
report through the Linux input subsystem; either volume key can wake the Duo 2
from real deep suspend; and the PM8350B actuator provides standard
`EV_FF`/`FF_RUMBLE` feedback. A final RTC-woken deep-suspend cycle returned on
the same boot and haptics remained operational afterward.

The validated boot payload is:

* systemd-boot entry: `pmos-phase17-haptics.conf`;
* Image SHA-256:
  `d01bb5fa71523cb583569de8d31cb28ffe42575f33e4b1f507c158491b5b5990`;
* DTB SHA-256:
  `7acd67b0855a24d2e892d763b7bd71923cce59b08eace7fd3dc75bfb7a55a8c4`.

The preceding `pmos-phase17-buttons.conf` entry remains installed as a
rollback option.

## Button routing

The stock Android DTBO established the hardware routing:

| Control | Hardware input | Linux device | Key code |
| --- | --- | --- | --- |
| Power | PMK8350 PON power key | `pmic_pwrkey` | `KEY_POWER` (116) |
| Volume Down | PMK8350 PON RESIN | `pmic_resin` | `KEY_VOLUMEDOWN` (114) |
| Volume Up | PM8350 GPIO6, active low, 1.8 V | `gpio-keys` | `KEY_VOLUMEUP` (115) |

The board DTS now enables RESIN as a wake source and adds a pulled-up PM8350
GPIO6 input with `gpio-keys` and `wakeup-source`. Physical input capture
confirmed a clean press and release pair from every key.

With both RTC wake sources disabled, separate real `deep` tests resumed from
Volume Down and Volume Up. The unchanged boot ID and explicit suspend-entry,
suspend-exit, and return markers rule out a reboot or timer wake.

## Haptics implementation

PM8350B contains Qualcomm's high-voltage LRA controller. Mainline did not have
a driver for this generation, while Microsoft's Android kernel driver includes
Android-specific battery-charger, PBS, tracing, pattern, and SoundWire paths.
Importing it wholesale would therefore add interfaces that do not exist in
mainline and are unnecessary for ordinary vibration.

The new `qcom-hv-haptics` driver implements the small mainline input interface
needed by postmarketOS:

* exposes `FF_RUMBLE` through a memless input device;
* uses the PMIC direct-play amplitude and play controls;
* preserves the firmware-programmed LRA waveform and calibration state;
* caps VMAX at the stock DT value of 3050 mV;
* clears the play bit and amplitude on stop, input close, and suspend;
* does not implement pattern RAM, calibration controls, or SoundWire audio
  haptics.

The user physically confirmed three separate quarter-strength pulses. A
subsequent deep-suspend/RTC-wake cycle returned successfully, and a post-resume
pulse completed without a kernel error. The reusable bring-up utility is
`tools/ff-rumble.c`.

## Evidence

The combined input, wake, haptics, suspend, payload-hash, and health evidence
is archived in `artifacts/phase17-buttons-haptics-build149.txt`.
