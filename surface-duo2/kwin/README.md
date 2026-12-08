# KWin tiled-monitor (mosaic) fork for the Surface Duo 2

This package makes KWin honour the standard DRM `TILE` group that the Duo 2
kernel already publishes for the two Elgin panels. GNOME/Mutter consumes that
group and presents one 2688x1892 logical monitor. KWin 6.8 does not, so Plasma
Mobile currently sees `DSI-1` and `DSI-2` as two unrelated outputs.

The patches are a backport of KDE KWin merge request
[!1174](https://invent.kde.org/plasma/kwin/-/merge_requests/1174)
("platforms/drm: support tiled displays", branch `work/tiled-displays`,
head `1ac417f2632b23c880d58bdc82f1b762405b779a`) to Fedora's
`kwin-6.8.2-3.fc44` source. Two local commits on top handle the parts the draft merge request does
not:

- the tile viewport is mapped through the inverse output transform, so 90/270
  degree autorotation puts each panel on the correct half of the desktop;
- libinput touch points are offset by their tile position, so a touch on the
  right panel lands in the right half of the tiled desktop.

This is a compositor fork, not a Plasma Mobile shell fork. Plasma, the mobile
shell, kscreen and all applications only need to see one logical output.

## Packages

Build the RPM in a native Fedora 44 AArch64 environment. `kwin.spec` is
Fedora's 6.8.2-3 spec with release `.duo2.4` and the twelve backport patches.
`kwin-common` and `kwin` must be installed together from the same build.

The source is the unmodified upstream `kwin-6.8.2.tar.xz` from the Fedora
source RPM. Provenance:

- `kwin-6.8.2-3.fc44.src.rpm` SHA-256
  `94f5a8112761f26fb16e75fa62203a642facdf600fe5bc3e7e4b2ba1417a54af`
- `kwin-6.8.2.tar.xz` SHA-256
  `ea5e68d957c7d70abed97222a592d4445fda29129e20942658badd224ee138b4`

Record the exact built RPM hashes after the first hardware build.

```sh
dnf builddep kwin.spec
rpmbuild -ba kwin.spec
```

The spec's `Source1` is the detached `kwin-6.8.2.tar.xz.sig`; a copy is kept
here next to `macros.kwin.in` so a local `SOURCES` directory can be assembled
without re-extracting the source RPM.

The local emulated AArch64 builder needs the same workarounds as the Mutter
package: `--undefine _annotated_build` and `--define '_lto_cflags %{nil}'` if
its annobin plugin cannot load. Those options are builder-specific and are not
part of the package.

## Recreating the fork

The patch series applies directly to upstream `v6.8.2`:

```sh
git clone https://invent.kde.org/plasma/kwin.git
cd kwin
git checkout v6.8.2
git am /path/to/pocketblue-packages/surface-duo2/kwin/patches/*.patch
```

Patch 0003 is the upstream draft test commit. It has no effect on the installed
RPM and is kept so the backport stays close to the merge request.

## What changes

The kernel publishes a complete `2x1` tile group:

```
DSI-1  tile 0,0  1344x1892
DSI-2  tile 1,0  1344x1892
       group size 2688x1892, one physical monitor
```

After the patch:

- Workspace creates one `LogicalOutput` for the complete group, named after the
  `0,0` tile (`DSI-1`), with a 2688x1892 mode;
- each DRM connector renders only its own tile region;
- the tile viewport is computed in unrotated panel space and then transformed,
  so 90/270 degree rotation keeps the left panel on the correct side;
- touch input assigned to either connector is translated by that tile's
  oriented position before it is converted to global coordinates;
- non-primary tiles copy the primary tile's transform, scale, refresh rate and
  enable state, and are not advertised as separate monitors to kscreen.

The tile group is only used when all tiles are present. An incomplete group
falls back to the previous behaviour of one output per connector.

## Input configuration

With one logical output, both touch controllers must map to `DSI-1` and each
must account for its own half. KWin's libinput calibration matrix is enough;
the matrix is applied before the tile offset. Prefer assigning each physical
touch device to its own connector and let the new tile offset place it, instead
of adding a translation matrix that depends on the current rotation.

The packaged `/etc/xdg/kcminputrc` in `surface-duo2-plasma-mobile` still names
`DSI-1` and `DSI-2`. Update it only after the tiled output is visible in a live
KWin session and the physical touch behaviour has been checked. Do not remove
GNOME's global udev mapping.

## Known limitations

- Presentation of the two tiles is not atomic. A frame can tear at the hinge.
  Mutter has the same hardware limitation; do not treat this as a KWin
  regression.
- Output management hides the non-primary tiles only after Workspace has
  identified a complete group. If that happens later than the initial
  advertisement, a client can briefly see both connectors. Reconnect the
  client if the display settings still shows two monitors.
- Brightness is still per-connector in sysfs. The Duo 2 kernel mirrors a raw
  backlight write to the tile peer, so one slider should update both panels.
  Verify this in Plasma before enabling any KWin-side brightness policy.
- The fork is based on 6.8.2, the version installed on the phone. Rebase it
  when Plasma Mobile moves to 6.8.3 or 6.9.

## Hardware validation (2026-12-01)

Tested on the Duo 2 in a Plasma Mobile session with the packages installed in a
transient `bootc usr-overlay`:

- KWin parsed both connectors' `TILE` blobs and created one logical output.
- Plasma shell reported one screen at 714x1014 logical / 2688x1892 native at
  scale 2.65; a full screenshot is 2688x1892.
- The desktop spans both panels, left on left and right on right, with rotation
  `normal`.
- Touch is correct on both panels and the combined pen works across the surface.
- kscreen switched the tiled output 90 -> 60 -> 90 Hz successfully.
- No persistent DPU/DSI frame-done, kickoff or underrun errors were logged.

Rotation 90/270 was also exercised; it updates both tiles and the logical
geometry, but for this book-mode layout it makes each panel show a landscape
slice of a portrait desktop. Normal rotation is the correct layout.

Two limitations remain: kscreen reports the primary tile's `1344x1892` mode
instead of the complete surface, and the Plasma Mobile lock screen did not
offer the full on-screen keyboard (unrelated to the compositor). Evidence:
`artifacts/duo2-kwin-tiled-20261201/`.

## Android-style split screen (2026-12-03)

The mobile task switcher now offers a two-app split in normal mobile mode, not
convergence/docked mode:

- split button at the bottom-left of each task card, plus long-press;
- landscape left/right, portrait top/bottom, re-applied when the logical output
  geometry changes;
- restore returns both windows to full screen and keeps the app in front;
- the mobile window policy no longer re-maximizes split windows on activation.

Validated on hardware for landscape, rotation both ways, and restore. duo2.4
also fixes the combined pen's 180 degree inversion in portrait; pen writing and
split were both confirmed on 2026-12-03.

## Validation checklist

1. Boot a Plasma Mobile candidate with the patched `kwin` and `kwin-common`.
2. In a Plasma session, confirm one `wl_output` of 2688x1892 and one desktop.
3. Maximise a window and confirm it spans the hinge.
4. Rotate the tiled output to 270 degrees and confirm the left panel still
   shows the left side of the desktop.
5. Touch all four corners of both panels and confirm the pointer follows.
6. Check the combined pen across the full surface.
7. Change brightness once and confirm both panels follow.
8. Repeat after a suspend/resume and after a runtime refresh-rate change.

Keep a rollback to the stock `kwin`/`kwin-common` RPMs. Do not deploy this
package to a booted deployment without a second boot entry or a tested rescue
path.

## Image integration

`pocketblue/tests/Containerfile.duo2-plasma-mobile-tiled` adds this KWin build
to the existing `localhost/duo2-plasma-mobile:pb3-test` root. It expects one
build context:

- `kwin-rpms` — the `kwin`, `kwin-common`, `kwin-libs` (and optionally
  `kwin-devel`) RPMs built here.

Example:

```sh
podman build --arch arm64 \
  --build-context kwin-rpms=/path/to/RPMS/aarch64 \
  -f pocketblue/tests/Containerfile.duo2-plasma-mobile-tiled \
  -t localhost/duo2-plasma-mobile-tiled:test
```

The Containerfile asserts the exact `6.8.2-3.fc44.duo2.4` release for all three
runtime packages, so a stale or partially copied RPM set fails the build.
