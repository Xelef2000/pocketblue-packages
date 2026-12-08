# Experimental ADSP wake policy

Installing this separate package is the opt-in. It is not a dependency of the
base device/input package or enabled in the current image recipe. Build it into
an explicitly selected candidate and reboot before testing. No install scripts
restart services or suspend the device.

During systemd-suspend preparation it saves ADSP's exact wake permission and
disables it. ExecStopPost restores it on resume or preparation failure. ADSP
is never stopped; modem, SLPI, battery wake and power-button policy are untouched.
Only system suspend is covered, not hibernation/hybrid sleep. Wake events that
depend on ADSP may no longer wake the device during this experiment.

Validated runtime prototype: pb3 kernel, Oct 1 manual-power wake after 167 seconds
and Oct 10 after 331 seconds, with touch recovery. Oct 10 OSK and autorotation
also passed. Another 717-second cycle had a left-touch/lock-screen failure;
input reliability remains unresolved. These are journal intervals, not DDR
residency or power-drain measurements. Post-resume audio still needs validation.

Requires the downstream qcom_pas_suspend/qcom_glink_smem_suspend callbacks;
the helper fails closed if their symbols are absent. Symbol presence is only a
compatibility guard, not proof that arbitrary kernels implement identical logic.
Hardware and ADSP identity are checked before changing policy. A pending saved
state blocks another preparation. Failed restoration retains state for retry:
`sudo /usr/libexec/surface-duo2-wake-policy post`.

Do not remove the package during suspend or pending recovery. Restore first,
then remove it in the next image and reboot. Runtime state under
`/run/surface-duo2-wake-policy` is intentionally not persisted across reboot.
Keep the prior bootable deployment. Do not combine this package with the old
temporary ADSP trial drop-in or the broader pmOS sleep hook.
