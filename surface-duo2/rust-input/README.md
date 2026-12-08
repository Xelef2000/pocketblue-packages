# Private Rust input package candidate

Build with `pocketblue-packages/scripts/build-duo2-rust-input-rpm` from the Duo
workspace. Requires Cargo, the aarch64-unknown-linux-musl Rust target, rust-lld,
rpmbuild and binutils; dependency crates must already be in Cargo's local cache.
The helper stages both Rust crates and locked vendored dependencies, tests staged
sources, and produces an offline-buildable source RPM and static ARM64 binaries.
Small packet regression fixtures are retained in the source RPM.
The local Nix Rust toolchain is outside the RPM database, so the helper skips RPM
BuildRequires accounting. Cargo frozen mode remains enforced. This is a private,
unsigned candidate; no distribution license is assigned to the project here.

Installation does not start, stop, enable or preset services. It installs vendor
units under /usr/lib/systemd/system and launchers under /usr/libexec. Existing
/etc unit copies continue to take precedence until deliberately migrated.

Before activation:

- Provision the exact hash-validated detector/tracker profiles and private pen
  calibration. No full recordings, firmware, calibration regions or profiles are
  included in this RPM. Set their paths in /etc/surface-duo2/rust-input.conf.
- Retain the original iptsd workers as fallback. This package requires the
  Rust-aware surface-duo2-input 0.1-5 and tablet profile 0.1-57.
- The package requires mutter 50.5-1.fc44.duo2.1 with the proximity-out guard.
  Verify user and greeter sessions load its vendor library after migration.
- Preserve the experimental-input marker, pen history and suspend opt-in state.
- Compare local /etc units with these vendor units before removing local copies.
  Do not restart GDM to migrate input services.

Activation and fallback retain the previously tested combined target graph.
Only explicit activation should switch ownership from the original target.
A failed Rust service invokes rollback, which restores the original target and
its multi-user boot dependency. A deliberate stop does not invoke rollback.

The 0.1.0-2 package was deployed in the verified 2026-11-11 image. Post-boot
payload, executable, unit, library and read-only input checks passed. See the
workspace runtime docs for physical validation and remaining platform limits.

The user and greeter instance drop-ins unset LD_LIBRARY_PATH for GNOME Shell,
ensuring the required vendor Mutter is loaded even if an older local trial
override remains. Shared home-directory trial files can therefore stay available
for booting the previous image; the old image has no such vendor drop-in.

Release 4 changes only the Mutter requirement from an exact release to the
minimum containing the proximity guard. This permits the duo2.2 brightness fix.
The brightness deployment rebuilds the exact accepted release-3 source archive;
no touch/pen algorithm or service changes are introduced by this dependency update.

Release 5 contains a defensive recovery for the independent-receiver surface
check. An inconsistent panel snapshot releases that receiver's held slots,
resets only its tracker, and records `receiver_surface_reset` plus cumulative
`receiver_resets`. No event is emitted on the opposite panel. Other decoding,
coordinate-validity and output errors retain their existing failure behavior.
The original offending frame was not captured, so this contains the observed
service failure without claiming to fix the upstream coordinate trigger.
Host tests, ARM64 core tests and RPM build passed; physical trial pending.
