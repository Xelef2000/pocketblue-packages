# Surface Duo 2 Plasma Mobile handover

Last updated: 2026-12-06

Charging update (December 8): a persistent independent timer now restores
the USB supply's advertised current limit every ten seconds, including after
firmware resets. Source and installation details: `tools/duo2-charging/`.
Live recovery from 100 mA to 900 mA and positive battery current were verified;
see `artifacts/duo2-usb-current-20261208/`. This supersedes the replug-helper
follow-up below.

Standby update (December 8): user selected battery-priority sleep, accepting
unavailable incoming cellular calls/texts until wake. Persistent /etc overrides
use ModemManager full low-power suspend, restore QRTR DMS online and reprobe MM
after thaw, and suppress/restore ADSP wake. A guarded pb3-only GCC handover timer
releases boot-held unused domains. Source/install/rollback details are in
`tools/duo2-charging/README.md`; evidence in
`artifacts/duo2-idle-drain-20261208/`. Normal logind RTC trials verified DDR
low-power residency and cellular recovery. Overnight drain remains unmeasured.
Use logind suspend for tests: direct systemd-suspend.service activation bypasses
NetworkManager/ModemManager preparation. Wi-Fi's connection now uses a stable
cloned MAC to recover DHCP, with current address 192.168.1.71. A mobile Wi-Fi
switch feedback-loop source patch is prepared under
`tools/duo2-plasma-mobile/wifi/`, not deployed.
Target: Fedora 44 / bootc Pocketblue image on Surface Duo 2, Plasma Mobile
session with a custom tiled-display KWin fork.

This document is for the next engineer or model taking over the Plasma Mobile
work. Read the **Current device state** and **Known blockers** sections before
changing anything on the phone.

## Current split-screen implementation

The global Split Screen button is beside Close All in Recents. The package
removes the earlier Quick Settings card and uses one KWin policy for pairing
and replacing windows. See the [split package README](../pocketblue-packages/surface-duo2/plasma-mobile-split/README.md)
for usage and installation. The sections below describe the previous
implementation and the hardware findings from that session.

The phone's enabled boot service installs the rewrite from
`/var/home/felix/plasma-mobile-split` at the next boot. The previous files are
in `/var/home/felix/plasma-mobile-split.previous.kmb2En`. The Quick Settings
action and window behavior passed on the Duo 2 in isolated KWin sessions with
virtual landscape and portrait outputs. On December 7, live testing found
that mobile KWin reports maximized apps as immovable. The updated policy
allows them into split screen because it unmaximizes each app before placing
it. The Quick Settings click handler was exercised programmatically on the
live phone. Two maximized apps split across the physical displays, then
returned to full width on the next invocation. The fix is running and staged
for future boots.

## 1. What is already working

- Both Elgin panels are presented as one logical 2688x1892 tiled output.
- Touch works on both panels; the combined pen tracks correctly in normal and
  rotated orientations.
- Plasma Mobile runs without convergence / Docked Mode.
- Android-style two-app split screen exists in the task switcher.
- Global split replacement works in scripted tests: a fresh app or a recents
  selection replaces the focused half instead of opening full screen.
- Home stays on the home screen instead of snapping back to split.
- The lock-screen on-screen keyboard works again after recent reboots.
- A Plasma Mobile quick-setting card toggles wireless pen charging on/off.
- The boot service raises the PC USB input current limit so the phone charges
  instead of draining while connected for SSH.

## 2. Current device state (2026-12-06 ~21:05)

- SSH: `felix@172.16.42.1` over the USB gadget network.
- Host side of that link is `172.16.42.2`.
- User: `felix`, uid 1000, member of `wheel`.
- Sudo requires a password. Do not store it in the repository or this document.
- Running KWin: `kwin-6.8.2-3.fc44.duo2.4.aarch64`.
- `/usr` is a transient `bootc usr-overlay`; `/etc` and `/var/home` persist.
- Tiled output check:
  `journalctl --user -b | grep 'Tile group 1 is complete'`.
- Battery at last check: 15%, `Charging`, USB input limit 900000 uA.
- The currently running split QML contains temporary `duo2dbg:` logging. The
  source in the repo and in `/usr` matches. Remove the logging after the last
  UI verification.

## 3. Important paths on the phone

### Boot-persistent service (source of truth is only on the phone)

- `/etc/systemd/system/duo2-kwin-tiled.service` (enabled)
- `/etc/duo2-kwin-tiled/apply.sh`

`apply.sh` runs after boot, calls `bootc usr-overlay` when KWin is not the
expected release, installs the KWin RPMs, installs the split QML, installs the
pen-charging card, and raises the USB input current limit. It is **not tracked
in the repository**. Copy it into the repo before making structural changes.

### KWin RPMs

- `/var/home/felix/kwin-rpms/`
- Current wanted release: `6.8.2-3.fc44.duo2.4`
- Fallback reference in the script: `6.8.2-3.fc44.duo2.3`

### Split-screen QML

- Sources on phone: `/var/home/felix/plasma-mobile-split/`
- Installer: `/var/home/felix/plasma-mobile-split/install-split.sh`
- Installed files:
  - `/usr/share/kwin/effects/mobiletaskswitcher/contents/ui/Task.qml`
  - `/usr/share/kwin/effects/mobiletaskswitcher/contents/ui/TaskSwitcher.qml`
  - `/usr/share/kwin/scripts/convergentwindows/contents/ui/main.qml`

### Pen-charging quick setting

- Sources on phone: `/var/home/felix/pen-settings/`
- Installer: `/var/home/felix/pen-settings/install-pen-settings.sh`
- Card: `/usr/share/plasma/quicksettings/org.kde.duo2.quicksetting.pencharging/`
- Helper: `/usr/bin/surface-duo2-pen-charger`
- Sudoers rule: `/etc/sudoers.d/90-surface-duo2-pen-charger`
  (only `wheel`, only that helper)

### Split test helpers

In `/var/home/felix/`:

- `kwin-dump.js`, `kwin-watch-all.js` — dump normal windows
- `kwin-close.js` — close test windows
- `kwin-unmax.js`, `kwin-geom.js`, `kwin-split-pair.js` — set split geometry
- `kwin-min-all.js` — minimize all normal windows, like recents
- `kwin-activate-*.js` — focus a named test window

Run one with:

```sh
export XDG_RUNTIME_DIR=/run/user/1000
S="org.kde.KWin /Scripting org.kde.kwin.Scripting"
busctl --user call $S loadScript ss /var/home/felix/kwin-dump.js duo2-dump >/dev/null
busctl --user call $S start
journalctl --user -b --no-pager | grep DUO2TEST | tail
```

## 4. Repository layout

Repository root: `/home/felix/Documents/Projects/DUOLlinux`
Package git repository: `pocketblue-packages/` (has many uncommitted changes;
check `git -C pocketblue-packages status` before committing).

Relevant package paths:

- `pocketblue-packages/surface-duo2/kwin/`
  - Fedora KWin spec, twelve tiled-display patches, build script, SHA sums.
- `pocketblue-packages/surface-duo2/plasma-mobile-split/`
  - `Task.qml`, `TaskSwitcher.qml`, `convergentwindows-main.qml`,
    `install-split.sh`, `README.md`.
- `pocketblue-packages/surface-duo2/pen-settings/`
  - Quick-setting card, helper, sudoers rule, spec, installer, README.
- `pocketblue-packages/scripts/build-duo2-pen-settings-rpm`
- `pocketblue-packages/tests/test_pen_settings.py`
- `pocketblue/tests/Containerfile.duo2-plasma-mobile-tiled`
  - Image layer asserting KWin `6.8.2-3.fc44.duo2.4`.
- `artifacts/duo2-kwin-tiled-20261201/`
  - KWin tiling evidence and known hardware limits.
- `artifacts/duo2-split-reliability-20261206/`
  - Split pair tracking and watchdog validation.
- `artifacts/duo2-pen-charging-card-20261205/`
  - Pen-charging card install and verification.
- `artifacts/duo2-usb-current-20261205/`
  - USB 100 mA discharge diagnosis.
- `docs/phase20-pen.md`, `docs/phase15-battery.md`
  - Pen charger and charging background.
- `pmOS-TODO.md` — Phase 27 (Plasma KWin/split) and Phase 34 (userspace
  settings).
- `uefi-TODO.md` — mirror of selected progress notes.

## 5. Split-screen design

The split is QML-only. No KWin rebuild is needed for split changes.

### `convergentwindows-main.qml`

This is the authoritative split state:

- `duo2PairA` / `duo2PairB` — the two split windows, left/top first.
- `duo2LastFocused` — which half receives the next replacement.
- `duo2SplitPairValid()` — keeps a known pair while either window is minimized.
- `duo2ReplaceFocused()` — replaces the focused half and starts enforcement.
- `duo2EnforceTimer` / `duo2EnforceTick()` — re-applies the target geometry for
  two seconds after replacement. This defeats a late client maximize.
- `run()` — mobile window policy. It refuses to maximize a window that belongs
  to the active split pair.
- `onWindowAdded()` and `onWindowActivated()` call replacement when a split
  pair exists or two half-geometry windows are found.

The slot is computed from the output geometry, not from the old window's
current frame. This was the key fix for apps that briefly became full screen.

### `TaskSwitcher.qml`

Owns the split button state and `duo2ApplySplit()` / `duo2ExitSplit()`. It no
longer runs its own stale-pair unminimize/reapply timer. The script owns that.

### `Task.qml`

`splitWithOtherWindow()` selects the other task and calls
`duo2ApplySplit()`. `activateApp()` no longer schedules its own unminimize; the
script unminimizes the peer after replacement.

## 6. Current split status

Scripted hardware tests on 2026-12-06 passed:

- Replace right half with Clocks — stayed right.
- Focus left, launch Text Editor — replaced left; Clocks stayed right.
- Focus right, launch Maps — replaced right; Text Editor stayed left.
- Minimize both, launch Showtime — right replaced; left peer restored.
- Minimize both, select Text Editor from recents — both halves restored.
- Launcher-like (`gtk-launch`) launch from the home screen — correct half.

However, the user still reported "still fullscreens sometimes" in the UI before
the last display freeze. The minimized-pair trust fix was then added and
deployed, but has not yet been confirmed through the touch UI. Temporary
`duo2dbg:` logging is still present to capture the next failure.

If it still fails, inspect:

```sh
journalctl --user -b --no-pager | grep -E 'duo2dbg|duo2split' | tail -100
```

The debug lines record:

- `added` — new window, pair validity, discovered split count
- `activated` — window activation, pair validity
- `replace` — new/old window and chosen slot
- `run-max` — the mobile policy maximizing a window
- `replace no-pair` — pair was lost before replacement

The most likely remaining cause is another activation-order path where both
pair windows are considered invalid before the new app is processed. Extend the
pair validity rules only with evidence from these logs.

## 7. How to deploy split QML changes

```sh
cd /home/felix/Documents/Projects/DUOLlinux/pocketblue-packages/surface-duo2/plasma-mobile-split
tar -cf - Task.qml TaskSwitcher.qml convergentwindows-main.qml | \
  ssh felix@172.16.42.1 'tar -C /var/home/felix/plasma-mobile-split -xf -'
ssh felix@172.16.42.1 \
  'sudo bash /var/home/felix/plasma-mobile-split/install-split.sh'
```

Then **reboot**. A KWin scripting unload/reload through D-Bus did not reliably
replace the built-in `convergentwindows` script, and the task-switcher effect
only reloads cleanly with a new session.

Do **not** use `systemctl restart gdm` while the Plasma session is running. It
left the old KWin alive without outputs and created a `Placeholder-1` screen.
Use a full reboot.

## 8. Build commands

On a native Fedora 44 AArch64 environment (the phone worked as a builder):

```sh
cd /home/felix/Documents/Projects/DUOLlinux
bash pocketblue-packages/scripts/build-duo2-pen-settings-rpm
# KWin build:
bash pocketblue-packages/surface-duo2/kwin/build-kwin-rpm.sh
```

The pen-settings RPM is noarch; it was built and installed successfully.

## 9. Charging workaround

The PC USB connection advertises `SDP`, and the charger firmware sometimes
limits input to 100 mA. At a 14% battery the phone then discharges at roughly
0.9 A despite reporting `Charging`.

Immediate fix:

```sh
sudo sh -c 'echo 900000 > /sys/class/power_supply/qcom-battmgr-usb/input_current_limit'
```

Check:

```sh
cat /sys/class/power_supply/qcom-battmgr-usb/input_current_limit
cat /sys/class/power_supply/qcom-battmgr-bat/status
cat /sys/class/power_supply/qcom-battmgr-bat/current_now
```

The boot service now sets the limit to `current_max` automatically. It is still
runtime-only across a physical replug. If this recurs, add a udev rule on
`SUBSYSTEM=="power_supply", KERNEL=="qcom-battmgr-usb"` that runs a helper to
apply `current_max`.

A wall USB-PD charger should negotiate a higher limit without this workaround.

## 10. Known blockers

### A. Display / compositor output loss

Intermittent failures:

- `Atomic commit failed: EACCES`
- `Atomic commit failed: EBUSY`
- `creating logical output for "Placeholder-1"`
- `There are no outputs - creating placeholder screen`
- screen appears frozen while KWin and apps are still alive

Earlier boots also showed an Adreno A660 GMU/GPU fence hang. The latest failure
was an output atomic-commit failure, not a GMU fault. This is currently the
largest blocker because it prevents reliable UI verification and looks like a
device freeze.

Recovery: reboot. After boot verify:

```sh
journalctl --user -b --no-pager | grep -E 'Tile group 1 is complete|Placeholder'
```

A good boot has `Tile group 1 is complete` and no `Placeholder-1`.

Do not treat `Atomic commit failed: EBUSY` as a KWin crash by itself.

### B. Boot sometimes lands in initramfs

The user has recovered physically through Project Mu. Keep a known-good boot
entry and avoid unnecessary reboots on a low battery.

### C. Split reliability not fully user-confirmed

The latest pair tracking and two-second enforcement pass scripted tests, but
the user's touch-UI test was interrupted by the display failure. The temporary
`duo2dbg:` logging is still in the installed QML.

## 11. Next steps, in priority order

1. Get a stable tiled boot (`Tile group 1 is complete`, no Placeholder).
2. Have the user reproduce the remaining split fullscreen case through the
   launcher and recents. Collect `duo2dbg` logs before changing code.
3. Remove the `duo2dbg:` logging once fixed or if it is no longer needed.
4. Investigate the `Atomic commit failed: EACCESS` / Placeholder path as a
   separate compositor/DRM issue. Do not mix it with split-screen changes.
5. Consider moving the `duo2-kwin-tiled` boot script into the repo; currently it
   only exists on the phone.
6. Add a udev-triggered USB current-limit helper so replug does not return to
   100 mA.
7. Optionally remove dead split code in `TaskSwitcher.qml`
   (`duo2ReplaceFocused`, `duo2PendingNewWindow`) after confirming nothing else
   uses them.

## 12. Rules of engagement

- Never overwrite `/etc/duo2-kwin-tiled/apply.sh` without preserving its
  existing KWin, split, pen-card and USB-current steps.
- Remember that `/usr` changes are lost on reboot unless the boot service
  reinstalls them.
- Keep the phone charging while doing long builds or tests.
- A display freeze does not necessarily mean KWin died; check process state and
  journal before rebooting.
- Do not use `systemctl restart gdm` as a reload mechanism.
- Do not rely on `kscreen-doctor` when the output is in Placeholder state; it
  dumped core in that state.
