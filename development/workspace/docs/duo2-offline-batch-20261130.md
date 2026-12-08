# Duo 2 unattended work — November 30, 2026

This is a status ledger for the 14 items in the “no interaction needed
initially” batch. An offline candidate is not a completed hardware feature.
The connected phone was not rebooted and no candidate package or image was
installed. The one live runtime change was Bluetooth address recovery as
specified below; it does not persist through controller reset or reboot.

| Item | Work and current limit |
| --- | --- |
| 1. Build/release | Private offline image, input freeze and package workflows exist; the generic device target, redistributable firmware strategy, signing and public release are not complete. An experimental pb5 OCI and phone UKI integrate gated Bluetooth, homed PAM and boot-success 0.1-5; their offline digest and payload checks passed, but they have not been booted on the phone or released. The cross-built kernel RPM is unsigned and produced host-strip architecture warnings; it is not a release build or a flashable partition image. |
| 2. Boot success | The live original helper says slot A is already successful. Offline package 0.1-5 verifies both GPT header bodies and every entry byte after an update, holds an advisory disk lock and rechecks its snapshot before writing. Twelve unit tests include refusal to write slot B and a busy lock; saved Duo GPT sectors replayed successfully. Fastboot confirmation, B support, protection from non-cooperating writers or power loss, and the observed sfdisk protective-MBR normalization remain unresolved. No new GPT write occurred. |
| 3. Recovery/update | Prior isolated VM tests booted an upgrade and rollback and retained both standalone rescue entries. A no-reclamation Composefs GC pass removed zero objects and retained them. Real rescue boot, reclamation case and safe ESP migration are unverified. |
| 4. Suspend power | Existing evidence still shows excessive drain and premature wake. Current `/sys/power/mem_sleep` selects deep, but no new suspend or drain measurement was performed; this does not establish reliable deep sleep. |
| 5. GPU/GNOME stalls | Read-only current-boot logs show three GMU bandwidth-vote timeouts. Local driver analysis makes a late response plausible, not proven; no causal connection to UI stalls or safe permanent fix has been established. |
| 6. Touch/pen | The staged receiver-recovery core passed 14 ARM64 tests without starting input daemons. The physical trial, original escaped-frame cause, right-panel cold-boot fault and pen-health behavior remain open. Trials 13/14 used fallback input, not the Rust candidate. |
| 7. Autorotation | Current proxy reports an accelerometer. A separate libssc low-idle-CPU source candidate passed synthetic tests; it has no overall timeout and is not a demonstrated fix for the intermittent rotation failure. |
| 8. Ambient light | Corrected earlier list: ALS and both-backlight response were physically demonstrated on an earlier pmOS setup. The current Pocketblue proxy reports `HasAmbientLight=true` and a lux value; physical response and long-term stability on the current image remain to verify. |
| 9. Bluetooth | The live controller was unconfigured solely for missing public address. A guarded runtime command restored its factory address without recording it; BlueZ listed the powered controller afterward. The 0.1-2 package, gated service and udev rule are built and image-tested but not installed or enabled. Reboot/rebind, paired reconnection, audio, SELinux and boot ordering remain unverified. |
| 10. Audio | Read-only inventory found Receiver controls and an off DAC. The DT routes Receiver and left speaker from WSA_SPK1. A distinct safe UCM route and physical earpiece verification are still needed; no mixer control was changed. |
| 11. Charging/USB | The live device reported 86% and charging. ADSP restart recovery, thresholds, role changes, full cycles and negotiated PD measurements remain open. |
| 12. Posture | The lid service is active; this alone does not verify closed/folded policy, actual panel power-off or reliable physical transitions. No new posture action was performed. |
| 13. Encrypted home | Current image has homed and PAM module, but its authselect profile does not enable homed and Felix is a conventional local account. A separate PAM-enabled image stage was built. An isolated VM with a test-only dm-crypt module created and used a LUKS home, validated a PAM `su` login, file persistence and password change. Current pb3 lacks `CONFIG_DM_CRYPT`; a distinct pb5 kernel candidate has been built. The test-only module is not suitable for the phone; graphical login and account migration remain unverified. Full-root LUKS/unl0kr is a distinct optional project. |
| 14. Hardware/upstream | See `docs/duo2-hardware-gap-audit.md`. The inventory identifies stock NFC, FPC and ToF nodes and generic camera nodes, but model/binding, firmware, security and physical support remain unestablished. No guessed DT nodes or GPIO writes were made. |

Artifacts are under `artifacts/duo2-offline-work-20261130`. Firmware, VM disks,
recorded keys and device-specific data are private. Do not publish them. The
hardware/phone recovery prerequisites in `pocketblue/tests/README.duo2-next-validation.md`
still apply. Do not use the superseded November 26 image bundle.

## Matching-root pb5 VM check

The private pb5 OCI with boot-success 0.1-5 was installed to a disposable
regular-file VM disk with bootc and required fs-verity. A VM-specific UKI with
its matching root digest booted into installed userspace with SELinux enabled
and reached a serial login prompt; the VM shut down cleanly. The deliberately
masked boot-success service caused its timer to report a failure, as expected
for a VM that must not change GPT. This checks the experimental first pb5
kernel build, not the later clean cross-build, a phone boot, a graphical login,
or the hardware features. Logs are in
`artifacts/duo2-offline-work-20261130/pb5-vm-v5/`.

A subsequent separate pb5 RPM rebuild completed with ARM64 strip and objdump,
passed its RPM checks including `CONFIG_DM_CRYPT=m`, and had no architecture
strip warnings. Extracted `dm-crypt.ko` is AArch64 with pb5 vermagic. The RPM
is unsigned and has not been installed, incorporated into the VM-tested OCI,
or booted; see `tools/duo2-encryption/README.md` for its checksum.
