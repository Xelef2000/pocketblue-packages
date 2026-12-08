# Experimental Duo encrypted-home kernel prerequisite

The private pb3 kernel running on the Duo has `CONFIG_DM_CRYPT` disabled, so
LUKS-backed systemd-homed cannot activate a volume. This was independently
reproduced in an isolated VM: homed formatted a throwaway LUKS image, then the
kernel logged `crypt: unknown target type`. The package also uses a normal
sysusers account and does not enable authselect's homed feature by default;
see `pocketblue/tests/README.duo2-homed-candidate.md`.

`dmcrypt.config` is a fragment for a **new, separately versioned kernel**,
not a safe module for the installed phone. Applied to the exact installed pb3
config in an isolated Kconfig output, `olddefconfig` retained `DM_CRYPT=m` and
selected `CRYPTO_ESSIV=m`; `CRYPTO_XTS=m`, `CRYPTO_CBC=y`, and AES support
were already present. The ARM64 `dm-crypt.o` compiled successfully against the
locally reconstructed source. This alone is not a complete kernel/RPM build.

For a disposable VM test only, an out-of-tree module was built from that
reconstructed source with modpost warnings because the matching original
`Module.symvers` was unavailable. It had the pb3 vermagic. The guest first
needed its existing `libmd5` and `xts` modules, then accepted the test module
and became kernel-tainted. A throwaway 512 MiB LUKS/ext4 homed account was
created, authenticated, activated, deactivated, and reactivated via PAM `su`;
a file persisted across deactivation. A password change and authentication
with the new password passed; the prior password was rejected. The original
local Felix account remained present. This is evidence of a workable direction,
**not** proof of production ABI compatibility, graphical login, suspend, recovery, or a
safe migration. Do not copy or install that test module on the physical Duo.

A production candidate requires a full kernel/RPM build with matching source,
config, module dependency metadata, unique release and verified module list;
initramfs inclusion must be reviewed separately if supporting encrypted root.
Test the actual kernel image and module loading in a disposable VM, retain a
bootable fallback, then validate encrypted-home recovery and login on hardware.
Full-root LUKS with unl0kr remains a distinct optional project.

`build-dmcrypt-srpm VERIFIED_PB3_SRPM NEW_OUTPUT_DIR` creates an offline,
separately versioned pb5 source candidate from the exact recorded pb3 SRPM.
It verifies the original source checksums, leaves pb4's separate SPI-HID
experiment out, enables `CONFIG_DM_CRYPT=m`, and requires the built module in
RPM checks. The output and its checksums are private staging artifacts; they do
not install a kernel or imply hardware validation.

The pb5 binary RPM was cross-built from that source and its config and ARM64
`dm-crypt`, `xts`, `essiv`, and `libmd5` modules were inspected. RPM's host
post-processing invoked the x86 `/usr/bin/strip` on ARM64 modules and emitted
architecture warnings; the inspected files remain ARM64 with pb5 vermagic,
but this unsigned test artifact is not a clean release build. A clean
cross-build should use the correct target strip tool and repeat all checks.
The private pb5 initramfs includes those four modules. A separately built
OCI/UKI candidate passed offline digest and payload checks; it is not a
flashable partition image or physical boot result. The temporary VM-only
module from the earlier test is distinct from these full-build modules.

The existing Pocketblue private initramfs was inventoried with `lsinitrd`: it
contains dracut `crypt`, `systemd-cryptsetup`, and `systemd-ask-password`
modules, but contains neither `dm-crypt.ko` nor `unl0kr` nor the early `iptsd`
workers. Thus the presence of dracut crypt modules alone does not make an
encrypted root unlockable on this device. The prior unl0kr/touch hooks were
built for postmarketOS initfs, not dracut; their ordering, cleanup, binary
dependencies, firmware, fallback keyboard and `switch_root` handoff must be
ported and validated independently. The private image is currently unencrypted.
The local postmarketOS package recipe also builds an `unl0kr-agent` systemd
component; evaluate that existing agent for dracut/systemd ask-password
integration before designing a new bridge. Its behavior in this initramfs is
not yet verified.

A second pb5 RPM rebuild used `/usr/bin/aarch64-linux-gnu-strip` and
`aarch64-linux-gnu-objdump` for RPM post-processing and completed its `%check`
without the earlier architecture warnings. Its SHA256 is
`f09ae326efd3f233c7cdef1f64535e92a1789a6e7db22a2c066130e803a1ce90`;
`dm-crypt.ko` was independently extracted and identified as AArch64 with pb5
vermagic. It is unsigned, has not been installed or booted, and is not the
kernel in the earlier VM-tested OCI. The RPM and full build log are under
`artifacts/duo2-offline-work-20261130/dmcrypt-rpm-clean/` and
`artifacts/duo2-offline-work-20261130/dmcrypt-clean-build.log` respectively.
