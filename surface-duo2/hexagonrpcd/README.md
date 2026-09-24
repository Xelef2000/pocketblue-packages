# Surface Duo 2 reverse FastRPC daemon candidate

This imports the recipe and checksum-pinned source set from the separate
`PocketBlue/blue-testing-packages/hexagonrpcd-zeta-testing` workspace as read-only
reference, with RPM names changed to `*-surface-duo2`. The authoritative recipe
is now here. The reference workspace has not been modified.

Builds use upstream v0.4.0, a patch reproducing PR #21 snapshot
`9f987970f9bc3e72081b7966a1f4e766ce6af6f7`, then the five recovered Duo 2 registry
and pre-arm patches. No binary library or firmware is included. All source
hashes match the reference manifest, and RPM patch preparation passes with
zero fuzz. The full aarch64 build is submitted separately to COPR.

Run `scripts/build-duo2-hexagonrpcd-srpm` from the package repository root to
download, verify and prepare the SRPM. It performs no installation or upload.

The RPM provides/conflicts with the generic hexagonrpc and hexagonrpcd names,
so image composition must explicitly choose this variant. Do not substitute
upstream 0.5.0 based only on matching CLI options: the custom registry/write
and pre-arm behavior is required by the recovered service integration.

The generic upstream systemd units remain included; the eventual Duo image
preset must disable the generic SDSP and ADSP sensors-PD listeners. Install the
separate gated `surface-duo2-sensors` integration for the Duo-specific SLPI unit.
Firmware provisioning, SELinux and device runtime validation remain pending.
