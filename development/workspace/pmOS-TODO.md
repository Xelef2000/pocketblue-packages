# Surface Duo 2 — Full postmarketOS Port Checklist

Sleep/lid follow-up (2026-11-12): physical inward closure triggered deep sleep,
and opening woke through SLPI/IPCC before the backup alarm. The reported loss
of mobile data exposed two stock ModemManager bugs: an active multiplexed-bearer
count assertion on suspend and a netlink completion use-after-free on reconnect.
The native ARM64 1.24.2-3.fc44.duo2.2 backport includes upstream fixes
0edcb916ad2b7267caf73bbd9a31e46da0727a00 and
9317cbc4702c7d6283e42a498cd9812e19eeccf3. Both targeted regressions reproduce the
original failures and pass patched, including AddressSanitizer for netlink;
all 32 package tests pass. The patched daemon with quick-resume retained PID
11747 and zero restarts across logind-managed deep sleep, 08:25:17–08:25:58 UTC.
Input restored by 08:26:00, mobile data reconnected, and three pings bound to
qmapmux0.0 passed with zero loss. No failed services; Rust remains boot-enabled.

An earlier repeat was also affected by a separate Rust service-watch timeout
before suspend (08:12:56); automatic fallback had disabled Rust startup.
Both Rust workers and their boot selection were restored, and the subsequent
RTC cycle passed. This isolated service-watch timeout remains to investigate;
it is not evidence that the shortened controller reset interval failed.

Five binary RPMs and three SRPMs are built for faster input recovery, lid handling
and both modem fixes. Current input/modem overrides are runtime-only; automatic
lid sleep was restored to disabled after the physical trial. Patched physical
lid validation, repeated cycles, and permanent image deployment remain pending.
Evidence: artifacts/sleep-lid-20261112/, especially modem/duo2-2-live-result.log.

Sleep/lid development checkpoint (2026-11-12): the closed-end Hall sensor was
verified with physical close/reopen transitions, distinct from folded-back.
The new native libssc lid daemon in tools/duo2-lid supports observation and
EV_SW/SW_LID output; output is not yet enabled permanently. An RTC-backed deep
sleep completed with the Hall-only observer subscribed and wake IRQ 228
(pm8xxx_rtc_alarm). The input helper now counts CLOCK_BOOTTIME since successful
unbind toward the existing five-second interval. Recovery took 1.86 seconds
versus the prior 7.29-second logged baseline; both Rust workers returned active
with zero automatic restarts. All 29 lifecycle tests pass. Current helper
overrides are runtime-only and disappear on reboot. A physical lid trial then entered deep sleep on closure and woke through
SLPI/IPCC on opening before the backup RTC alarm. The user confirmed sleep/wake
but reported missing mobile data: stock ModemManager asserted in bearer counting
on PrepareForSleep, restarted, and reconnected about 16 seconds after wake.
Cellular-only pings subsequently passed. The matching upstream fix
0edcb916ad2b7267caf73bbd9a31e46da0727a00 is being backported; its focused
regression reproduces the old abort and passes patched. Lid output policy was
restored after the trial. Cellular suspend validation, repeat cycles and
permanent packaging remain pending.
Evidence: artifacts/sleep-lid-20261112/.

Packaged Rust input deployed and physically confirmed (2026-11-11): built and
installed surface-duo2-rust-input 0.1.0-2, input/resume 0.1-5, hardware-config
0.1-57 and mutter/mutter-common 50.5-1.fc44.duo2.1 through a verified whole-image
bootc update. Root and final OCI imports agree on composefs 82ad890059c6bb99…;
kernel, initramfs and DTB match the prior working image byte for byte. New boot
ID 692b44b8-f2cf-4b6c-8b8e-f2d31379a356 runs packaged pen and touch services
with zero automatic restarts at the final check, no failed units, enforcing SELinux, and vendor Mutter
mapped by GNOME. Exact package payloads, daemon hashes, unit paths, suspend
helper paths and read-only D6/profile preflight all pass. The user confirmed normal login, finger taps/drags and pen hover/drawing
on both screens, including alignment after rotation. Final automated verification
also passes with the logged-in GNOME session using vendor Mutter. Packaging
and deployment acceptance are complete; see physical-confirmation-verification.json
and physical-acceptance.json in the evidence directory below.

The new deployment retires eight matching local overrides, preserves runtime
profiles/calibration/history, and enables the vendor Rust target. Shared user
library trial files remain for old-root rollback; packaged user/greeter drop-ins
select vendor Mutter. The previous diagnostic root and both rescues remain
bootable. The inactive wake-policy image was hash-verified and archived to /var
before reclaiming its ESP space. No data partition was flashed.

Earlier in this session, a separate Adreno translation fault/GMU timeout had
stalled normal reboot. After the user's forced restart, slot A was found
unbootable with zero retries; set_active a restored eligibility without flashing.
Those GPU and slot-success issues are separate from the packaged pen guard.
Evidence, six RPMs, source RPMs, image audit, migration logs and rollback plan:
artifacts/touch-re-work/input-deployment-20261111/. Validation includes 61 Rust
tests, 25 sleep-helper tests and four offline migration checks.

Rust input RPM candidate built (2026-11-11): added an offline source-bundle
builder and surface-duo2-rust-input 0.1.0-1 ARM64 RPM/SRPM. Locked vendored crates,
small packet regression fixtures and source checksums are included; private
calibration and runtime profiles are provisioned separately. Launchers now accept
configured profile/calibration/history paths while preserving local defaults.
Vendor units retain the tested ordering and failure fallback. Installation has
no service-switching scriptlets and does not enable the Rust target.

All 61 staged Rust tests passed. Extracted binaries are static AArch64; touch
read-only preflight and pen one-second non-emitting calibration/startup check
passed on the Duo. The idle pen check contained no pen frames. Live PIDs 864/865
remained active with zero restarts; no RPM was installed. Artifacts:
artifacts/touch-re-work/rust-input-package-20261111/. Packaged Mutter and image
integration, including migration of local /etc units, remain follow-up work.

Input lifecycle and tablet fixes packaged (2026-11-11): built Fedora 44
noarch binary/source RPMs for surface-duo2-input 0.1-5 (including its resume
companion) and surface-duo2-hardware-config 0.1-57. The former preserves Rust
or original reader ownership through suspend; the latter classifies the combined
pen as Display;System without changing geometry. All 29 input tests and six
provenance tests passed. Extracted RPM helper/profile bytes match the tested
sources. Archived r55 reference files remain unchanged.

Artifacts and checksums: artifacts/touch-re-work/input-packages-20261111/.
These RPMs are staged, not installed into the live immutable image. The Duo
continues using the equivalent local helper/profile overrides; its Rust target
and both services are active, boot-enabled, with no failed units at verification.
Rust daemon and Mutter packaging remain separate work. Fresh-session automatic
pen association without the explicit tablet-output setting is still unverified.

Pen rotation mapping corrected and confirmed (2026-11-11): user
confirmed reboot recovery but reported pen coordinates did not follow rotation,
while touch did. Live Mutter InputMapping returned "Device is not mapped to any
output" for pen event8. The libwacom profile used Display integration only;
Mutter's exact 50.5 source gives built-in-monitor matching to System-integrated
digitizers, whereas unmatched touchscreens have their own built-in fallback.

Set Felix's tablet output for 045e:0c20 to the current tiled monitor identity
[MSH, Surface Duo 2, DUO2-TILED]. Mutter immediately reported a valid monitor
rectangle. Updated the package profile to IntegratedIn=Display;System and
installed a persistent /etc/libwacom override. A fresh libwacom query confirms
both integration flags. No daemon or GNOME restart, coordinate rescaling or
hinge compensation was introduced. Existing libwacom legacy dimension warnings
remain; the loaded values convert to 178x127 mm. User confirmed correct pen hover/drawing after rotating and rotating back,
including inner-edge alignment on both screens. Automatic association from the
updated profile alone has not yet been tested in a fresh session. Evidence: `artifacts/touch-re-work/pen-rotation-20261111/`.

Automatic Rust startup after reboot verified (2026-11-11): normal reboot
changed boot ID to `626fd3b4-4fc2-476c-a543-685bae1e9037`. Both dedicated Rust
daemons started at 15:51:54 UTC without manual service startup, remained running
with zero restarts, and the original input target stayed inactive. No failed
systemd services were reported. The new desktop (GNOME PID 2731) maps the Mutter
guard and touch reports arrived from both receivers without timeout releases.
User confirmation of visible touch/pen behavior is pending. This verifies startup
after a normal reboot, not a complete power-off cold boot.
Evidence: `artifacts/touch-re-work/rust-boot-20261111-01/`.

First Rust deep-suspend cycle recovered (2026-11-11): RTC alarm armed for
30 seconds; kernel logged deep entry at 15:42:42 and exit at 15:43:13 UTC on the
same boot. Updated helper rebound D6 and completed restoration at 15:43:20,
cleared its state file and restarted both Rust daemons. Post-resume touch and pen
reports arrived from both receivers, with zero touch timeout releases. Patched
GNOME PID 42792 remained unchanged. User confirmed touch, pen and return to finger input work as expected on both
screens after waking. This single-cycle functional suspend/resume check passed.
One spi_hid raw-request-in-unready-state warning occurred during kernel device
recreation before the Rust daemon startup; D6 subsequently reported ready.
Rust remains active and boot-enabled. Cold boot, repeat-cycle and long-duration
suspend validation remain open; this single cycle does not establish them.
Evidence: `artifacts/touch-re-work/rust-suspend-live-20261111-01/`.

Rust-aware suspend recovery installed (2026-11-11): the packaged D6 sleep
helper only tracked original iptsd services, so it would miss the active Rust
pipeline. Updated the existing lifecycle helper to snapshot either pipeline,
reject mixed saved/active groups, stop all active or deactivating readers before
rebind, and restore the saved Rust target (or partial workers in pen/touch order).
Original recovery, the sensor-proxy restart and retained failure-state behavior
remain covered. All 25 tests pass on host and the Duo, including six new Rust
and shutdown-order cases.

Installed the helper under `/usr/local/libexec/duo2-rust-input/input-sleep` with
scoped systemd suspend/resume overrides; the package source is updated for future
builds. Effective unit commands and systemd verification pass. Read-only preflight
identifies the Rust target plus both daemons and sensor proxy, D6 bound/ready,
no unfinished recovery, and an available RTC wakealarm; current mode is deep.
No actual suspend or rebind was performed. Rust input and GNOME PID 42792 remain
active. A readiness-gated real suspend/RTC-wake test is next; cold boot also
remains untested.
Evidence: `artifacts/touch-re-work/rust-suspend-20261111/`.

Rust touch and pen are now the default (2026-11-11): combined Rust input
survived a normal logout/login with the Mutter guard mapped by both greeter
(PID 41396) and desktop (PID 42792). User confirmed expected input behavior.
Finger input was recorded at login; pen frames on both receivers were recorded
after login, so pen specifically on the greeter is not independently established.
The retained controller flag cleared when finger input resumed after pen use;
zero touch timeout releases occurred. The four-minute trial restored originals
successfully before final promotion.

Enabled `duo2-rust-input.target`, removed the original target's multi-user boot
link, and started both continuous daemons. Both emitted startup records and remain
active; there are no pending trial restore timers. Originals remain installed and
are restored, including their boot link, if either Rust service fails. Scoped
Mutter overrides remain installed for Felix's user shell and the GDM greeter.
Current touch SHA-256: `90abb375f5a26577f3eb6b873e755042502c6882168c2f3bc65c8ce51dc5bb54`.
Current pen SHA-256: `2b89000fd0c669818a48461aaa9a0c70f832c4f073f3c8ec7593733128b1cd03`.

Limits: boot enablement verified but no cold boot performed; full suspend/resume
untested; folding still leaves both displays enabled. Firmware-only coordinates
and full spatial palm/posture integration are not completed by this switch.
Manual recovery: `/usr/local/libexec/duo2-rust-input/rollback` (root).
Evidence: `artifacts/touch-re-work/combined-greeter-20261111-01/`.

Folding and display-off recovery passed (2026-11-11): user confirmed Rust
touch and pen worked through folding, reopening, and display-off/unlock. Crucially,
folding currently leaves both displays enabled; this does NOT validate display
disabling or true single-screen routing. No kernel/systemd suspend entry or exit
was observed, so full suspend/resume remains untested. Touch logged no timeout
releases; patched GNOME PID 20886 remained unchanged. Triggered the planned restore
early after feedback; original workers were fully active at 07:21:46 UTC and the
remaining timer was cancelled.

Staged the same Mutter guard specifically for `org.gnome.Shell@gdm.service` in
`/etc/systemd/user` for the next greeter session, leaving the current desktop alone.
Updated the guarded rollback to remove both exact matching trial snippets. Greeter
library mapping and input remain unverified; another normal logout/login is needed.
Evidence: `artifacts/touch-re-work/combined-posture-20261111-01/`.

Combined visible input passed (2026-11-11): corrected service ordering started
both Rust daemons successfully. The user confirmed finger input, pen hover/drawing
and return to fingers worked as expected on both screens. Across the three-minute
trial, touch logged zero timeout releases, processed both receivers and skipped
7,038 shared-ID pen packets. Pen contact reports were recorded on both receivers.
Patched GNOME PID 20886 remained unchanged; no kernel warnings were logged.
The independent timer cleanly stopped both Rust services and restored all original
workers. Rust remains disabled/inactive; original input remains boot-enabled.
This passes combined flat-screen input and timed restoration, not folded-screen,
sleep/wake, greeter or boot validation. Those gates remain before permanent
activation. The earlier timeout cause remains an inference despite zero releases
in this revised trial.
Evidence: `artifacts/touch-re-work/combined-visible-20261111-02/verification.json`.

Combined start ordering corrected (2026-11-11): the first combined visible
attempt stopped before the gesture cue. Rust touch correctly refused a still-
stopping original worker. Conflicts alone did not order shutdown before startup;
added explicit After dependencies on the conflicting original workers to both
Rust services. Real failure fallback restored all original input services and
kept patched GNOME PID 20886 running. Cancelled the unused three-minute rollback
timer after restoration; no physical combined-input validation occurred.

A stricter dummy lifecycle test with slow original-worker shutdown and startup
state assertions passes for touch failure, pen failure and deliberate stop.
Fallback now explicitly recreates the original multi-user dependency using
add-wants, because the image target has no Install section. Updated units and
rollback are staged and verified; Rust target remains disabled/inactive. Another
readiness-gated trial is needed.
Evidence: `artifacts/touch-re-work/combined-visible-20261111-01/` and
`artifacts/touch-re-work/combined-runtime-20261111/lifecycle-ordering-check.log`.

Patched user session verified (2026-11-11): after user authorization, requested
normal logout through gnome-session-quit; GDM was not restarted. The subsequent
login started GNOME PID 20886, whose maps confirm the candidate
`/var/usrlocal/lib/duo2-mutter-proximity-20261111/libmutter-18.so.0` is loaded.
Original input workers remain active; combined Rust target remains inactive and
disabled. This verifies loading the fix, not yet combined-input stability.
Evidence: `artifacts/touch-re-work/combined-runtime-20261111/patched-session.log`.

Combined runtime implementation staged (2026-11-11): user reported the visible
Rust touch pipeline felt much better. The four timeout releases remain causally
unproven; removed synchronous systemctl from the input loop and moved stale-contact
release until queued input is drained. Added bounded asynchronous pen-health checks,
timeout event diagnostics, and continuous `--daemon 0` mode while keeping bounded
trial modes. No tracking profile or geometry changes.

All 13 library and two health-check tests pass on host and ARM64; strict all-target
Clippy passes. Device check mode passes and daemon mode refuses competing original
workers. A separate Rust input target, two dedicated daemons and complete-group
failure fallback are staged disabled/inactive. Dummy systemd units on the Duo
verified touch failure, pen failure and intentional-stop behavior without changing
real input services. The new daemon has not yet had a visible gesture trial.
Touch SHA-256: `90abb375f5a26577f3eb6b873e755042502c6882168c2f3bc65c8ce51dc5bb54`.
Pen SHA-256: `2b89000fd0c669818a48461aaa9a0c70f832c4f073f3c8ec7593733128b1cd03`.

The scoped user-shell Mutter guard override is configured for the next login;
current GNOME PID 2686 still maps packaged Mutter. No logout, GDM restart or
input takeover was performed. Original input remains active and boot-enabled.
Need user logout/login, verification of patched library mapping, then combined
physical input validation and production lifecycle checks before boot promotion.
Login-screen, posture and suspend/resume validation remain open.
Evidence: `artifacts/touch-re-work/combined-runtime-20261111/`.

Visible Rust touch trial completed (2026-11-11): the readiness-gated 90-second
trial with original iptsd pen exited successfully and automatically restored all
original workers. GNOME PID 2686 remained unchanged; no kernel warnings were
logged during the trial. Receiver output counts were 3,121 and 1,902 reports.
Two protective timeout releases occurred per receiver (four total): the runtime
released active contacts after >100 ms without processed receiver output. Their
cause and visible impact remain unresolved. No raw input/event capture was taken
for this trial. User feedback on mapping, inner edges, multitouch, interrupted
drags and current responsiveness is pending; do not mark visible validation
complete or promote to production yet.
Evidence: `artifacts/touch-re-work/touch-original-pen-visible-20261111-01/`.

Visible touch-only trial staged (2026-11-11): the user confirmed the preceding
90-second isolated check stayed responsive. A separate, inactive
`duo2-rust-touch-original-pen-trial.service` now stages the validated touch binary
with the original iptsd pen implementation. Its launcher checks all workers,
requires the original pen ExecStart and validates the profile before takeover.
It stops the complete input target, starts original pen, then runs Rust touch
for 90 seconds. ExecStopPost restores the complete original group; systemd caps
the runtime at 120 seconds. The earlier combined Rust-pen trial is unchanged.

Shell syntax, device systemd unit verification and read-only launcher preflight
pass. The staged binary matches SHA-256
`9efda3433cbf74fe5e2de6c070ba4f24920a19e3fa884b2e7001e1cf9f7e29e0`.
The new unit remains inactive/static; all original workers and GNOME PID 2686
remain active. No GDM restart or compositor override was applied. Visible
mapping, multitouch and this new trial's restoration still need a readiness-gated
live test. Keep the pen away during the first visible touch-only check.
Evidence: `artifacts/touch-re-work/touch-original-pen-trial-20261111/staging-check.log`.

Isolated pen suppression/resumption passed (2026-11-11): the 90-second
finger/pen/finger check completed without decoder errors. Rust skipped 2,463
shared-ID pen packets; progress samples show pen suppression, then both receivers
resuming finger processing after the pen was moved away. All diagnostic contact
sequences closed cleanly, with no orphan events or timeout releases. Original
input services remained active and GNOME PID 2686 was unchanged. This validates
the isolated touch path alongside original iptsd pen; it does not validate visible
Rust touch behavior or the combined Rust pen/touch production stack. The corrected
candidate remains staged in `/var/tmp`; no takeover or session restart occurred.
Evidence: `artifacts/touch-re-work/touch-pen-gate-20261111-03/verification.json`.

Isolated touch/pen retry (2026-11-11): corrected routing completed a 35-second
live diagnostic, skipping 3,772 shared-ID pen packets without a decoder failure.
Progress samples show a pen block, resumed finger processing on both receivers,
and a later pen block. All recorded touch contacts released cleanly; no timeout
releases or contact-sequence errors were observed. The recording ended during
the later block, before the final cued finger phase: final resumption is still
unverified. Original input services stayed active and GNOME PID 2686 was
unchanged. This was isolated-seat output, not a visible Rust takeover.
Evidence: `artifacts/touch-re-work/touch-pen-gate-20261111-02/`.

Touch shared-ID routing checkpoint (2026-11-11): the isolated live check
stopped early with an unsupported auxiliary section at offset 12. Finger events
were recorded before failure, but pen suppression/resumption was not validated.
The exact failing live frame was not captured. Saved pen recordings reproduce
the error: pen and extended touch packets share report IDs 0x0b/0x3d.

The touch runtime now decodes valid touch first, then skips structurally recognized
pen windows with a positive pen marker. Unknown/malformed packets still fail;
isolated diagnostics now preserve a failing frame for investigation. Strict touch
decoding is unchanged. Host and ARM64 agree on 9,860 routing cases: 6,360 pen,
1,982 unchanged touch and 1,518 malformed cases. All 13 library tests pass on
both architectures, strict all-target Clippy passes, and ARM64 check mode passes.
The corrected candidate is staged only at `/var/tmp/duo2-touch-pen-gate-trial`
(SHA-256 `9efda3433cbf74fe5e2de6c070ba4f24920a19e3fa884b2e7001e1cf9f7e29e0`).
Original input services and GNOME PID 2686 remain active with packaged Mutter;
no session restart or production Rust takeover occurred. Another isolated live
check needs user readiness. Evidence:
`artifacts/touch-re-work/touch-pen-gate-20261111-01/`.

Recovery verified (2026-11-11): user confirms logged in after physical restart.
New boot ID `e6241bdc-23d6-4d0f-984f-7efdcacfb11e`; GNOME user PID 2686 is
running with packaged Mutter, and GDM plus original iptsd left/right/pen services
are active. The candidate library override is absent. No further session restart
or emitting Rust takeover has been performed. See
`artifacts/mutter-proximity-fix-20261111/recovered-boot.log`.


Recovery checkpoint (2026-11-11): the authorized GDM restart did not reach a
working login screen. The user reports a black screen. Two greeter GNOME
processes were blocked in kernel `rpm_resume -> adreno_get_param -> drm_ioctl`,
both mapping the original `/usr/lib64/libmutter-18.so.0.0.0`. The previous user
shell was aborted after its stop timeout; no patched user session was verified.
The scoped candidate override has been removed and a normal reboot requested
to recover the GPU. Original iptsd input services remained active before reboot;
Rust emitting trials stay inactive. This does not establish that the candidate
library caused the GPU stall. See `gpu-recovery.log` and `login-problem.log` in
`artifacts/mutter-proximity-fix-20261111/`. Recovery confirmation is pending.


Activation checkpoint (2026-11-11 local, 23:44:35 UTC November 10): after
explicit user readiness, installed the staged library-path override only for
Felix's `org.gnome.Shell@user.service`, reloaded user units and restarted GDM.
GDM and the original iptsd left/right/pen services are active. User login and
verification of the mapped patched library are pending. Rust emitting trials
remain inactive. Evidence: `artifacts/mutter-proximity-fix-20261111/activation.log`.


Validated crash fix and pipeline checkpoint (2026-11-11): the real Mutter
50.5 proximity-out regression SIGSEGVs without the guard and passes with it,
including the optimized ARM64 build run on the Duo against installed libraries.
The candidate library SHA-256 is `5601f67c0fe47392f2e050bb08b67c914c4e35508fc7dae67a635b8f7e27363e`.
It is staged at `/usr/local/lib/duo2-mutter-proximity-20261111`, with a scoped
user-shell override and rollback script staged alongside it. No active override
has been installed and GNOME PID 47614 is unchanged. Loading it requires one
logout/login before another visible Rust pen/touch trial; live stability remains
unverified. The preceding event sequence is still unknown.

The Rust touch trial now rejects competing emitters/original touch workers
before HID or uinput access. Both ARM64 refusal paths and read-only check mode
passed; its updated binary is staged in the inactive trial service. Original
iptsd pen and touch remain active. Production touch, firmware-only coordinates,
posture and full live validation remain unfinished.
Evidence: `artifacts/mutter-proximity-fix-20261111/`.


Latest visible pen trial (2026-11-11 local): the user confirmed hover, drawing
and finger touch worked, but GNOME crashed to login and they logged in again.
The core confirms a Mutter 50.5 null-tablet dereference on proximity-out from
the virtual Duo pen. The preceding event sequence is still unknown. Original
iptsd pen and both touch workers are active; emitting Rust trials remain paused.
A defensive source patch is prepared but has not been built or deployed.
Evidence: `artifacts/touch-re-work/pen-envelope-visible-20261111-01/analysis.md`.


Current recovery checkpoint (2026-11-10): the user confirmed login after an
authorized GDM restart. Original iptsd touch and pen workers remain active.
The pen-envelope failure is reproduced by 30 valid extended touch packets using
shared report IDs 0x0b/0x3d. Corrected content routing passes 142,378 cases on
host and ARM64, preserving all 142,258 pen payloads from seven recordings;
46 library tests and strict Clippy pass. A read-only 10-second idle shadow passed.
The corrected daemon passed a 30-second live finger/pen shadow (5,300 frames,
no errors). It is staged only; visible pen reactivation awaits readiness.
Visible Rust trials remain paused. See [pen-manager-runtime.md](docs/pen-manager-runtime.md).

Latest touch Rust checkpoint (2026-11-10): the composed packet/detector/firmware/
tracker pipeline matches all 356,788 raw packets and 178,432 output frames from
19 recordings on host and ARM64, including clean startup. The detector and
full tracker retained-state comparisons also match on both architectures.
A live shadow recording exposed independent Linux receiver cycles; a separate
adapter now replays all 1,255 captured heat packets exactly against isolated
reference engines (796 contact reports). Gap-free per-panel mapping and type-B
slot handling pass offline checks. Live output, pen/posture coordination and
production controller/fallback integration remain unfinished. A second live
shadow check passed 1,978 frames exactly, and a bounded 60-second visible trial
failed: the user reported no touch during the trial or after its initial rollback.
The full original input target was restarted and the user confirmed touch works
again. An isolated ARM64 replay subsequently passed kernel/libinput transport
(1,978 frames; 73 balanced down/up events) without changing the working services. The live isolated output check also passed (2,492 frames; 68 balanced down/up
events) while original workers stayed active. The trial lifecycle/rollback has
been corrected. A second visible window verified device registration and
restoration, but the user missed its input window; physical validation is still
pending user feedback from a third visible trial: 1,032 frames reached the
Rust path and libinput accepted 76 balanced touch contacts without protocol
errors; original services were restored. The user reported a display interruption
and insufficient time to judge behavior, so this trial remains incomplete.
GNOME stayed alive and answers D-Bus; no core dump or GPU fault was found in
the checked window. Visible trials are paused pending diagnosis. See [touch-rust-runtime.md](docs/touch-rust-runtime.md).

Latest Rust integration checkpoint (2026-11-10): the persistent Rust pipeline now
owns parser, processing, postprocessing and report queues from an unseeded startup
template. All seven complete recordings match the independent reference on both
host and the Duo's ARM64 CPU: **142,258 accepted frames / 199,160 windows**, with
no replay errors. Native calibration selection covers all processing stages.
The Linux daemon supports isolated receiver state, pen ownership, existing tablet
axes and pen-history persistence. A fresh 30-second shadow capture passed with
10,378 frames and 5,792 reports across both receivers; 70 mid-recording startup
checks also passed. An earlier shadow attempt failed an antenna-window bound
and remains unexplained. Executables were moved to `/usr/local/libexec` after
systemd denied execution from `/var/lib`; launcher and rollback execution were
then verified. **Corrected Rust is now the active pen service**. Native panel
extents are mapped independently to the two halves of Linux's gapless desktop.
The user confirmed both inner edges are reachable and aligned during the new
trial; logs confirm contact on both panels and over 12,000 selected reports.
The timed rollback is cancelled; automatic failure fallback remains enabled.
The captured startup missing-bounds failure is fixed by waiting for section 93
before processing position windows. All seven host replays remain exact; the
ARM64 failure/recovery regression, 45 library tests and strict Clippy pass. Final
build is installed and service-restart verified; reboot validation, general edge
jitter and long-term stability remain open. Evidence and limits are in
[pen-manager-runtime.md](docs/pen-manager-runtime.md).

Earlier checkpoints below describe the incremental reconstruction and validation;
the latest integration status above supersedes their pending implementation items.

Current input work (2026-11-10): bounded offline pen reconstruction is integrated.
Standalone replay matches all seven eligible saved recordings: 142,327 frames,
199,229 processing windows and exact report bytes, without native execution or
ELF loading. All seven also pass exact whole-result replay on the Duo under
aarch64 Python 3.14.7. Six cases replay slower than recorded duration; performance
and live initialization/transport remain open. Rust is the live-core direction;
the first model-evaluation component passes 132,552 cases across 24 models
bit-for-bit against Python on both x86_64 and the Duo. Signal/history now pass
39,157 differential cases and pressure passes 24,300 cases on both architectures.
Rust model/signal/pressure substitution matches all seven full saved replays; the integrated
pressure-enabled ARM64 bridge matches a 1,000-frame prefix. Retained speed now
passes 20,000 state updates, pressure-entry history 100,000 actions and section
decoding 2,100 actions on both host and ARM64. Full speed-enabled corpus replay
and the combined section/retained-state ARM64 prefix match exactly. Pressure
interpolation/exit passes 40,000 actions on both architectures. Native adaptive
alpha/IIR/filter selection/blending now passes 90,000 actions and Kalman passes
40,000 retained-state updates on host and ARM64; the combined ARM64 1,000-frame
replay matches exactly. All seven full combined
model/signal/pressure/speed/entry/section/interpolation/position/Kalman replays
match exactly. Offset/jitter correction now passes 100,000 differential actions
and edge/coarse-fine geometry passes 33,072 cases on host and ARM64. All seven
full combined replays match exactly, including 7,906 edge conversions. ARM64
speed-pause and multiedge prefixes also match; the latter exercises 23 edge
conversions. Angle smoothing/gap handling and report interpolation/mode state
now pass 126,528 checks on host and ARM64; retained pressure smoothing passes
90,000 updates and now participates in replay. The final combined angle/report
corpus matches all seven recordings exactly, including 12,106 clock reads.
Speed-pause and multiedge ARM64 prefixes match, with 335 clock reads in the latter.
Triangle/method-transition and retained interpolation corrections now pass
100,000 differential checks on host and ARM64. The combined full corpus still
matches all seven recordings exactly (46,085 triangle calls and 94,369
retained corrections); the ARM64 multiedge prefix also matches exactly.
Report interpolation scheduling, track transitions, border prediction and outbound
report generation now run natively in offline replay. All seven combined
recordings match exactly; 165,000 new state/graph checks match host and ARM64.
Supporting state, track-input preparation, distance/zero-force postprocessing,
feature construction, centroids, hover policy and solver transfer now have native
ports with host/ARM64 validation. Digital (Hasta/post/legacy) decoding adds 180,000
exact stateful actions on each architecture; processing setup/reset adds 20,000.
Centroid/hover full host replays pass all seven recordings; larger supersets are
being validated. ARM64 sin/cos and coarse-angle leaf outputs have small (1–2 word
step) differences, while their integrated multiedge prefix outputs match exactly.
Signal/manager orchestration, live
initialization and Linux event output are not yet complete/deployed. Rust HID framing passes 3,854 cases on both architectures; the staged
read-only observer also passes its active 30-second Linux capture: 5,794 pen
frames across both panel families, exact Python framing agreement and zero
worker restarts. Offline cold-state Rust/Python section checks also match all
5,794 live frames (11,588 actions), with separate panel states and zero errors.
The user reports normal Linux hover/drawing with persistent
edge/corner shakiness; the observer did not change input processing.
A user-reported crash/reboot preceded this capture; its cause
is still unknown. Full Rust processing
and live integration remain pending. Private initialization/model/calibration fixtures remain required;
the older pause capture's unsupported DFT selector and live Android discrepancies
remain explicit exclusions. Live Linux integration and precision validation are
still open. Linux restoration over USB is complete. The saved partition layout, root, ESP and Project Mu are restored. Full readback
hashes and lengths match all three backups exactly, and the GPT matches the saved
Linux layout. Initial boot stalled with repeating charger logs; the diagnostic
entry with loglevel=3 booted successfully in 61 seconds. USB SSH, expected kernel
and root digest, both display connectors and all three input workers pass.
Diagnostic entry remains the default; original config is backed up. Touch on both panels and login are now confirmed after a brief recovery delay.
Pen also feels normal per the user. Restoration is complete; the initial boot
stall and brief touch delay remain unresolved reliability issues. See
[the current input checkpoint](docs/input-android-roundtrip.md#current-offline-checkpoint--2026-11-09)
and [pen runtime evidence](docs/pen-manager-runtime.md).

## Phase 0 — Preserve Android and establish recovery

* [x] Record exact Surface Duo 2 model, firmware version, bootloader version, and Android build
* [x] Unlock the bootloader
* [x] Confirm `fastboot` and `fastbootd` access
* [x] Dump the partition table
* [x] Back up all recovery-relevant partitions (excluding `userdata`; matching stock OTA retained for `super`)
* [x] Back up `boot`
* [x] Back up `vendor_boot`
* [x] Back up `dtbo`
* [x] Back up `vbmeta`
* [x] Back up modem-related partitions
* [x] Back up persist/calibration partitions
* [x] Save the original Android DTB/DTBO
* [x] Extract the Android kernel command line
* [x] Extract downstream device trees with `dtc`
* [x] Attempt Android `dmesg` capture (SELinux restriction recorded)
* [x] Attempt regulator/clock/debug capture where accessible (debugfs restriction recorded)
* [x] Save I²C/SPI device enumeration
* [x] Save DRM/input/IIO enumeration
* [x] Save audio topology/configuration files
* [x] Save Qualcomm firmware partition images
* [x] Document and test a known-good recovery path to stock Android

---

# Phase 1 — Development environment

* [x] Build current mainline Linux for ARM64 (v7.2-rc7, LLVM)
* [x] Build the existing `sm8350-microsoft-surface-duo2.dtb` (mainline v7.2-rc7)
* [x] Set up `pmbootstrap` (v3.11.1; pmaports checkout configured)
* [x] Create a local postmarketOS device package (`device-microsoft-surface-duo2`)
* [x] Set up reproducible kernel, Project Mu UEFI, and U-Boot builds (Project Mu Zeta RELEASE build verified in `db_mu --clean-path`; `SM8350_EFI.fd` SHA-256 `19d132be90382463683a29fe4761288fcaf24d26f366485960ddb58fbc145032`)
* [x] Enable useful kernel debugging options (debug fragment: debug info, frame pointers, dynamic debug, pstore, KGDB)
* [x] Establish fast boot-image deployment (temporary `fastboot boot` is the only Phase 1 deployment method; no persistent flash)
* [x] Establish reliable retrieval of logs after failed boots (ADB recovery/TWRP collector captures dmesg, pstore, properties, and logcat)
* [x] Investigate UART/debug connector availability (no public Duo 2 UART/debug connector confirmed; use USB ADB and UEFI console pending hardware evidence)
* [x] Keep known-good boot images available (Phase 0 verified partition backups; verifier script provided)

---

# Phase 2 — Project Mu UEFI boot stage

Use the existing Project Mu Surface Duo 2 (Zeta) UEFI implementation as the
development boot layer. Android's boot partition starts the Project Mu `uefi.img`;
UEFI then loads independently replaceable EFI payloads. Do not make a direct Linux
Android boot image the standard development path.

* [x] Pin and document the Project Mu source revision and UEFI release used
* [x] Confirm Android boot-image format, header version, and partition constraints
* [x] Build `Platforms/SurfaceDuo2Pkg` and the Zeta `uefi.img` reproducibly
* [x] Confirm the required BootShim and Secure-Boot/No-Secure-Boot variant
* [x] Test Project Mu only with `fastboot boot` before any persistent flash
* [x] Package and boot Project Mu reliably from the Android `boot` partition
* [x] Preserve AVB and unlocked-bootloader requirements (unlock state retained; stock `boot_b` untouched)
* [x] Verify UEFI shell, framebuffer, and serial/USB-visible console (UEFI framebuffer handoff works; visible output is unstable and tracked in Phase 8)
* [x] Verify UFS, USB, memory map, and reserved-memory handoff in UEFI
* [x] Decide and document the EFI System Partition layout and update procedure
* [x] Load the mainline Linux EFI stub independently from UEFI
* [x] Load DTB and initramfs independently from the EFI System Partition
* [x] Pass a clean kernel command line through the EFI boot entry
* [x] Verify ACPI/DT handoff and reserved-memory details do not break Linux
* [x] Add a boot menu with a known-good Android/UEFI recovery fallback
* [x] Add persistent UEFI-visible boot diagnostics
* [x] Document kernel, DTB, initramfs, and UEFI update paths separately
* [x] Evaluate systemd-boot and GRUB as the pmOS EFI boot manager (systemd-boot selected)

### Milestone

* [x] **Qualcomm bootloader → Android boot.img → Project Mu UEFI → independently replaceable EFI-stub Linux + DTB + initramfs**

Current deployment notes: Project Mu source is pinned at `8303ea1604f3be4167836dfb21f57634db158882`.
The verified No-Secure-Boot `uefi_nosb.img` is persistently installed in `boot_a`, while
the stock `boot_b` image remains untouched. The internal UFS GPT reserves `sda8` as a
2 GiB FAT32 ESP (`PMOS_EFI`) and `sda9` as the remaining ext4 pmOS root partition.
Original GPT headers and layout are retained in `artifacts/phase2-gpt-20260814/`.
Do not put a raw kernel at `EFI/BOOT/BOOTAA64.EFI`: a failed automatic EFI-stub boot
consumes the Android A/B retry count. Use a boot manager and a complete initramfs instead.

This becomes the standard development path before substantial device enablement work.

Mainline boot validation: UFS root on `sda9` mounts successfully and the mainline
initramfs brings up a USB NCM gadget. The host receives `172.16.42.2/24` and can
ping pmOS at `172.16.42.1`; OpenSSH is reachable there. This requires the QMP combo
PHY and the SM8350 Synopsys Femto-v2 high-speed PHY to be built in, not as modules.

Known recovery-path issue: `sudo reboot bootloader` from pmOS does not always
leave the device USB-enumerated as Fastboot. The persistent UEFI and untouched
stock `boot_b` still provide recovery, but this transition needs investigation
before treating it as an automated deployment step.

Stock Android currently is not a runnable reference environment: selecting
slot B or temporarily booting the retained original `boot_b.img` returns to
Fastboot. No stock partition was flashed; slot A remains the working pmOS path.
The locally built downstream Android-common 5.4 kernel likewise is not usable
through the Project Mu EFI path; its ESP test was restored from TWRP and the
known-good mainline kernel booted again.

---

# Deferred workstream — Upstream U-Boot port

Deferred by project decision: Project Mu is the selected development boot path.
Do not treat this workstream as a Phase 2 dependency.

U-Boot is an upstreaming effort, not a prerequisite or replacement for the Project
Mu deployment path. Keep it independently bootable and avoid downstream-only
dependencies where possible.

* [ ] Identify the closest upstream Qualcomm SM8350 U-Boot support and gaps
* [ ] Create an initial `microsoft,surface-duo2` board defconfig and documentation
* [ ] Add the minimal Duo 2 board, pinctrl, regulator, storage, and USB support
* [ ] Reuse upstream bindings and submit generic SM8350 fixes separately
* [ ] Add Duo-specific DTS only where hardware requires it
* [ ] Boot U-Boot temporarily through the Project Mu EFI environment
* [ ] Verify console, UFS, USB, memory map, and device-tree handling
* [ ] Boot a mainline Linux EFI stub and `booti` payload from U-Boot
* [ ] Maintain a clean patch series with commit messages suitable for upstream
* [ ] Submit and track U-Boot mailing-list review; rebase until accepted

### Milestone

* [ ] **A minimal Surface Duo 2 U-Boot port is bootable via Project Mu and split into upstreamable patches**

---

# Phase 3 — Minimal mainline boot

* [x] Boot current upstream Linux from Project Mu UEFI
* [x] Reach kernel console
* [x] Reach initramfs
* [x] Boot postmarketOS userspace
* [x] Verify all CPU cores
* [x] Verify PSCI/GIC/timers
* [x] Verify RPMh
* [x] Verify SPMI/PMICs
* [x] Verify clocks/interconnects
* [x] Verify GPIO/pinctrl
* [x] Verify reserved memory
* [x] Verify firmware loading (DSP/modem firmware absent; packaging and bring-up deferred to Phase 6)
* [x] Eliminate serious probe failures and kernel warnings (remaining GPU SMMU dependency is deferred to display/GPU work)
* [x] Verify UFS
* [x] Mount pmOS root filesystem from internal storage
* [x] Test sustained UFS I/O (bounded 256 MiB write/read test)

---

# Phase 4 — DTS cleanup and upstream foundation

* [x] Compare upstream Duo 2 DTS with Microsoft downstream DTS
* [x] Compare with Android DTBO overlays
* [x] Identify missing regulators/GPIOs/buses
* [x] Identify downstream-only properties
* [x] Replace downstream bindings with upstream bindings (downstream-only nodes retained as references; no non-upstream property imported)
* [x] Validate using `dtbs_check` (full binding-schema validation via `dt-validate`)
* [x] Separate generic SM8350 fixes from Duo-specific changes
* [x] Keep Duo-specific patches narrowly scoped

---

# Phase 5 — USB and development connectivity

* [x] Verify USB gadget mode
* [x] Verify USB Ethernet
* [x] Verify SSH over USB
* [x] Verify charging telemetry while USB networking is active (ADSP running, wired input online, UDC configured, USB SSH working)
* [x] Verify USB-C orientation (UCSI reported the cable orientation in the Phase 15 cold-boot test)
* [ ] Verify host mode
* [ ] Verify USB storage/input devices
* [ ] Verify hubs
* [ ] Verify role switching
* [ ] Investigate DisplayPort Alt Mode
* [ ] Verify suspend/resume

### Milestone

* [ ] **Mainline Linux boots from Project Mu UEFI, mounts internal storage, and is reliably manageable over USB SSH**

---

# Phase 6 — Remote processors and firmware

* [x] ADSP (isolated reset on PAS firmware start; gated pending hardware-side trace)
* [x] CDSP (firmware inventoried; gated pending ADSP resolution)
* [x] modem (firmware inventoried; MBA stage not available; gated)
* [x] SLPI where applicable (firmware inventoried; gated pending ADSP resolution)
* [x] PAS authentication (ADSP start reaches a hardware reset; limitation documented)
* [x] GLINK (kernel transport built in; endpoint validation gated with remote processors)
* [x] QRTR (kernel transport built in; endpoint validation gated with remote processors)
* [x] firmware packaging (local, hash-recorded extraction and assembly workflow documented)
* [x] remoteproc crash recovery (ESP/slot recovery tested; ramoops result documented)

---

# Phase 7 — GPU

* [x] Bring up Adreno 660
* [x] Verify GMU
* [x] Verify firmware
* [x] Verify DRM render node
* [ ] Verify Freedreno OpenGL ES
* [ ] Verify Turnip/Vulkan where supported
* [ ] Test sustained GPU load
* [ ] Verify DVFS/runtime PM

### Milestone

* [ ] **Reliable hardware-accelerated Mesa**

---

# Phase 8 — Left display

* [x] Identify panel (Elgin DSI0 C3; MP candidate)
* [x] Determine DSI topology (DSI0 / PHY0, command-mode OLED)
* [x] Recover init sequence (MP stock sequence recovered and accepted by the panel)
* [x] Determine regulators/reset GPIOs
* [x] Determine DSC and refresh-rate requirements (DSC 1.1; 60 Hz / 700 MHz path recovered)
* [x] Implement/adapt DRM panel driver (experimental local driver; DSI PHY locks and panel init completes)
* [x] Get first pixels (stable Linux boot console and login prompt)
* [x] Native resolution (1344x1892 full-frame scanout)
* [x] 60 Hz (700 MHz DSI lane rate; 116.667 MHz DSI pixel clock)
* [x] 90 Hz (stock timing@1: 760 MHz lanes, 126.667 MHz pixel clock, DCS 0x76=1; active DRM state verified at 90 Hz)
* [x] brightness (DCS backlight class, 0-2047; live 589 -> 256 -> 589 test passed)
* [x] blank/unblank (clean fbdev power-down/resume with physical GPIO82 TE and first-frame brightness gate)
* [x] runtime power-down (DSI clocks gate; exclusive panel rails disable; shared rail votes release and restore)
* [x] suspend/resume (s2idle and deep suspend resume through PMK8350 RTC; panel returns at 90 Hz with power mode 0x9c and no DSI/DPU errors)

### Milestone

* [x] **One panel works as a normal mainline DRM output** (native 60/90 Hz validated, brightness, clean blank/unblank, runtime power-down, and deep resume)

---

# Phase 9 — Right display

* [x] Bring up second panel (Elgin DSI1 R2 MP; stock init accepted, power mode `0x9c`, physical GPIO83 TE active)
* [x] Enable second DSI path (PHY1/PLL1 at 760 MHz; DSI1 byte/pixel source mux reparenting fixed)
* [x] Expose separate DRM connector (`card0-DSI-2`, connected at 1344x1892/90 Hz)
* [x] Independent enable/disable (kernel r16 dynamically removes the inactive connector's modes, clears TILE on its peer, and emits a DRM hotplug; GNOME resizes to one 1344x1892 monitor without disturbing the active panel)
* [x] Independent brightness (right 589 -> 256 -> 589 while left remained 589)
* [x] Correct orientation/layout (standard 2x1 DRM TILE group presents both portrait panels as one 2688x1892 logical monitor; either remaining connector becomes a normal 1344x1892 monitor)
* [x] 60/90 Hz (both panels validated together at static 60 Hz and static 90 Hz; runtime switching remains Phase 30)
* [ ] Dual-display GPU stress test
* [ ] Verify real power saving when one OLED is disabled

### Milestone

* [ ] **Two independent accelerated DRM outputs**

---

# Phase 10 — Touchscreens

* [x] Identify touch interface/controller (single Microsoft D6 HID-over-SPI controller on QUPv3 SE4/SPI4; 32 MHz, GPIO84 IRQ, GPIO8 reset, PM8350C L3 supply)
* [x] Forward-port the recovered Microsoft HID-over-SPI transport and describe SPI4, pinctrl, IRQ, reset, enable, and regulator resources
* [x] Resolve zero-filled SPI input headers (root cause: stock SE4 is GPIO20--23 / `qup4`, not GPIO16--19 / `qup3`; HID 045e:0c1d now enumerates and sends two-device heartbeats)
* [x] Verify controller operation through Project Mu as a hardware/firmware control (custom UEFI diagnostic found 3 absolute-pointer handles and captured 134 events; last X=538/Y=798)
* [x] Bind the compound generic-group HID descriptor to `hid-multitouch` (stylus plus two independent panel collections exposed)
* [x] Select/activate a usable D6 contact mode (two-byte features `0x05`/`0x41 = 2`, followed by the stock 186-byte value-1 attach reports; touching then produces right `0x0a` and left `0x3c` heat maps)
* [x] Convert the right/left raw heat maps into Linux contacts (open 21x30 connected-component decoder and two-device uinput prototype validated live)
* [x] Document the stock Android touch pipeline and preserve locally extracted reference artifacts (stock service uses HIDRAW + `libsurfacetouch_c1.so` + `uinput`; proprietary library is not directly usable or redistributable as a native pmOS component)
* [x] Bring up left touch
* [x] Bring up right touch
* [x] Correct transforms/orientation (both panels are native low-X/low-Y at physical top-left; no swap or inversion)
* [x] Associate each touch device with its output (`WL_OUTPUT`: left -> `DSI-1`, right -> `DSI-2`, validated through live udev properties)
* [x] Multitouch (two stable simultaneous contacts validated independently on both panels)
* [x] edge behavior (all four corners validated on both panels, approximately X=0.025--0.975 and Y=0.017--0.983)

### Milestone

* [x] **Both panels have correctly mapped touch input**

---

# Phase 11 — Hinge and posture sensors

* [x] Identify hinge sensor (stock exposes a fused SLPI `hinge_angle` virtual sensor from two rigid-body AK0991x magnetometers plus two BU52053NVX Hall endpoint sensors; see `docs/phase11-hinge.md`)
* [x] Recover the stock hinge protocol, registry references, PD descriptors, and SLPI FastRPC filesystem from the matching Android image
* [x] Deploy and validate a correctly gated SLPI diagnostic build: `remoteproc0` registers as `slpi` and remains offline until explicitly started
* [x] Manually start SLPI and validate PAS, GLINK, QRTR, SSC service 400, and `/dev/fastrpc-sdsp` without a device reset
* [x] Build and deploy the open `libssc` hinge-angle client and CLI probe (initial message-512 implementation provided the diagnostic baseline; runtime requires message 514)
* [x] Populate the SLPI sensor registry through the PR #21 `hexagonrpcd` build; generated AK0991x registry files match the stock Android persist data byte-for-byte
* [x] Restore the stock SLPI SMP2P `sleepstate` / `sleepstate_see` channels; hinge and magnetometer SUIDs now publish and raw magnetometer samples stream
* [x] Resolve the hinge request ABI: documented message 512 returns `NOT_SUPPORTED`, while generic on-change message 514 yields stable live message-1025 angle events (169.73/166.69/169.78 degrees observed, accuracy 2)
* [x] Expose hinge angle through a transitional `libssc` userspace-to-IIO bridge (`IIO_ANGL`, millidegree raw values with radians scale, change events); replace the injection bridge when a kernel SSC transport exists
* [x] Calibrate range (live sweep reached exact 0.000°, 180.000°, and 360.000° physical stops with continuous values in both directions)
* [x] Detect angle-derived closed/peek/book/flat/convex/folded-back states in the userspace feeder and publish the current state under `/run/ssc-hinge-iio/posture`
* [x] Detect tent and orientation-dependent posture using the SLPI `posture` stream; validate `brochure-left`, `tent-left`, `ramp-left`, `open-dlm`, and `open-dpm` live states
* [x] Add hysteresis using the stock overlapping boundaries; validate every bidirectional transition in a full 0° → 360° → 0° sweep
* [x] Keep UI policy out of the kernel: kernel exposes only the standard angle measurement/event ABI, while posture classification and future display/workspace reactions remain in userspace
* [x] Validate unattended startup after a full reboot: systemd starts SLPI before the feeder, the external IIO module autoloads, and live angle plus both posture streams return without manual intervention

---

# Phase 12 — General sensors

* [x] Accelerometer (live calibrated SSC samples through `libssc`; identity fallback produced all four correct D-Bus orientations in a physical rotation test)
* [x] Gyroscope (live calibrated SSC samples through `libssc`)
* [x] Magnetometer (live calibrated SSC samples and compass fusion through `libssc`)
* [x] Ambient-light bring-up analysis (TXC device and ALS registry are detected, but firmware does not publish an `ambient_light` sibling SUID; functional recovery is tracked in Phase 30)
* [x] Proximity (live SSC on-change stream reports `FAR`; near transition still needs a physical cover test)
* [x] Hall sensors (firmware exposes two known SUIDs; the default ROHM endpoint accepted an on-change request and returned a high-accuracy `FAR` event)
* [x] `iio-sensor-proxy` (SSC backend exposes accelerometer and proximity over D-Bus; all four orientation states validated)
* [x] Automatic-rotation sensor pipeline (`iio-sensor-proxy` reports every standard orientation correctly; compositor/display-policy validation is tracked in Phase 30 because this is a console image)

---

# Phase 13 — Wi-Fi

* [x] Driver (PCIe Gen3 x1, ath11k WCN6855 hw1.1, and `wlan0` verified from the cleaned normal boot entry)
* [x] Firmware bring-up (stock QCA6490 AMSS/M3/regdb/board data loads from initramfs; redistributable extraction/package workflow remains)
* [x] Stock board/calibration payload (`bdwlan.elf` loaded as hw1.1 `board.bin`; factory-MAC integration remains a privacy-sensitive packaging task)
* [x] Passive 2.4/5 GHz scanning (six BSSes across both bands, no firmware crash)
* [ ] 6 GHz scanning/association where regulatory conditions permit
* [x] WPA2/WPA3 (normal WPA-PSK and temporary SAE-only profiles both associated; DHCP, DNS, routing, and Internet verified)
* [ ] suspend/resume (deep and s2idle tests both returned through a full platform reboot; Wi-Fi resume cannot yet be evaluated)
* [ ] power consumption (no `power_supply` device yet; requires Phase 15 or external measurement)
* [x] Stable sustained traffic (64 MiB HTTPS transfer in 4 s, approximately 128 Mbit/s payload rate, no loss or firmware crash)

---

# Phase 14 — Bluetooth

* [x] Controller bring-up (WCN6855 over QUP SE13 UART; automatic cold boot)
* [x] Firmware (stock generation-10 rampatch/NVM; initramfs integration working, clean packaging still required)
* [x] BLE (12-second discovery returned 48 advertising reports)
* [x] input devices (A1915 BLE keyboard paired/reconnected; keyboard, consumer-control, and touchpad UHID devices created; console login successful)
* [x] headphones (WH-1000XM4 paired; PipeWire AAC A2DP sink created; audible test-tone playback confirmed)
* [x] reconnect after suspend (WH-1000XM4 automatically reconnected after a clean RTC-woken systemd suspend; the A2DP sink returned and an audible post-resume tone was confirmed)
* [x] Wi-Fi coexistence (Bluetooth discovery plus 20/20 Internet pings, no radio crash)
* [ ] provision factory BD_ADDR from stock `persist` (identified; WCN6855 loses it across HCI Reset)

---

# Phase 15 — Battery and charging

* [x] Battery gauge (present/health/capacity/charge counter/state of health and model reported through PMIC-GLINK)
* [x] Voltage/current/temperature (battery and source telemetry plus `qcom-battmgr-bat` thermal zone validated)
* [x] Charging detection (wired supply `online` transition and voltage/current drop/restore validated by unplug/replug)
* [x] Sustained charging and fuel-gauge ownership (kernel r49 leaves QUP I2C10/I2C11 to ChargerPD, eliminating the dual-BQ27Z561 timeout and former ~70-second charging cutoff)
* [ ] USB PD (UCSI reports `usb_power_delivery`, but the negotiated voltage/current contract has not been independently validated)
* [ ] Charging limits (upstream SM8350 battery descriptor exposes only read-only input/current limits, not writable charge thresholds)
* [ ] Thermal limits
* [ ] Low-battery behavior
* [ ] Validate against Android
* [ ] Full charge/discharge tests
* [ ] Measure single-display vs dual-display consumption

---

# Phase 16 — CPU frequency, thermal and power management

* [x] CPUFreq/OPPs
* [x] CPU idle
* [x] thermal sensors/zones
* [ ] throttling
* [x] runtime PM
* [x] deep idle
* [x] functional suspend/resume (platform test plus four Linux `deep` cycles pass on build #147; Phase 30 later proved that the temporary `pcie_0_gdsc` `ALWAYS_ON` workaround prevents AOSS/CX/DDR platform collapse, so this does not yet provide low suspended power)
* [x] wake sources (PMK8350 RTC and manual power-key wake both pass on build #147; PCIe/QCA6490 wake/collapse policy remains a power-optimization task)
* [ ] true power-off (currently completes userspace shutdown, then immediately cold-boots even without USB power; investigate PMK8350 Gen3 PON/PS_HOLD shutdown programming versus PSCI)
* [x] repeated suspend/resume (three consecutive RTC-woken deep cycles passed after the initial successful real-suspend test; longer stress testing remains in the later validation phase)
* [ ] overnight drain (Phase 30: r62 passed the unplugged one-hour RTC test: 3605 seconds, RTC IRQ 233; 165 mAh lost, capacity 39%→35%, approximately 165 mA average. A matched 15-minute console N/Y comparison also woke correctly on RTC but showed no saving from console suspension: 23/39 mAh, approximately 92/155 mA. Original console setting restored. Investigate ADSP/DDR retention, reduce remaining suspended drain and validate overnight; see `docs/phase30-suspend-drain.md`)

### Milestone

* [ ] **Acceptable mobile-device battery behavior**

---

# Phase 17 — Buttons and haptics

* [x] Power (PMK8350 PON input; clean `KEY_POWER` press/release capture)
* [x] Volume (PMK8350 RESIN Volume Down and PM8350 GPIO6 Volume Up; clean press/release captures)
* [x] Haptics (PM8350B direct-play `FF_RUMBLE` driver at the stock 3050 mV ceiling; three physical pulses confirmed on build #149)
* [x] Wake behavior (both volume keys independently wake real deep suspend with RTC wake disabled)
* [x] Suspend behavior (buttons remain functional; haptics is stopped safely and works after RTC-woken deep resume on the same boot)

---

# Phase 18 — Audio

* [x] ADSP audio (matching Microsoft firmware boots through mainline QDSP6 and the ALSA card registers)
* [x] Codecs (SM8350 WSA and VA macros are described; the VA binding/driver recognizes SM8350)
* [x] Speaker amps (all three production WSA883x SoundWire endpoints enumerate and bind cleanly after enabling the SM8350 SoundWire v1.6 clock-gate reset)
* [x] Speakers (physically audible 1 kHz stereo speaker test at conservative gain; precise left/right channel mapping can be checked during UI integration)
* [x] Microphones (direct ALSA and PipeWire captures contain real stereo PCM at the validated 2.4 MHz normal-recording PDM rate)
* [ ] USB-C audio (`snd-usb-audio` is built in and registered on build #157; physical adapter/headset validation pending)
* [x] Bluetooth audio (Phase 14 physically validated AAC A2DP playback on WH-1000XM4 headphones)
* [x] PipeWire (internal speaker and microphone nodes work; allow for a short WirePlumber discovery race after boot/resume)
* [x] ALSA UCM (Duo 2 profile routes conservative speaker playback and internal microphone capture)
* [x] suspend/resume (real deep suspend returned on the same boot; speaker and microphone paths both worked afterward)

### Milestone

* [ ] **Normal desktop/mobile audio**

---

# Phase 19 — Modem and telephony

* [x] Modem remoteproc (signed Microsoft MPSS firmware authenticates through PAS and reaches `running`)
* [x] QRTR (modem publishes its QMI service set and ModemManager controls it through `qrtr0`)
* [x] SIM (physical SIM and active slot are detected; PIN unlock succeeds, but must be repeated after a cold MPSS boot)
* [x] MPSS runtime configuration (stock `modem_pr` tree is served successfully through `tqftpserv`; package integration remains)
* [x] LTE/5G registration (home-network registration and packet attachment validated; both LTE and 5G NR reported)
* [x] Mobile data (ModemManager bearer and multiplexed `qmapmux0.0` path validated with 5/5 replies; automatic network configuration remains)
* [x] SMS (inbound `deliver` PDU received through ModemManager while registered and data-connected)
* [ ] Calls (deferred: installed IoT SIM subscription cannot receive voice calls)
* [ ] Call audio (deferred with voice-call validation)
* [x] Airplane mode (DMS low-power transition and automatic LTE/5G re-registration validated)
* [x] Investigate VoLTE/IMS (QMI services present and voice enabled, but IMS is not registered; voice-capable SIM/userspace validation deferred)

---

# Phase 20 — Surface Pen

* [x] Identify protocol (standard nested IPTS DFT frames in six D6 `045e:0c1d` vendor HID report families over SPI-HID; no Intel IPTS transport is involved)
* [x] Adapt linux-surface `iptsd` to the D6 `045e:0c1d` raw DFT report families and emit standard stylus events (minimal six-ID allowlist validated live)
* [x] Pressure (live range `0..3078` observed on the standard `0..4096` output axis)
* [x] Tilt (both X and Y axes emitted live)
* [x] Buttons (`BTN_STYLUS` transitions emitted live)
* [x] Eraser (`BTN_TOOL_RUBBER` plus contact transitions emitted live)
* [x] Palm rejection (`iptsd` `DisableOnStylus=true`: virtual touch was silent throughout pen proximity and automatically resumed during a verified 645 ms hover-loss interval)
* [x] Correct output association (D6 axes transposed and mapped as a 42-column by 30-row dual-panel sensor; eight-corner test covered left `X≈0..4480` and right `X≈4920..9600`, both `Y≈0..7200`)

---

# Phase 30 — Daily-driver reliability

Sleep-drain investigation paused at the user's request on September 11.
The latest PCIe-off comparison still used 17 mAh / 912 s (~67 mA); normal
r69 is restored. Keep the drain item unresolved. GNOME pen calibration,
standalone unlocker input, and tiled refresh switching have since been
validated; actual encrypted-root boot validation is tracked in Phase 33.

* [x] Package the Duo 2 early-input side of full-disk encryption. Device r49 removes the development `!unl0kr` conflict and adds an automatically selected `device-microsoft-surface-duo2-fde` subpackage (`install_if` the device and `unl0kr` are installed). Its initramfs manifest includes IPTSD, the D6 configuration, both-panel libinput mapping, and the display-topology query helper; a pre-unlock hook starts left/right touch-only IPTSD workers after udev settles and a cleanup hook stops them before `switch_root`. A clean `pmbootstrap install --fde --no-image` automatically installed the subpackage and generated an initramfs containing `unl0kr`, `fde-unlock`, both hooks, IPTSD and all direct shared-library dependencies. A matching non-FDE install omitted the subpackage and contained zero Duo 2 early-touch entries. Both local pmbootstrap configurations now have no `postmarketos-fde-unlocker = postmarketos-base-nofde` provider pin; see `docs/phase30-fde.md`
* [x] Validate standalone `unl0kr` input with both touch panels and USB-keyboard fallback. Both September 11 live-system UI tests passed and restored GDM/input. Actual encrypted-root boot, retry handling, cold initramfs startup, and deployment validation are moved to Phase 33 at the user's request; this does not claim full FDE support. See `docs/phase30-fde.md`
* [x] Restore runtime 60/90 Hz switching after enabling DRM TILE. Mutter r7 validates each preferred tiled CRTC mode against the requested refresh rate, refresh-rate mode and flags, instead of silently selecting preferred 90 Hz for logical 60 Hz. September 11 validation passed normal GDM/login and tiled 90 -> 60 -> 90 switching: both hardware CRTCs independently reported the requested rates, and the user confirmed clean screens at 60 Hz and after returning to 90 Hz. Scale 2 and rotation 270 were preserved, with no warning-level kernel entries during the test. Seven focused C regression cases pass; the full Mutter suite was not run. The kernel retains the previously validated 250 MHz dual-CRTC DPU minimum. An earlier experiment had caused a post-GDM black screen and was rolled back; that failure did not recur in this test. r7 remains installed, rollback timers are inactive, and the r6 APK is retained. See `docs/phase30-tiled-refresh.md`.
* [ ] Clean Project Mu GOP-to-Linux DRM framebuffer handoff (eliminate pre-kernel noise and boot-time DPU SMMU faults)
* [x] Restore the Plymouth boot animation: remove `console=tty0`, `rd.info`, and `loglevel=7`; use `quiet splash loglevel=3 rd.systemd.show_status=auto` while retaining the `ttyMSM0` serial recovery console
* [x] Fix GDM-to-GNOME dual-panel handover: keep the saved monitor order stable as `DSI-1`, then `DSI-2`. The reversed order made Mutter move an active primary plane directly between CRTCs; DRM rejected every user-session commit with `switching CRTC directly`/`-EINVAL`
* [x] Expose the two independent DSI connectors as one standard DRM tiled monitor: kernel r12 assigns C3/R2 to tile locations `(0,0)`/`(1,0)` in one `2x1`, single-monitor TILE group while retaining both physical CRTCs and TE/vblank domains. Mutter 50.4 reports one `2688x1892` built-in monitor at 60/90 Hz; the desktop, Display Settings, and fullscreen windows all use the combined logical surface
* [x] Fix tiled-monitor brightness control: kernel r7/r8 established correct per-connector raw-backlight parenting and corruption-safe 500 ms DCS debounce. With TILE, Mutter exposes one slider through the representative left connector. Deployed kernel r13 mirrors each request into the peer and schedules both debounced DCS writes; both stored/actual values matched at 1036, both panels followed moderate, rapid, and low changes, and no corruption or DSI/frame errors appeared. Kernel r22 additionally validated brightness inheritance across runtime topology: changing GNOME brightness in left-only mode propagated `2047` to the inactive right panel, and changing it in right-only propagated `505` to the inactive left; each peer restored at the inherited value on returning to TILE with no corruption or display timeout
* [x] Eliminate low-brightness PWM flicker without sacrificing the usable brightness range. Raw DBV testing located the stable boundary at 560; Microsoft's downstream source documents the nominal PWM boundary as 640 and disables encoder idle power collapse below it, but a kernel-r52 test with SM8350 idle-PC disabled globally still flickered at raw DBV 220. A direct CRTC-gamma proof kept both panels at stable DBV and produced a visibly dim, flicker-free image. Device r47 marks both backlights with `ID_BACKLIGHT_FLICKER_FREE_MIN=560`; temporary Mutter r6 holds physical DBV at 560 below that boundary and lowers the logical monitor's reference luminance through its existing color pipeline. The first synchronous r5 implementation briefly exposed rotated/stale screen elements during slider changes; r6 performs the color-state transition from Mutter's idle queue. Final validation at exact logical minimum 20 reported physical values `560/560`, equally dim panels, no flicker, and no transient corruption. Kernel r53 removes the ineffective global idle-PC diagnostic. Pocketblue regression resolved November 13: Mutter duo2.2 and hardware-config58 restore hybrid dimming with a 640 floor (560 still flickered on the left). Both panels passed minimum-brightness and slider tests, then minimum brightness was confirmed flicker-free after reboot into the packaged image. See `docs/pocketblue-migration.md`
* [x] Support dual-, left-, and right-panel runtime display modes with matching desktop and input topology. Kernel r16 initially turned `bl_power` changes into DRM hotplug/mode updates: the inactive connector exposes no modes and the active peer drops TILE, making Mutter resize from 2688x1892 to 1344x1892. It relies on DRM's normal panel disable/enable sequence rather than racing it with a duplicate DCS Display Off/On command. Device package r24 provides `surface-duo2-display-mode both|left|right`, recreates the IPTSD devices, and selects mode-dependent touch/pen matrices. Both single-panel directions and restoration to the tiled desktop were physically validated without corruption; the final right-only -> both test logged no DSI command, kickoff, frame-done, or atomic-commit errors. Kernel r21/device r27 stage the corrected interface: explicit `topology_enabled` attributes control connector membership, while ordinary backlight `bl_power` is reserved for DPMS/suspend
* [x] Preserve GNOME display settings across runtime topology changes. Without EDID, Mutter identified tiled and single-panel states as the same `unknown` monitor, selected stored modes from the wrong topology, logged `Invalid mode`, and intermittently discarded scale. Kernel r17 introduced synthetic internal-panel EDIDs with stable `Surface Duo 2` identities and distinct `DUO2-TILED`, `DUO2-LEFT`, and `DUO2-RIGHT` serials; r18 corrects the manufacturer to Microsoft (`MSH`) and supplies valid color characteristics for colord. A controlled test retained tiled 1x independently from left-only 2x, restored each after repeated switching, then returned all preferences to 2x with no rejected-configuration errors; subsequent normal switching retained the selected scale
* [x] Harden rapid repeated display-topology switching. Besides the earlier Mutter crash under combined topology/`gdctl` stress, a paced `left -> right -> both` validation reproduced a kernel failure even after device-r35 serialized requests and suppressed unchanged `topology_enabled` writes: GNOME restored the tiled monitor but the newly enabled left pipeline timed out and stayed black. Suspend then left both DPU CTL-start paths continuously timing out; only reboot recovered them. The first failing frame immediately followed the obsolete 250 ms TE GPIO polling loop still embedded in `elgin_enable()`, while both physical TE signals were already proven. Kernel r22 removed that bring-up probe and passed both symmetric restoration tests. Device r46 then passed ten consecutive `left -> right -> both` cycles (30 transitions) on kernel r32: both topology attributes returned to `1`, D6 remained ready, all three IPTSD workers remained active, and the test interval contained no display-engine timeout or atomic error. The helper now publishes the destination mode before recreating virtual input devices and resets only the deliberately restarted IPTSD instances, preventing stale mappings and transient systemd start-limit failures without weakening normal crash-loop protection
* [x] Report GNOME Shell app-grid relayout after runtime topology changes. Switching from the 2688x1892 tiled desktop to a 1344x1892 single-panel desktop resizes the logical monitor correctly, but the Applications view retains its previous icon sizing/layout and icons overlap. This is the same generic Shell bug already tracked as [GNOME Shell #4768](https://gitlab.gnome.org/GNOME/gnome-shell/-/work_items/4768): icon size is preserved across a portrait/landscape-sized display change. Keep the device-specific DRM topology, scale profiles, and input mapping unchanged and avoid carrying a Duo-only Shell workaround
* [x] Diagnose GNOME's `Failed to create offscreen effect framebuffer: Failed to create texture 2d due to size/format constraints` warnings. GDB captured ordinary `COGL_PIXEL_FORMAT_RGBA_8888_PRE` requests as small as 50x50 (also 104x44, 152x152, 208x64, and 826x822), ruling out oversized dual-panel actor geometry. A raw-register capture confirmed Cogl passes `GL_TEXTURE_2D`, `GL_RGBA8`, `GL_RGBA`, and `GL_UNSIGNED_BYTE`; the FD660 proxy query returned the requested width (208), and an independent EGL/OpenGL test succeeded through 8192x8192 with a 16384 maximum. The warnings no longer reproduce in the clean kernel-r8 session, so do not carry a speculative Mutter/Mesa patch; treat recurrence after scanout corruption as secondary GL-state damage and capture that session before changing userspace
* [x] Replace the diagnostic D6 heat-map uinput bridge with IPTSD's established heat-map pipeline. Temporary IPTSD r17 directly consumes D6 report IDs `0x3c`/`0x0a`, runs the normal Gaussian/contact-validation/tracking/MT-uinput path as independent packaged left/right workers, and uses a third worker for the combined pen stream. Device r48 owns the systemd instances, udev mapping, palm rejection, display-topology recreation, and suspend recovery; the old Python decoder/uinput bridge is not installed. The packaged IPTSD workers passed the later dual-panel mapping, palm-rejection, runtime-topology, interrupted-suspend, all-posture resume, and 100-cycle suspend tests. Precision and upstream-quality D6 protocol cleanup remain separate items
* [x] Fix graphical touch mapping for the tiled monitor: both IPTSD heat-map devices target the logical monitor represented by `DSI-1`; standard libinput calibration matrices map the left source to normalized X `0..0.5` and the right source to `0.5..1`. Live corner/motion testing confirmed correct placement and direction on both panels, while the already-combined Surface Pen mapping remained correct
* [ ] Perfect IPTSD touch precision, especially small targets and controls near the top/right screen edges. Still materially affects usability: expanding Mobile Network and Power menus in GNOME Quick Settings is nearly impossible, while Wi-Fi and Bluetooth in the left column, farther from the display edge, work reliably. Touching the maximize button can activate the adjacent close button. Re-test these exact controls after fixing edge reconstruction; do not describe this as merely a minor pixel-accuracy issue. Resume after finishing pen work, per the user's September 11 priority. See `docs/phase30-input-edge-precision.md`
  * Offline Android behavior reconstruction checkpoint (November 8): 244 tests pass. The complete standalone raw-packet-to-host pipeline matches all 19 saved recordings: 178,432 frames and 270,499 contact records, with all 16 handoffs generated internally. The reproducible Python archive passes isolated replay without a vendor library, emulator or handoff sidecars; private external tuning and fixed paired/flat/inactive-pen context remain required. Split-gap behavior has synthetic-only coverage. Next: boot the Duo into Linux for ARM64 saved-data replay and runtime checks without changing input services. Live precision and Linux integration remain open; this is not a deployed precision fix. See `docs/touch-independent-core.md`.
* [x] Map the combined Surface Pen across both panels and through display rotation: keep one stable `045e:0c20` tablet, clear the stale half-width calibration area, and explicitly associate it with GNOME's stable `['MSH', 'Surface Duo 2', 'DUO2-TILED']` monitor identity. The previous explicit empty output triple used the complete desktop but left the tablet unmapped, so Mutter did not apply the logical monitor's transform; in rotated book mode the pen was badly displaced. The explicit tiled-monitor mapping restored correct full-width coordinates and rotation and was physically validated
* [x] Persist the Surface Pen monitor association and update its serial between `DUO2-TILED`, `DUO2-LEFT`, and `DUO2-RIGHT` when runtime topology changes. Device r35 installs a graphical-session oneshot plus path watcher; the display-mode helper publishes the selected topology in `/run`, and the user service writes GNOME's exact stable monitor identity. Both single-panel modes and TILE were physically validated. After removing every live-test override, a clean reboot loaded both units from `/usr/lib`, started the packaged path watcher, and a deliberately wrong `DUO2-LEFT` value was automatically corrected to `DUO2-TILED` when the current `both` state was published
* [x] Validate GNOME Settings calibration for the combined Surface Pen. September 11 testing on the current DRM TILE topology confirmed the calibration screen covers both panels. Calibration saved small area adjustments while retaining `DUO2-TILED`, without the former half-width mapping. The user confirmed correct panel placement and correct mapping after rotation. Keep the standard calibration button; no additional Settings patch or libwacom workaround is needed. Nonlinear outer-edge precision remains a separate open item
* [ ] Perfect Surface Pen precision near the outer display edges. A clear-center 23-point capture produced a usable horizontal piecewise-linear IPTSD correction across most of the tiled desktop, but the outermost strip remains badly mapped and the vertical residual changes with pen angle. Investigate D6 edge saturation and implement pen-tip/tilt compensation rather than adding another fixed affine or Y-axis curve
  * September 20: user accepts r31 precision for now; lower edge reachable but jumpy. Defer remaining edge refinement. Priority is now fast cross-panel pen handoff (right-to-left delay/dots and palm-associated left/right oscillation drawing long lines), then resume touch precision. Do not enable unvalidated tilt compensation.
  * Current priority: finish pen work before returning to touch. First resolve and validate the Mutter tablet cursor-request crash, then fix tilt-triggered false side-button/right-click decoding (r18's isolated-spike filter is insufficient), then finish pen edge/tilt accuracy with white-background targets. All remain open; see `docs/phase30-input-edge-precision.md`.
  * September 11 follow-up: Mutter r8 installed and basic session/pen operation confirmed. IPTSD r19 passed one tilted-hover test without side-button clicks, but two false eraser events remain; r20 extends spectral validation to eraser signals after a successful real-eraser control. Also investigate a held side-button press splitting into two events. Require live regression testing before checking these off.
  * r20 live regression passed: no tip-down hover clicks or false eraser events; all six intended eraser contacts recognised across both panels. Keep held-button continuity and nonlinear pen precision open; this focused pass is not exhaustive reliability validation.
  * September 15: r26 is the new live baseline. Cell-centre horizontal geometry, peak-reference eligibility fixes and guarded previous-group MPP2 boundary coordinates substantially improve edge tracking. User reports jitter basically gone except a little in the lower-right corner of both panels; isolate those corners before checking precision off. Horizontal r24 lag was slight and writing felt okay; vertical r26 writing/lag assessment remains pending. Earlier empirical horizontal correction is bypassed. See the input precision document for captures, patches and rollback packages.
* [x] Fix pen handoff between panels: r32 isolates parser/decoder state by receiver, selects one owner, ignores inactive lifts and releases strokes before handoff. User reports issue seems fixed; repeated transfer/opposite-palm capture has zero unbroken cross-panel proximity/contact transitions versus40/28 before. Keep long-term regression coverage.
* [x] Reduce pen jitter while writing: IPTSD r33 adds light contact-only coordinate smoothing, leaving hover and initial contact unchanged and resetting on lift/handoff. September 20: user reports it is much better and accepts this for now. Remaining nonlinear pen edge precision stays deferred; next priority is touch-edge precision.
* [x] Diagnose desktop battery reporting: GNOME's 0% reading was caused by the ADSP remaining offline because `qcom/sm8350/microsoft/adsp.mbn` was absent from the initramfs; manually starting ADSP immediately restored valid battmgr and UPower telemetry
* [x] Make the battery fix persistent and reboot-test it: the device package stages `adsp.mbn` in the initramfs; ADSP started automatically and battmgr reported 93%/Charging after a clean reboot
* [x] Fix and validate GNOME charging indication. A below-threshold r37 test at 38% reported a real `+1.559 A` battery current, firmware `Charging`, and UPower's `battery-good-charging-symbolic` icon. Kernels r36/r37 backport and harden the upstream SM8350 charge-level fixes: the Duo's `1.404 Ah` charge counter is now exposed as `charge_now`, learned/design full charge is `3.685/4.340 Ah`, UPower reports `5.66/14.85 Wh`, and time-to-full is available. r37 rejects the firmware's transient `0xffffffff` full-charge sentinel as `ENODATA`. The earlier online-but-discharging sample had zero battery current; line power alone must not be rewritten as charging when the active load exceeds input
* [x] Fix charging stopping shortly after boot. Stock Android leaves QUP I2C10/I2C11 disabled because ChargerPD uses GPIO44/45 and GPIO48/49 for the two BQ27Z561 pack gauges; mainline incorrectly bound empty `geni-i2c` adapters to both buses. ChargerPD then timed out for ~8.35 seconds on every gauge register, blocked its heartbeat, and stopped charging at about 70 seconds. Live unbinding plus ADSP restart restored both gauges and nine consecutive normal heartbeats with 1.956--2.170 A charge targets. Kernel r49 reserves both buses in DTS, removes the temporary property cache and high-rate firmware logger, and retained responsive live telemetry plus `Charging` through 165 seconds after a clean reboot. After more than three minutes it reported `+1.608 A` battery current and `1.337 A` USB input at 92%, confirming that sustained charging itself was restored; a complete lower-state charge remains in Phase 15
* [x] Validate desktop speaker audio: after starting ADSP, the Surface Duo 2 ALSA card and `Speaker` sink appeared and a 1 kHz tone was audible
* [x] Make the audio fix persistent and reboot-test it with ADSP firmware present from early boot (the Surface Duo 2 ALSA card was present immediately after reboot; the GNOME-session speaker sink was already physically validated)
* [x] Restore ambient-light support through the TXC firmware's actual on-change endpoint. The raw `ambient_light` sibling remains unpublished, but live generic SUID discovery found `ambient_light_oc`, `ambient_light_sm`, and `lightfusion`; all three use the standard lux payload. `ambient_light_oc` is the power-appropriate endpoint (one on-change sample rather than the roughly 10 Hz `ambient_light_sm` stream). Temporary libssc r60 adds the device-selectable `LIBSSC_LIGHT_DATA_TYPE` override without changing its default, and device r48 selects `ambient_light_oc` while restoring the normal `ssc-light` proxy backend. D-Bus changed to `HasAmbientLight=true`; enabling GNOME automatic brightness produced a live 536.79-lux reading and moved both tiled panel backlights together from 1035 to 1372. A physical cover/uncover test drove lux from about 75 down to 0.18 and back to 75–80; GNOME moved both panels in lockstep, respected the flicker-free DBV floor of 560 in darkness, and recovered upward after uncovering
* [x] Fix the SLPI/`hexagonrpcd` service lifecycle. The crash was caused by missing packaged HexagonFS state (`sensors/registry`, `sns_reg.conf`, `sns_reg_version`, and `temp.json`), not resume itself. Seeding the matching stock persist registry made SLPI and reverse FastRPC stable across reboot and deep suspend; device r29 re-enables the device-specific SLPI service and hinge feeder while keeping competing generic listeners disabled
* [x] Validate compositor-driven automatic rotation in a graphical image. The firmware matrix is all zero and identity is 180 degrees wrong relative to the panels; device r29 supplies `ACCEL_MOUNT_MATRIX=-1,0,0;0,-1,0;0,0,1`. A clean reboot/login physically validated that GNOME leaves the upright display right-side up. Posture-driven topology policy remains separate work
* [x] Select and validate both default/non-default Hall SUIDs through their near/far endpoint transitions. Opt-in libssc r59 diagnostics discovered both candidates and selected each independently: `…4f52` changed only during fully-closed -> flat, while `…4f53` changed only during fully-folded-back -> flat. Each produced its initial FAR report, the endpoint NEAR transition, and the return to FAR; normal default-SUID behavior is unchanged
* [x] Suspend in all postures. Controlled 12-second RTC-woken deep-suspend cycles passed in book/tabletop (`book`, ~113°), fully folded-back (`flip-landscape-*`, ~346°), flat/open (`open-dpm`, ~215°), and tent (`tent-right`, ~247°) postures. A separate fully closed test used the real hinge path: `peek -> closed` emitted `lid closed`, logind entered `deep`, and opening emitted `lid open` and woke the SoC
* [x] Resume in all postures. Every posture cycle retained boot ID `511924a9-0fd3-4fd2-808e-806963d17922`, GNOME Shell PID 18812, sensor-proxy PID 772, and hinge-service PID 914. Orientation returned appropriately, both DSI connectors remained connected, all three IPTSD workers plus SLPI/hinge/sensor services were active, and displays with touch/pen were physically confirmed after the closed-lid wake
* [x] Make the power button wake a merely DPMS-blanked display instead of suspending an awake system. GNOME Settings Daemon previously executed its configured `suspend` action for every short power press, even while Mutter reported `PowerSaveMode=3`. The systemd GNOME 50.1 package now checks `org.gnome.Mutter.DisplayConfig.PowerSaveMode`: a nonzero value is reset to `0` and that press is consumed, while a press with lit displays retains the normal suspend action. A controlled DPMS-off test changed `3 -> 0` with no `PM: suspend entry`; the regression test then used one lit-screen press to enter deep suspend and one power-key IRQ 131 press to resume normally
* [x] Recover cleanly from an interrupted suspend during display dimming. The reproduced failure was systemd's user-slice freezer timing out on a `gnome-software` Flatpak/FUSE `fchmod`; `systemd-sleep` then failed and the old `ExecStartPost` input hook was skipped. Recovery now runs through `ExecStopPost`, which executes for both successful and failed sleep jobs. The temporary `SYSTEMD_SLEEP_FREEZE_USER_SESSIONS=0` workaround was subsequently removed so normal logind/GNOME suspend again freezes user sessions. A deliberately failed transient sleep-hook test returned all three IPTSD workers and `iio-sensor-proxy` to active without rebooting; later normal logind-managed deep-suspend cycles completed successfully
* [ ] Configure and validate touchscreen and Surface Pen wake sources. Kernel r29 made the experimental keep-powered D6 path recover reliably through every synthetic `pm_test` level, but r30-r32 proved that D6 ignores generic HID-over-SPI `SLEEP` (`0x02`) through both the output and command registers as well as legacy D3 (`0x04`): each variant still generated seven ordinary interrupts during a six-second pre-arm drain. Reverse engineering the matching Android HAL and downstream `spi-hid.ko` found no hidden low-power gesture command: the kernel's `ll_power` callback sends nothing, `SpiHidDevice::powerWake()` is a no-op, and Android's `TapToWakeDevice` merely watches ordinary left/right touch reports `0x40`/`0x42` while its captured boot explicitly force-disables tap-to-wake. GPIO84 therefore cannot safely wake deep suspend until a vendor command, separately qualified signal, or platform interrupt filter is found. Device r45 retains the reliable unbind/rebind path and does not arm GPIO84 in normal suspend; kernel r33 removes the unsuccessful wake patch and its six-second diagnostic delay from the deployed kernel while retaining the proven resume recovery
* [x] Enable the kernel facilities required by the standard pmOS base services. The arm64 defconfig omitted nftables and zram, leaving both `nftables.service` and `postmarketos-zram-swap.service` failed on every boot. Kernel r33 enables nftables/conntrack/reject support and zram with zsmalloc/zstd. A clean boot loaded the complete firewall ruleset, activated a 10.4 GiB `/dev/zram0` swap device, and reported no failed system units
* [x] Eliminate false SLPI handover error spam. Microsoft's SLPI firmware repeatedly toggles SMP2P bit 2 (`proxy-unvote` downstream) for roughly a minute after its one-shot resource handover; mainline logged each later edge as `Handover signaled, but it already happened` and produced 252 false errors on the r33 validation boot. Kernel r34 treats duplicate notifications as quiet and idempotent. A clean boot retained all three running remote processors and emitted zero handover-error entries
* [x] Diagnose Surface Pen failure after resume: D6 reports a spontaneous firmware reset and can leave its active reporting modes unusable; a full SPI-HID unbind/rebind plus hidraw udev add restores both endpoints and IPTSD
* [x] Restore touch and Surface Pen reliably after resume. A controlled kernel-r19 deep-suspend test reproduced the failure: enabling GPIO84 before D6 reset deassertion produced repeated all-zero SPI headers, exhausted recovery, destroyed the HID device, and left all IPTSD services inactive. Kernel r21's attempted IRQ-ordering correction alone was insufficient. Device r40 stops IPTSD and unbinds SPI-HID before the kernel freezes the SPI parent, then performs one bounded bind, waits for D6 readiness/udev, and recreates all virtual inputs after resume. A normal logind-managed power-key test woke through IRQ 131 (`pmic_pwrkey`); all three IPTSD devices appeared about two seconds after kernel resume and touch was physically perceived as returning immediately. The remaining single zero-header exchange during the fresh probe is harmless and no longer becomes the former repeated recovery storm
* [x] Restore both displays reliably after resume. Kernel r21 separates explicit connector `topology_enabled` from ordinary suspend/DPMS `bl_power`, preserving both tiled connector modes. Device r40 also forces A660 GPU/GMU runtime PM active across system suspend and unbinds fbcon before PM entry; this prevents `pm_prepare_console()` from modesetting both command-mode panels behind Mutter and exposing stale/corrupt buffers. Kernel r24 holds panel brightness until the first post-resume frame gate. In the final normal logind-managed test both displays stayed fully black during suspend, woke from one power-button press with no visible corruption, and touch returned without user-visible delay
* [x] Support and validate charging a compatible Surface Pen from the Duo 2. Kernel r6 models GPIO39 as an active-low fixed regulator consumed by `regulator-output`; device r31 adds `surface-duo2-pen-charger status|on|off`. A live on/off test drove GPIO39 low/high and physically lit/extinguished the attached pen's charging LED. State changes remain root-only until the Phase 34 settings UI adds narrowly scoped authentication
* [x] Wi-Fi reconnect. Three explicit NetworkManager disconnect/reconnect cycles and repeated clean deep-suspend cycles restored ath11k, WPA association, routing, and Internet traffic without a firmware crash. Follow-up testing separated a local DHCP/mesh-roaming problem from resume: the radio passed static-address traffic after roaming while the DHCP server refused a renewed lease. The saved profile and device-r34 defaults now use the permanent WCN6855 address and disable scan MAC randomization; with the already-issued lease temporarily configured statically, Internet traffic remained clean beyond the previous post-resume failure window. A later conventional-router failure was independently traced to a stale PSK: mixed WPA2/WPA3 returned status 15, while a WPA2-only control reached the four-way handshake and explicitly reported a PSK mismatch. After correcting it, NetworkManager restart and deep suspend both automatically restored WPA, ordinary DHCP, DNS, HTTPS, and Internet traffic with no ath11k/MHI error
* [x] Fix persistent wall-clock time using PMK8350's standard NVMEM-offset path. Project Mu's EFI `rtc0` becomes unreadable and its efivar implementation does not retain newly written variables, while the protected PMK8350 counter must remain read-only. Kernel r19 aliases PMK8350 as `rtc0`, disables the unusable EFI RTC in the device-specific kernel, and stores the four-byte Unix-time offset at `0x7c` in stock-unused PMK8350 SDAM41. `RTC_RD_TIME`, `RTC_SET_TIME`, alarm delivery, reboot persistence, a ten-second RTC-woken deep-suspend cycle, extended power-off through Project Mu, and a subsequent boot all pass. The generic `swclock-offset` compatibility service applied a second offset and is persistently masked by device package r25. After correcting the initially unsynchronized phone time from the workstation, a final reboot produced identical host/device epoch `1787771538`
* [x] Bluetooth reconnect. A clean RTC-woken systemd suspend dropped and restored SSH without rebooting; BlueZ reported the paired WH-1000XM4 connected again, recreated its A2DP sink, and an eight-second 880 Hz post-resume tone was physically audible. Kernel r35 subsequently enabled modular RFCOMM/RFCOMM TTY and BNEP; both modules autoloaded after reboot and BlueZ no longer reported unsupported protocols. HFP/HSP routing and Bluetooth PAN remain separate end-to-end tests
* [x] Modem reconnect. With the SIM unlocked and the APN bearer connected, a clean RTC-woken deep-suspend cycle retained the boot ID and ModemManager PID. The modem returned directly to LTE+5G NR home registration, packet service reattached, bearer 1 recreated `qmapmux0.0` with its static IPv4 configuration, and five interface-bound Internet pings completed with zero loss. A locked SIM correctly remains a manual prerequisite after a cold MPSS boot
* [x] Touch/display/GPU/audio survive resume. Clean systemd-managed deep-suspend cycles retained the boot ID and GDM process, restored both displays on the first wake, recreated D6 plus all three IPTSD services, and physically validated touch and pen. The final device-r40/kernel-r24 power-button test used the normal logind/GNOME path, recorded IRQ 131 (`pmic_pwrkey`), woke from one press without visible display corruption, and returned touch without user-visible delay. The Surface Duo 2 ALSA card retained all playback PCMs and a post-resume hardware speaker tone was audible. Wi-Fi, SLPI, hinge, and sensor-proxy recovery passed in the earlier combined cycle
* [x] 100+ suspend cycles. After a 20-cycle validation run, the final RTC-woken test completed 100/100 deep-suspend cycles in 32m17s on one boot with the same GDM PID. Every cycle recovered both tiled display connectors, D6, all three IPTSD workers, SLPI/hinge/sensors, Wi-Fi, Bluetooth, USB networking, and GPU/GMU runtime PM; both displays and touch were physically confirmed functional afterward. Kernel suspend statistics recorded 100 successes and no failures during the run, and the kernel-only journal contained 100 deep entries/exits with no QCA, GPU/GMU, DSI/frame, suspend/resume, timeout, or crash errors. The QCA Bluetooth serdev is deliberately recreated around suspend to prevent the WCN6855 firmware wedge found by the first 20-cycle attempt
* [ ] Find and fix high suspended drain, then measure it over an unplugged hour and overnight. The original ~80% overnight loss involved repeated premature GLINK/battmgr wakes. r62's explicit IPCC child hardware disable passed a one-hour RTC test, but still lost 165 mAh. r63's syscore AOP snapshots now confirm AUDIO/DDR_AUX retention at the end of sleep, with additional HLOS/SENSOR votes for CX. Stopping the ADSP FastRPC daemon and using the native systemd suspend transaction did not remove these votes. r64's codec-vote experiment passed RTC cycles but did not change firmware retention and produced firmware devote errors. The silent speaker tests were inconclusive (GNOME volume was zero); user confirmed audio works. Phone initially restored to r63. Source review found the AFE vote reply is misparsed and its client handle never returned, so devotes use zero. r66 (#67) combines the handle fix with idle codec vote release and firmware acknowledgements. It passed two native RTC cycles, removed AUDIO from AOSS/CX retention, and ADSP sleep counters now advance. Input/sensor services recovered and no AFE errors appeared. The 925-second unplugged test passed but lost 28 mAh (~109 mA including hooks), so total drain improvement is not established. USB-backed r67 diagnostics identified stalled GCC/GMU sync_state retaining unused domains (controlled handover removes HLOS), and forced SLPI shutdown retaining SENSOR (keeping SLPI running with its wake masked removes SENSOR). Only DDR_AUX remains in the combined snapshot. The combined unplugged test passed RTC (923 seconds, 25 mAh, ~97.5 mA including hooks), with only DDR_AUX in the late-suspend CX snapshot; high drain remains unresolved. Normal r66 was reinstalled after diagnostics. Subsequent QCE isolation reduced the final Linux EBI vote to zero; together with GCC handover and SLPI retention it enabled DDR low-power entry, reversed by restoring QCE. Candidate r68 now packages QCE runtime PM, boots, passes an RTC cycle and a direct known-digest crypto test. Post-suspend crypto and four-worker known-digest tests passed; the longer r68 RTC cycle accumulated 147 seconds of DDR low-power residency. The long r68 test passed RTC with about 872 seconds of DDR low-power residency during 895 seconds of sleep, but its final battery sample was already charging, invalidating the drain comparison; a subsequent clean repeat passed RTC and lost 21 mAh over 912 seconds (~83 mA including hooks), with about 873 seconds of DDR low-power residency. Overall drain remains high; remaining HLOS/PCIe retention is the next target. HLOS/PCIe retention and unplugged/overnight drain validation remain pending; permanent GMU/SLPI fixes, audible audio and longer battery validation remain pending. Longer drain measurements remain pending; do not mark the drain fixed. Keep the ADSP processor running and the known-good PCIe workaround until validated replacements exist. Lid-open and charger-insertion wake remain temporarily unavailable; see `docs/phase30-suspend-drain.md`.
  * Latest r69 result: PCIe0 hardware retention replaces ALWAYS_ON experimentally, retaining Wi-Fi while removing HLOS in the late-suspend snapshot. The unplugged hour passed RTC and input recovery but lost 81 mAh / 3612 s (~80.7 mA, 72→70%); DDR spent ~3508 s in low power during 3590 s of sleep. This supersedes the short ~71 mA estimate as evidence of persistent high drain, not a demonstrated saving versus r68. An earlier D6 recovery failure remains a reliability concern. High drain and permanent GCC/SLPI fixes remain open; see `docs/phase30-suspend-drain.md`.
* [x] Lid close/open for sleep and wake. The SSC hinge feeder exposes a standard uinput `SW_LID` switch with the stock angle hysteresis; logind suspended at 0 degrees and opening woke the SoC automatically. Both displays and all touch/pen services recovered, and the hinge/SLPI services remained active. Raw identification of both Hall endpoints remains a separate diagnostic item
  * November 12 Pocketblue follow-up: native closed-end Hall daemon and paired Rust-input/modem/Shell resume fixes passed physical reopening and three RTC cycles. Permanent packages now boot and pass runtime/recovery checks; the user confirmed touch/pen recovery after a closed-lid cycle, with logs showing about 86 seconds suspended and SLPI wake on reopening. A post-boot cycle woke early on ADSP/IPCC client2, so closed-sleep stability, intermittent lock-screen stalls and long-sleep/drain validation remain open. See `docs/phase30-suspend-drain.md` and `artifacts/sleep-lid-20261112/`.
* [x] Fix `iio-sensor-proxy` 100% CPU usage caused by probing the absent TXC `ambient_light` SSC SUID. The initial late udev override omitted `ssc-light` and immediately removed the 99.7%-CPU busy loop. The final configuration safely restores ambient light: Duo-specific libssc selects the firmware's real `ambient_light_oc` endpoint before the udev rule advertises `ssc-light`, so discovery completes rather than entering the non-blocking synchronous wait. Low idle CPU, `HasAmbientLight=true`, live lux, and automatic brightness were validated together; see `docs/iio-sensor-proxy-cpu-spin.md`
* [x] Fix the clean-boot SSC discovery race: `iio-sensor-proxy` can be D-Bus-activated before SLPI finishes its asynchronous registry discovery and exits successfully with no sensors. Device r30 orders it after the Duo 2 SLPI service and retries that clean exit every three seconds; the forced-race boot retried once and recovered, while the final package-owned reboot succeeded on its first invocation with `HasAccelerometer=true` and the correct orientation
* [x] Restore autorotation after clean login and suspend without replacing the sensor-proxy D-Bus owner. Two independent bugs were fixed. Temporary Mutter r4 carries the generic phone fix that balances the unmanaged-orientation inhibit state; live GDB had proven the old flow reached `inhibited_count=-1` and never called `ClaimAccelerometer`. Temporary proxy r60 handles `SIGUSR1` in-process and reconstructs the claimed `SSCSensorAccelerometer`, including fresh discovery and a new libssc client; device r43 sends that signal ten seconds after resume. A clean GDM-to-user login claimed automatically and reported all four orientations without a settings toggle. The final 12-second RTC-woken regression retained proxy PID 772 and GNOME Shell PID 18812, then again physically reported `normal`, `right-up`, `bottom-up`, `left-up`, and `normal`
* [x] Recover autorotation after the overnight premature-wake/ADSP-restart sequence. The initially wrong orientation was transient; after the device and SSC services recovered, the visible desktop mapping was confirmed correct again. Keep the repeated-cycle regression covered by the suspended-drain stress test

---

# Phase 34 - Userspace Settings
* [x] Expose pen charging on/off in Plasma Mobile quick settings via `surface-duo2-pen-settings`; state is read from the regulator-output attribute and changes are limited to the `surface-duo2-pen-charger` helper through a wheel-only sudoers rule
* [ ] Expose touchscreen calibration and the current display mode (both displays, left only, right only) in userspace
* [ ] Create a cli app to change settings
* [x] Provide the initial display-mode CLI: `surface-duo2-display-mode status|both|left|right` controls DRM topology and keeps touch/pen mapping synchronized
* [ ] Create a gui app on top of cli, this should also be able to handle fine grained touchscreen/pen calibration

# Phase 35 - Gnome
* [ ] extension that exposes device configurations in quick settings
* [ ] improved duo osk (different options)
* [ ] insert buffers on shell elements around the hinge (top bar and app dock ) 

---

# Phase 33 — Standard postmarketOS packaging and deployment

Replace the development-only deployment process with the normal postmarketOS
installation and upgrade lifecycle. Routine kernel updates must not require
manually copying files from the host or rebuilding the complete rootfs.

## Packages

* [ ] Clean `device-microsoft-surface-duo2` package with no local-workspace assumptions
* [ ] Maintainable `linux-microsoft-surface-duo2` package containing the config, patch series, DTB, modules, and kernel release metadata
* [ ] Project Mu UEFI package or a clearly versioned and verified external dependency
* [ ] Reproducible user-assisted `firmware-microsoft-surface-duo2` package built from the official Microsoft recovery image without committing proprietary blobs
* [ ] Package the ESP boot-manager configuration and default/rollback boot entries
* [ ] Package display, touch, sensor, modem, audio, and power-management configuration
* [ ] Remove temporary development-only package conflicts, provider pins, scripts, and hard-coded paths

## Initial installation and flashing

* [ ] Describe the existing `pmOS-ESP` and `pmOS-root` GPT layout in `deviceinfo`
* [ ] Verify Fastboot exposes both custom partition names and reports their exact sizes
* [ ] Generate separate sparse FAT boot/ESP and ext4 root images by default
* [ ] Make `pmbootstrap flasher flash_rootfs` target only `pmOS-root`
* [ ] Provide a safe initial/recovery operation for provisioning `pmOS-ESP` without touching `boot_a`, which contains Project Mu
* [ ] Blacklist Android and Qualcomm firmware partitions from generic pmbootstrap flashing operations
* [ ] Validate a clean `pmbootstrap init` → `pmbootstrap install` → flash workflow from an empty work directory
* [ ] Validate reinstalling the root filesystem while retaining a known-good Project Mu and recovery path

## Package-manager kernel updates

* [x] Mount `pmOS-ESP` at a stable location during normal pmOS operation (`/dev/sda8` is persistently mounted as vfat at `/boot`)
* [x] Integrate the kernel package with `postmarketos-installkernel` and `boot-deploy` (the r34 -> r35 APK upgrade regenerated initramfs and deployed the kernel, DTB, EFI boot manager, and systemd-boot entry automatically)
* [ ] Atomically deploy the kernel, DTB, initramfs, systemd-boot configuration, and required EFI files to `pmOS-ESP`
* [ ] Keep a known-good rollback boot entry and previous boot artifacts during upgrades
* [ ] Ensure an interrupted or failed package upgrade leaves at least one bootable entry
* [ ] Verify `apk upgrade` installs a new kernel and modules without any host-side flashing or copying
* [ ] Verify kernel-package removal and downgrade preserve a bootable rollback path
* [ ] Verify initramfs regeneration after device, firmware, and kernel-module package changes

## Lifecycle validation

* [ ] Validate actual encrypted-root boot with `unl0kr`, both Duo 2 touch panels, retry handling, USB-keyboard fallback, and clean input handover after `switch_root` (moved from Phase 30 on September 11; schedule with reinstall/deployment testing). Live-system touch and keyboard-only UI tests passed, but did not unlock LUKS or test cold initramfs startup. Device r58 source includes D6 discovery/worker lifecycle checks and framebuffer force-refresh; resolve the `pd-mapper` build dependency blocker and verify package/initramfs contents before deployment. See `docs/phase30-fde.md`

* [x] Upgrade between two kernel package revisions on-device (r34 -> r35 through `apk`; the rebooted kernel and RFCOMM/BNEP modules matched r35)
* [ ] Upgrade the device and firmware packages on-device
* [ ] Reboot repeatedly into the newly selected and rollback kernels
* [ ] Confirm rootfs-only flashing does not modify Project Mu or the ESP
* [ ] Confirm ESP recovery does not modify the root filesystem
* [ ] Document backup, clean install, upgrade, downgrade, rollback, and recovery procedures
* [ ] Add package lint/build checks suitable for eventual pmaports submission

### Milestone

* [ ] **A user can install pmOS with the standard pmbootstrap flow and subsequently receive kernel, DTB, initramfs, firmware, and device-configuration updates through `apk upgrade` without manual host-side deployment**

---

# Phase 21 — Cameras

* [ ] Enumerate sensors
* [ ] CAMSS
* [ ] Sensor drivers
* [ ] Actuators
* [ ] Calibration
* [ ] Raw capture
* [ ] libcamera
* [ ] ISP integration
* [ ] Video

Cameras remain non-blocking for an initial high-quality port.

---

# Phase 22 — Fingerprint reader

Treat this as a **major optional project**, not a normal bring-up task.

* [ ] Identify exact fingerprint sensor
* [ ] Identify bus and power/reset requirements
* [ ] Determine whether communication is direct or mediated by trusted firmware
* [ ] Determine whether a TEE/QSEE trusted application is required
* [ ] Locate and understand Android HAL interaction
* [ ] Determine whether enrollment/matching occurs on sensor, AP, or TEE
* [ ] Determine whether protocol is encrypted/authenticated
* [ ] Investigate availability of public documentation
* [ ] Investigate existing Linux/libfprint work for the sensor family
* [ ] Capture Android-side protocol behavior where legally/practically possible
* [ ] Implement kernel transport driver if required
* [ ] Implement userspace/libfprint backend if feasible
* [ ] Handle secure storage/enrollment
* [ ] Integrate with PAM
* [ ] Integrate with Plasma lock screen
* [ ] Evaluate security implications before enabling authentication use

### Milestone

* [ ] **Fingerprint works only if it can be implemented without compromising authentication security**

Failure to complete this phase should **not** prevent the Duo 2 from being considered a complete everyday Linux port.



---

# Phase 24 — Generic dual-screen desktop support

* [ ] Treat both OLEDs as separate Wayland outputs
* [ ] Define generic internal output grouping
* [ ] Preserve physical hinge gap
* [ ] Independent panel enable/disable
* [ ] Group-level fullscreen/spanning
* [ ] Generic `move to other output`
* [ ] Prototype in KWin
* [ ] Keep Surface Duo specifics outside compositor core

---

# Phase 25 — Duo posture daemon

`duo-postured`

* [ ] Read hinge angle
* [ ] Read orientation
* [ ] Expose posture through D-Bus
* [ ] `CLOSED`
* [ ] `BOOK`
* [ ] `FLAT`
* [ ] `TENT`
* [ ] `LEFT_ONLY`
* [ ] `RIGHT_ONLY`
* [ ] `FOLDED_BACK`
* [ ] Automatically power unused OLED off
* [ ] Move windows before disabling an output
* [ ] Support manual override
* [ ] Handle boot and resume in arbitrary posture

---

# Phase 26 — Double-tap screen switching

* [ ] Implement only in one-screen/folded-back mode
* [ ] Use a clean gesture source
* [ ] Avoid stealing raw touchscreen events if possible
* [ ] Generic `switch active internal output` action
* [ ] Enable target panel
* [ ] Move workspace
* [ ] Disable previous panel
* [ ] Update touch mapping
* [ ] Debounce
* [ ] Configurable/disableable

---

# Phase 27 — Plasma Mobile integration

* [ ] Boot Plasma Mobile
* [ ] Correct scaling/orientation
* [ ] Two-output operation
  * KWin 6.8 tiled-monitor fork backports the upstream `!1174` DRM tile-group
    support, adds rotation-aware tile viewports and tiled touch input mapping,
    and packages as `kwin-6.8.2-3.fc44.duo2.4`. Source, spec and validation
    checklist: `pocketblue-packages/surface-duo2/kwin/`. The Plasma Mobile task
    switcher also has an Android-style two-app split that follows rotation
    (left/right in landscape, top/bottom in portrait) without convergence
    mode. Opening another app from recents or a fresh launch replaces the
    focused split half, the peer is unminimized, and exiting split restores
    both apps full-screen. The split pair is kept explicitly and the
    replacement slot is enforced for two seconds so late client maximize
    requests cannot leave a new app full-screen; hardware-validated
    2026-12-03/04/06.
* [ ] Dynamic panel enable/disable
* [ ] Posture daemon integration
* [ ] App spanning
* [ ] Active-screen switching
* [ ] Book mode
* [ ] Flat mode
* [ ] Single-screen mode
* [ ] External display behavior
* [ ] Upstream generic KWin pieces

---

# Phase 28 — Phosh integration

* [ ] Boot Phosh
* [ ] Correct scaling/orientation
* [ ] Dual outputs
* [ ] Dynamic output switching
* [ ] Posture daemon integration
* [ ] Document limitations

---

# Phase 29 — External display / desktop mode

* [ ] DisplayPort Alt Mode
* [ ] Hotplug
* [ ] External audio
* [ ] Keyboard/mouse dock
* [ ] Charging while docked
* [ ] Desktop layout
* [ ] Suspend/resume while docked

---

# Phase 31 — Thermal/endurance testing

* [ ] CPU stress
* [ ] GPU stress
* [ ] CPU+GPU
* [ ] Dual 90-Hz displays
* [ ] Wi-Fi
* [ ] Cellular
* [ ] Charging under load
* [ ] Multi-hour daily-use tests

---

# Phase 32 — Upstreaming

## U-Boot (parallel upstream effort)

* [ ] Submit generic SM8350 support improvements
* [ ] Submit Surface Duo 2 board support
* [ ] Add documentation for temporary boot through Project Mu UEFI
* [ ] Avoid carrying downstream-only boot hacks

## Linux

* [ ] DTS improvements
* [ ] Panel drivers
* [ ] Touch
* [ ] Hinge sensor
* [ ] Audio
* [ ] Battery/charger
* [ ] Generic SM8350 fixes

## postmarketOS

* [ ] Project Mu UEFI integration and recovery documentation
* [ ] Device package
* [ ] Firmware packaging
* [ ] Installer/recovery docs
* [ ] Hardware matrix

## KDE / Phosh

* [ ] Upstream only generic dual-screen/multi-output improvements
* [ ] Keep posture and Duo gesture policy external

---

# Recommended development order

1. **Recovery and stock backups**
2. **Project Mu UEFI in Android `boot.img`**
3. **Project Mu loads replaceable EFI-stub Linux + DTB + initramfs**
4. **Mainline boot + UFS**
5. **USB SSH**
6. **DTS cleanup**
7. **GPU**
8. **One display**
9. **One touchscreen**
10. **Second display**
11. **Second touchscreen**
12. **Hinge sensor**
13. **Wi-Fi**
14. **Battery/charging**
15. **Thermals + CPU power management**
16. **Suspend**
17. **Audio**
18. **Bluetooth**
19. **Plasma Mobile**
20. **Posture daemon**
21. **One-screen mode**
22. **Dual-screen app spanning**
23. **Modem**
24. **Surface Pen**
25. **Standard pmbootstrap packaging, flashing, and on-device upgrades**
26. **Cameras**
27. **Fingerprint reader**
28. **External-display polish**
29. **Upstreaming and long-term maintenance**

# Definition of a complete everyday port

* [ ] Project Mu UEFI-based boot flow
* [ ] Standard pmbootstrap installation and package-manager upgrade flow
* [ ] Mainline kernel
* [ ] Internal storage
* [ ] USB
* [ ] GPU
* [ ] Both displays
* [ ] Both touchscreens
* [ ] Wi-Fi
* [x] Bluetooth — Pocketblue Fairbuds XL pairing, AAC playback, reconnect and post-suspend playback physically verified November 12–13. Boot-time factory-address provisioning remains a separate follow-up; see `docs/phase14-bluetooth.md`.
* [ ] Battery/charging
* [ ] Buttons
* [ ] Sensors
* [ ] Hinge sensing
* [ ] Audio
* [ ] Suspend/resume
* [ ] Plasma Mobile
* [ ] Reliable one-screen mode
* [ ] Reliable two-screen mode
* [ ] Reliable app spanning

**Fingerprint and cameras are explicitly not required to reach this milestone.**
