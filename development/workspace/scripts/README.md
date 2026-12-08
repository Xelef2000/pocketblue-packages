# Reproducible Phase 1 builds

`build-mainline-duo2.sh` builds the Linux Image and Surface Duo 2 DTB from the
pinned mainline commit `2f1baf1fc8929e6c48370be543ad028ac7ad4131`.

The default source is the detached `linux-mainline-clean` worktree, so an earlier
in-tree experimental build cannot affect the reproduction. `linux-mainline` retains
the original checkout and its first verified artifacts.

The host must provide an **unwrapped** Clang and an AArch64-capable `lld`. The
Nix compiler wrapper currently treats the ARM64 target option as a warning/error,
so do not point `KERNEL_CC` at the wrapper.

On the current workstation:

```sh
KERNEL_CC=/nix/store/c491n6fvrc1lnc0ji5jqbrxz05xfx3cw-clang-21.1.8/bin/clang \
KERNEL_LD=/opt/st/stm32cubeclt_1.19.0/st-arm-clang/bin/ld.lld \
./scripts/build-mainline-duo2.sh
```

`build-project-mu-duo2.sh` builds the Zeta firmware in the `db_mu` Ubuntu
Distrobox, always with `--clean-path` so the host Nix compiler wrapper cannot
leak into EDK2. The box needs `clang`, `llvm`, `lld`, `gcc-aarch64-linux-gnu`,
`mono-devel`, `python3-venv`, and `python3-pip`; the repository-local
`.venv-db_mu` needs `pip-requirements.txt` installed. It produces
`Build/SurfaceDuo2Pkg/RELEASE_CLANGPDB/FV/SM8350_EFI.fd`.

```sh
./scripts/build-project-mu-duo2.sh
```

`config/duo2-debug.config` enables early-port diagnostics (debug info, frame
pointers, SysRq, dynamic debug, debugfs, pstore, and KGDB). Use
`collect-duo2-boot-logs.sh` from Android recovery or TWRP ADB to preserve dmesg,
pstore, properties, and logcat after a failed boot. `verify-known-good-images.sh`
rechecks the Phase 0 partition-backup manifest before any boot experiment.
