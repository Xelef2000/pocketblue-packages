# Kernel recovery audit

`kernel-r69.config` was extracted with Linux `scripts/extract-ikconfig` from
`boot/vmlinuz` in the saved `linux-microsoft-surface-duo2-7.2_rc7-r69.apk`.
Archive SHA256:
`baacb158bb6f2698725498edd6bfd07eba2cfae729309ca43c4ff685ce6503b9`

This is a reference configuration, **not a Fedora build configuration**. The
APK identifies its source commit only as `-dirty`; the config does not recover
the source tree or prove that a proposed patch series reproduces the binary.

Audit on 2026-09-22:

- EFI stub, ext4, D6 HID raw access and the Elgin panel driver are enabled.
- Overlayfs is modular, so matching modules must accompany any reused binary.
- `CONFIG_SECURITY_NETWORK` is disabled and SELinux is absent. A Fedora kernel
  must enable SELinux and its prerequisites, with a reviewed LSM selection.
- EROFS and dm-verity are disabled. Whether they are required depends on the
  selected image/storage layout; do not assume them from the distro name alone.
- The available initial kernel packaging patches lack the current tiled-panel
  implementation. The dirty local kernel source contains it but lacks some
  later interrupt/PCIe fixes. Neither is an exact r69 source baseline.
- Applying the available series to upstream commit
  `2f1baf1fc8929e6c48370be543ad028ac7ad4131` stops at patch 0020 because an earlier
  patch changed its IPCC context. Repairing that context alone would not restore
  the missing baseline changes.

Recover the exact build source/config/recipe from the home build machine, or
explicitly reconstruct and validate a new kernel candidate. Do not relabel the
saved Alpine binary as a tested Fedora kernel or publish it as source-rebuilt.
