# Reconstructed Duo 2 kernel candidate

This is **7.2.0-rc7-duo2-pb1**, a new candidate, not a reproducible build of
pmOS r69 and not yet hardware-tested. Do not replace the working boot entry.
The RPM contains versioned files only; it does not write `/boot`, generate an
initramfs, change Project Mu, or flash anything.

## Source selection

Base: upstream commit `2f1baf1fc8929e6c48370be543ad028ac7ad4131`.

`candidate.patch` is the **only applied patch**. It combines:

- A snapshot of the local `linux-mainline-clean` tracked changes and nine
  explicitly selected new source files. Build outputs and the dirty defconfig
  are excluded. This contains the tiled-panel/topology, brightness, DSI/DPU,
  SPI-HID, audio, haptics, Wi-Fi, charger and RTC work available locally.
- Later package patches 0009, 0014–0024, 0026 and 0027. Context conflicts in
  PM diagnostics, IPCC and VA macro error cleanup were reconciled. The combined
  patch was regenerated against upstream to require no fuzzy application.
- Patch 0025 is deliberately excluded: it disables PCIe and Wi-Fi for a
  diagnostic test. PCIe0 instead uses the documented r69 retention candidate.

The individual numbered files are reconstruction evidence, **not an additional
series to apply**. Patch 0006 restores the missing pen-charger DT nodes. The D6
`wakeup-source` property is removed to match the saved r69 DTB. Patches 0005,
0007–0008 and 0010–0013 have overlapping functionality
already present in the local snapshot and were not blindly reapplied. This is
not proof of exact equivalence: for example the snapshot's charger OS-mode
worker does not retain the older patch's unconditional 200 ms delay.

Configuration: the extracted r69 config plus `fedora.config`, followed by
`olddefconfig`. The fragment enables SELinux and its network/audit prerequisites,
sets the LSM list, and enables bootc-relevant filesystem support. It does not
disable SELinux to work around missing device policy. BTF is disabled for the
initial cross-build; this is a testing choice, not an upstream configuration.
The external `qcom-ssc-hinge-iio` bridge source is recovered from the local
phase-11 tools and is built against this kernel, never copied as an old `.ko`.

## Reproduction

### pb4 SPI-HID probe candidate

`0028-spi-hid-defer-probe-irq.patch` is a separate diagnostic candidate,
applied after candidate.patch in revision 4 (`7.2.0-rc7-duo2-pb4`). It registers
the probe IRQ with IRQF_NO_AUTOEN and enables it after reset release/settle,
preventing input callbacks during initial power/reset sequencing. The existing
error-recovery path already defers IRQ enable, but probe did not.

Sept 28: zero-fuzz dry-run against the reconstructed tree passed; an isolated
external-module compilation against the prepared arm64 build succeeded. This
is a compile check only, not a module suitable for installing over the phone's
built-in driver. Existing unused-function/label warnings remain.
Hardware validation must check cold/warm boot handshake and retained delivery
of the falling-edge reset response. No change to DT IRQ trigger is proposed.
Do not claim the observed timeout is fixed until tested in a separate boot
candidate with the current kernel retained as rollback.

Revision 2 (`7.2.0-rc7-duo2-pb2`) enables `CONFIG_NFT_FIB_INET=m`.
The pb1 desktop VM rejected firewalld's `fib saddr . iif oif missing drop`
expression in an inet table; its separate IPv4/IPv6 backends were already
enabled. RPM checks require both the resolved config and built module.
Full firewalld runtime validation is still required after rebuilding; this
does not claim that every optional firewall feature is supported.

`scripts/build-duo2-kernel-srpm /path/to/linux-COMMIT.tar.gz` creates an SRPM
without root. Omit the archive argument to download the pinned upstream source.
The source archive and all build inputs are checked against `SHA512SUMS`.

For an independent local cross-build, unpack the archive into a new directory,
apply `candidate.patch` using `patch --batch --forward --fuzz=0 -p1`, then:

```sh
scripts/kconfig/merge_config.sh -m /path/to/kernel-r69.config /path/to/fedora.config
make ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- olddefconfig
make ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- -j6 \
  Image modules qcom/sm8350-microsoft-surface-duo2.dtb
```

Use a separate output directory when desired (`O=...` for make and `-O ...`
for merge_config.sh). The RPM also builds the hinge module and installs the
kernel, config, System.map and DTB beneath `/usr/lib/modules/$kver`.

Revision 3 (`7.2.0-rc7-duo2-pb3`) additionally enables
`CONFIG_NF_CONNTRACK_NETBIOS_NS=m`. The pb2 VM successfully boots after a full
bootc image update with SELinux enforcing, but FedoraWorkstation's samba-client
service cannot create its explicit `netbios-ns` connection-tracking helper.
Replaying the failed nftables transaction with `--check` fails at the helper;
omitting only its definition and rule passes. Keep the Fedora policy intact:
provide the module and require its presence in RPM checks. Runtime validation
of revision 3 remains pending.

## Validation boundary

The consolidated patch applied with zero fuzz to a second pristine extraction.
Its source contents matched the reconstruction tree exactly (excluding patch
backup/reject files). The DTB and SELinux compilation began successfully in the
local GCC 16 cross-build. Consult the migration log for final build status.

Before phone testing: complete the build and module checks, create a matching
initramfs with required firmware/storage/USB recovery, validate the Project Mu
DTB handoff and preserve the working boot entry. Fedora SELinux device access,
input mappings, brightness, panel topology, audio, Wi-Fi and suspend require
regression tests. The image build/export guards remain necessary.
