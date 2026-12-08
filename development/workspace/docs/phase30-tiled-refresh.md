# Tiled refresh-rate selection

## Current result

Mutter r7 is installed. The user confirmed normal GDM/login and clean
interaction at tiled 60 Hz. The automatic return to 90 Hz completed at
13:55:15 CEST, preserving scale 2 and rotation 270. Kernel DRM state confirms
both active CRTCs at 1344x1892/90 Hz (254793 kHz), following the verified
two-CRTC 60 Hz state below. No warning-level kernel entries appeared since
13:52. The package rollback timer is inactive and the refresh-return timer
has fired. The user subsequently confirmed both screens remain clean after
returning to 90 Hz. Runtime tiled 90 -> 60 -> 90 switching is checked off in
Phase 30; r7 remains installed. This validates the tested session, not an
exhaustive topology/rotation or suspend matrix. The following notes preserve the test chronology;
earlier statements about pending deployment/timers are superseded here.

## Investigation and test chronology

September 11: resumed the deferred 60/90 Hz investigation after moving actual
FDE boot validation to Phase 33. Sleep drain remains paused.

The installed Mutter 50.4-r6 still accepts an output's preferred tiled CRTC
mode without comparing it to the requested reference. Thus a logical 60 Hz
mode can contain two 90 Hz CRTCs. This also makes unsupported refresh/mode
flag combinations appear valid. The current upstream main source retains
the same shortcut (read-only source check).

Candidate `match-preferred-tiled-mode.patch` retains preferred selection only
when refresh rate, refresh-rate mode and flags match, then uses the existing
matching loop. It does not change DRM TILE, display clocks, or saved layouts.

`python3 scripts/test-mutter-tiled-mode.py` compiles the exact two selection
functions against minimal data-only doubles. Unpatched source fails five
cases; patched source passes seven: requested 60 vs preferred 90, matching
preferred selection ahead of an equivalent earlier mode, VRR mode, flags,
unsupported refresh, non-tiled preferred fallback, and reverse 90 vs 60.
This focused test is not Mutter's full monitor/session suite and does not
prove that the earlier post-GDM black-screen regression is resolved.

The recipe is bumped to testing r7, preserving the r6 brightness/rotation/input
patches. The idle tux server baseline recipe matched byte-for-byte before
copying only the recipe and new patch. Build unit `duo2-mutter-r7` started;
no package deployed and no display mode changed on the phone. Require a
verified r6 rollback and further validation before replacing the compositor.

Build preparation hit missing aarch64 binfmt registration (kernel-only builds
did not need it). `pmbootstrap chroot -b aarch64 -- /bin/true` registered QEMU.
Reinstalled the buildroot's dbus/systemd/shared-mime-info/NetworkManager to
rerun failed scripts, then repaired cached busybox 1.38.0-r4 through a temporary
local APK index; apk reports zero remaining package errors. No server host
packages or phone packages changed. Compilation retry: `duo2-mutter-r7-build`.

Working rollback saved at `artifacts/builds/mutter-999950.4-r6.apk` and the
phone's `/var/tmp/mutter-999950.4-r6.apk`, SHA256
`2cc37a694ed8a8aea6b48b83f32d7fc6df2e44ebc1578e6aa5fe3fd2f1adf764`.
The installed schemas are r2; the candidate changes no schemas. Check runtime
dependencies before any installation, as the build uses refreshed edge repos.

Build completed successfully (7m43s) and produced the aarch64 candidate,
`artifacts/builds/mutter-999950.4-r7.apk`, SHA256
`0660dad8d0e4e06c3a9886c18d1ab0003c5d27be0f415cc27cce92824172670e`.
It is also staged in `/var/tmp` on the phone. An offline `apk add --simulate`
resolves only mutter r6→r7, with no other package changes. r6 is still installed.
The recipe disables the full Mutter suite; only the focused seven-case C
regression was run, not a full compositor integration test. Next obtain user
readiness for a rollback-protected GDM/login test at 90 Hz before attempting
temporary 60 Hz. Do not mark runtime switching fixed from build results.

With user readiness, installed r7 offline (only mutter changed) and restarted
GDM. GDM is active; initial journal check shows no new display-engine error.
`phase30-mutter-r7-rollback.timer` is armed for September 11 13:59:24 CEST:
it stops GDM, reinstalls verified r6, and restarts GDM independently of SSH.
Await physical login confirmation; do not forget to cancel the timer only
after confirmation or record its automatic rollback if it fires.

User confirmed normal login/both-panel appearance. Cancelled the package
rollback timer while r7 was still installed. Then temporarily requested tiled
60 Hz, preserving scale 2 and the current 270-degree rotation. Mutter now
reports 2688x1892@60, and kernel DRM state independently confirms **both**
active CRTCs at 1344x1892/60 Hz (169862 kHz), with no warning-level kernel
entries in the test window. User timer `phase30-refresh-return90.timer`
returns to 90 Hz after 120 seconds. Await physical interaction/corruption
confirmation and verify the return transition before marking switching fixed.
