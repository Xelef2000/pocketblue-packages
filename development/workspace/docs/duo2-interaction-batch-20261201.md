# Hardware interaction batch — December 1, 2026

- Fastboot confirmation is pending. After an independent reboot, the live
  boot-success timer ran successfully and reported slot A already successful.
  This is Linux-side evidence, not fastboot confirmation.
- The phone was observed charging from 19% to 30%. It temporarily disappeared
  from USB and returned with a new boot ID; no reboot was initiated by this
  work. The current system remains the pb3 deployment.
- Bluetooth needed the factory-address workaround again on the new boot.
  The guarded one-shot restored BlueZ's controller without logging its
  address. Reconnect and audio are unverified; the gated persistent service
  remains uninstalled.
- A temporary `/run/udev/rules.d/71-surface-duo2-haptics.rules` now marks the
  PM8350B haptics input as feedbackd vibra and grants uaccess. The logged-in
  Felix seat acquired its ACL and `fbcli` accepted a short event, but motor
  movement is not confirmed. This runtime rule disappears at reboot. The
  offline hardware-config 0.1-59 candidate packages the same rule.
- GNOME currently advertises logical 90 Hz, and both active DRM CRTCs report
  90 Hz. The running Mutter 50.5 duo2.2 source lacks the historical tiled
  matching patch. Staged duo2.3 adds it: the exact source reproduces five
  baseline failures and passes seven focused cases after patching. Neither a
  compositor replacement nor live 60 Hz switching was performed.
- Sensor and lid logging was started for a physical rotation/fold/input
  matrix. Results need the user's observations; logs do not establish that
  a physical trial occurred.
- Image installation and recovery-UKI testing remain deferred until the user
  chooses to install; no image or recovery entry was installed or booted.
- The duo2.3 Mutter RPM/SRPM build completed in the private ARM64 builder;
  the runtime RPM digest is `ef46fa8e751b8ec9aa36194f69427889125c5ccfce966604eaa8ade29b071d81`.
  Package digests validate, but the candidate is unsigned, has not been
  installed, and has not passed Mutter's full session or device test suite.
- On the live duo2.2 installation, `rpm -V mutter mutter-common` returned no
  differences, and matching local duo2.2 RPMs are available for rollback.
  The diagnostic sensor and lid captures were stopped without observing the
  requested matrix; repeat them when the user is ready.
