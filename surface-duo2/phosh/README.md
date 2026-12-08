# Duo 2 Phosh preparation

Initial preparation notes follow. The candidate was subsequently installed and
booted on 2026-11-12 at the user’s request; hardware debugging is ongoing.
See [the compositor trial patch](patches/README.md). The initial udev-only
approach below does **not** correctly map touch with wlroots 0.20.2, even when
the prerequisite checker passes.

Originally prepared locally without installation. This is an optional
Fedora 44/aarch64 desktop candidate for the current Pocketblue port. It is not
a bootable image or a complete offline dependency bundle.

Build without installing anything:

```sh
./scripts/build-duo2-phosh-rpm
```

The noarch integration RPM requires Fedora Phosh, Phoc, Stevia (OSK), and Phosh
Mobile Settings. Fedora supplies `/usr/share/wayland-sessions/phosh.desktop`
with `Exec=phosh-session`; existing GDM can offer it alongside GNOME. There is
no need to remove GNOME or replace GDM with Phrog for this trial. Do not use the
fork's generic `desktops/phosh/build`: it removes GNOME/GDM and switches the
display manager. This package has no activation/restart scriptlets.

The RPM supplies `/etc/phosh/phoc.ini` as `%config(noreplace)`. The inspected
Fedora session launcher selects that file over `/usr/share/phosh/phoc.ini`.
An existing file may cause an `.rpmnew`; review that before a future session.
The candidate places independent DSI-1 and DSI-2 outputs left to right at scale
2, using their preferred mode and kernel orientation (expected 1344x1892 per
panel, hence 672 logical pixels between origins). This is not Mutter's single
tiled 2688x1892 monitor. Confirm the actual Phoc topology before adopting it.

## Touch and pen gates

`99-surface-duo2-phosh-touch.rules.example` is installed under
`/usr/share/surface-duo2/phosh`, **not** in a udev rules directory. It maps the
existing Rust/original iptsd left and right touch devices to separate connectors
with identity calibration. The running GNOME setup uses half-width calibration
on DSI-1. Those rules cannot be reused unchanged for Phoc. A later isolated
trial must resolve all existing `/etc` and `/usr/lib` mapping rules and verify
the effective udev properties after device creation. Do not change mappings
in a running GNOME session: udev properties are global, not session-specific.
Switching back to GNOME also requires restoring its mapping and recreating
input devices in a controlled way; simply selecting GNOME is insufficient.

Run `surface-duo2-phosh-check` as the intended desktop user in that user's D-Bus
environment. It only reads connected DRM outputs, input names, udev properties
and per-device GSettings. It rejects missing panels/devices, wrong WL_OUTPUT,
nonidentity calibration and explicit GSettings EDID overrides (Phoc gives those
precedence over wlroots mappings). A passing result is only a prerequisite;
it does not inspect a running Phoc layout or prove touchscreen delivery.

**Combined pen mapping remains unresolved.** Phoc 0.57's `src/seat.c` maps a
tablet to an output from GSettings or falls back to the built-in output. The
combined Duo pen spans both panels; the current Mutter integration cannot be
assumed to work here. No pen rule or speculative compositor patch is enabled.
Determine whether to split the pen device or add tested compositor support.
Automatic rotation, hinge-driven panel changes, lock/unlock and D6 rebind after
suspend also need hardware checks. Existing GNOME Shell resource patches and
Mutter proximity fixes do not patch Phosh/Phoc. Keep the current input services,
calibration, recovery path and suspend policy for any later integration.

## Later trial sequence (not executed)

1. Resolve Fedora dependencies against the exact candidate root, retaining the
   installed version-pinned Mutter and GNOME Shell packages. Review the proposed
   transaction for removals/upgrades. Build a separate private candidate only
   when installation/image integration is requested.
2. Preserve the known-good deployment and its input mapping. Review `.phoshdebug`
   in the target user's home: Fedora's launcher sources it and it can override
   the compositor/configuration. Resolve output topology and prepare the
   matching input rules for that isolated deployment.
3. Check prerequisites, then explicitly select Phosh in GDM. Check each panel's
   corners/edges, window placement, OSK, settings, lock/unlock and touch after
   input hotplug. Record Phoc output geometry and journal messages.
4. Resolve and test pen mapping, then test rotation/hinge behavior and guarded
   suspend/resume. Do not promote this to the default desktop before those gates.

## Inspected upstream artifacts (2026-11-12)

Fedora's live aarch64 update repository supplied:

- phosh 0.57.0-1.fc44
- phoc 0.57.0-2.fc44 (including source RPM)
- phosh-mobile-settings 0.57.0-1.fc44
- stevia 0.57.0-1.fc44

Downloaded and extracted for inspection in the workspace's
`artifacts/phosh-preparation/upstream`; no RPM was installed. SHA256SUMS there
records the downloads (integrity inventory, not independent authentication).
The exact Phoc source and packaged man page were used to check output options
and input mapping precedence. Fedora's packaged `phosh-session` and Wayland
session entry establish the launch path. These versions are the inspected
baseline, not a guarantee that future repository transactions are identical.

References: [Phosh Fedora package](https://packages.fedoraproject.org/pkgs/phosh/phosh/),
[Phoc upstream](https://gitlab.gnome.org/World/Phosh/phoc),
[Fedora 44 updates](https://mirror.init7.net/fedora/fedora/linux/updates/44/Everything/aarch64/Packages/p/).
