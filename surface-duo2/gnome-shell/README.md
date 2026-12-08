# GNOME Shell lifecycle testing package

`surface-duo2-shell.spec` packages patches 0001, 0003, 0004 and 0005 as a
reversible GResource overlay. Patch 0002 remains here as rejected experiment
history; it is not an RPM source/patch. The RPM requires exactly Fedora
`gnome-shell = 50.5-1.fc44`; rebase before a Shell upgrade, never bypass this pin.
It is a testing integration, not a replacement upstream GNOME Shell build.

The `original-*.js` snapshots were extracted from Fedora's installed
libshell-18.so, SHA256
`5f59fa9e6c098053be2569233bd26f2a0f9cbc77b6484d2cba301c3894a46db6`.
Their hashes are checked in `%prep`. Upstream is GNOME/gnome-shell, version
50.5; the original GPL-2.0-or-later COPYING is included. The source RPM contains
the snapshots and selected patches so the overlay is rebuildable without the
phone or its proprietary firmware.

Build via `scripts/build-duo2-shell-rpm`; the builder validates the packaged JS
with both regression suites. Activation is by the packaged user-service
drop-in on the next graphical session, in both greeter and user Shell modes.
There are no service-restart scriptlets. Existing custom G_RESOURCE_OVERLAYS
settings need review before installation, because the unit sets that variable.
Remove the package and start a fresh session to restore original resources.

## Keyboard hotplug lifecycle candidate

This is a testing patch, not a demonstrated complete fix
for missed touches. It targets `js/ui/keyboard.js` extracted from the phone's
Fedora `gnome-shell-50.5-1.fc44.aarch64` library. Original file SHA256:
`df94e8906c6976734dd1b25581694f93c40fe8e38e23eaf8e3ea5f49305f9686`.

Observed after D6 removal/recreation during suspend recovery:

- KeyboardManager kept an input-device GObject after removal; later type reads
  produced disposed MetaInputDeviceNative errors. Cache only its type instead.
- Keyboard height notification remained connected when the keyboard actor was
  destroyed; later monitor/layout changes accessed a disposed Keyboard. Clear
  that connection on destruction and before replacing it after repeated shows.
- Event actor lookup could return null; return unhandled instead of calling
  `contains(null)` and throwing inside the unlock dialog's event handler.
- Cancel the keyboard rest timer when destroying the keyboard.

The patch deliberately does not change coordinate mappings, enable/disable the
OSK, discard valid touches, or add device-specific behavior. A callback leak or
null guard fix alone does not establish the cause of every ignored touch.

Local tests (pass the patched source path as the final argument):

```sh
node --input-type=module --check < keyboard.js
node tests/test_shell_keyboard_lifecycle.mjs keyboard.js
```

The focused mock tests pass on the candidate and fail on the installed original
at the null-target test. They do not simulate a complete GNOME/GObject session.
The keyboard candidate is now running in a reboot-volatile resource overlay on
the test phone after an approved session restart. Two guarded suspend cycles
passed physical touch checks, but this is not proof of complete input recovery.
Preserve the original library; do not patch it in place. Remove the overlay
configuration and start a fresh session to roll back. RPM packaging is now
available locally; deploying and testing the packaged image remains pending.

## Unlock-dialog teardown candidate

`0002-unlock-dialog-teardown.patch` addresses a separate observed stack:
`ScreenShield._completeDeactivate` destroys the dialog, `popModal` cancels a
swipe, and the tracker calls `_swipeEnd`. That updates the adjustment and invokes
`_setTransitionProgress` on disposed clock/prompt/button actors. Errors occurred
even when touch recovered successfully, so this is not established as the cause
of the earlier left-only input failure.

Use owner-tracked connections for tracker/adjustment callbacks and explicitly
disconnect them before tearing down the tracker or releasing the modal grab.
Cancel the adjustment's outstanding transition at the same point. Also scope
the lockdown settings callback to the dialog lifetime. Authentication decisions,
lock-screen policy and touch mapping are unchanged.

The candidate targets the same installed Fedora Shell library; its SHA256
matches the local extraction. The live trial was rolled back after recurrent
both-panel touch failures during a lock-only test. Causation is not established;
do not promote this candidate. The phone now retains only the keyboard overlay,
with unlockDialog.js renamed to a disabled backup following an approved GDM
restart. Original-dialog lock-only checks subsequently passed; post-resume
disposed-object errors still occurred. Causation of touch loss remains unproven.
Syntax, patch application,
and a focused mock regression pass; the original fails the regression. Tests do
not model actual Clutter disposal or authentication, so a live session test is
required and restarting the graphical session requires user approval.

```sh
node --input-type=module --check < unlockDialog.js
node tests/test_shell_unlock_lifecycle.mjs unlockDialog.js
```

## Alternative late-callback guard (runtime trial passed)

`0003-unlock-dialog-late-callback-guard.patch` is an **alternative to 0002**,
applied to the original extracted source, not on top of the rejected candidate.
It leaves tracker destruction, signal ownership and modal-grab handling alone.
Instead it marks the dialog as destroying, cancels the adjustment transition,
and rejects late animation/swipe-completion work that would access children or
call `grab_key_focus()` on the dying dialog.

The motivating observation is main.js pushModal receiving a disposed previous
focus on a later lock. `_maybeDestroyAuthPrompt()` can reacquire dialog focus
when stage focus is null, including when reached by a late swipe completion.
This is a source-supported explanation to test, not proven causation of touch
loss. The original source fails a focused model of late cancellation after
child disposal; the guard passes that case, queued completion, reentrant modal
cleanup, and unchanged normal swipe behavior. These tests still do not emulate
the whole native lifecycle or prove live reliability.

```sh
node tests/test_shell_unlock_focus.mjs unlockDialog.js
```

On 2026-10-01 the candidate was activated through a temporary resource overlay
after an approved GDM restart, together with the earlier keyboard candidate.
Two lock-only cycles, one guarded suspend/unlock, and a subsequent lock/unlock
passed physical touch checks in the same Shell session. The post-suspend
disposed-dialog and subsequent-lock stale-focus errors did not recur in these
captured windows. This is bounded validation, not proof of long-run reliability.
The D6 recovery helper is still required for the guarded suspend test and is a
separate kernel/transport workaround. No persistent packaging is enabled yet;
runtime overlays and the test recovery hook disappear on reboot.

## Network connection callback lifecycle (0.1-2 candidate)

Repeated resume logs on 2026-11-12 show `_onConnectionChanged` throwing because
its connection item is absent. The extracted Fedora network.js connects each
connection's `changed` signal to the device menu, but `_removeConnection` does
not disconnect it. Removing and re-adding also accumulates handlers. Patch0004
disconnects that menu owner's handlers on removal and tolerates an already
queued callback when no item exists. Normal connection updates remain intact.

The focused test executes the actual add/remove/change methods with a signal
model: original fails, patched passes removal, re-add, duplicate-add and late
callback cases. This does not establish the cause of lock-screen touch loss.
A fresh graphical session is needed to load the overlay; live validation is
pending. Both earlier keyboard and unlock guards remain in the payload.

## Cellular icon initialization (0.1-3 candidate)

Starting Shell while cellular is already connected calls NMModemDeviceItem's
icon getter from its base constructor, before `_mobileDevice` is initialized.
This produced signal_quality TypeErrors in both the original greeter and user
session. Patch0005 uses zero/unknown strength until the modem wrapper exists.
Normal signal updates remain connected and all signal levels retain their
previous icons. The extracted-getter regression fails on 0.1-2 and passes on
0.1-3 for missing/null wrappers, all signal levels and connection states.
Live validation requires a fresh session.
