# Rust touch runtime integration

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

Retained pen suppression (2026-11-11): `pen_gate` combines the pen-service
proximity lock with retained controller pen flags for each receiver. Missing
status or an idle read cannot clear a pen flag. Explicit clears are processed
while blocked; both receivers and the lock must clear before resuming touch.
Tracker state resets once after suppression, before processing more contacts.
This fixes the trial loop clearing a controller-only block at the next read.
It follows the existing retained metadata policy, while conservatively blocking
both touch panels; it is not spatial palm rejection or complete pen integration.

All 12 library tests pass on host and ARM64, including three new regression
cases; strict all-target Clippy passes. ARM64 `--check` succeeds without uinput
or controller writes. The candidate is `/var/tmp/duo2-touch-pen-gate-trial` only;
the prior inactive trial-service executable is unchanged. Original input services
and GNOME PID 2686 remain active. Live suppression/resumption validation is still
pending on the isolated diagnostic seat. A receiver that never supplies a clear
can retain suppression; do not promote this candidate without live checking.
Evidence: `artifacts/touch-re-work/touch-pen-gate-20261111-01/arm64-check.log`.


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


Ownership hardening (2026-11-11): the emitting Rust trial now acquires
`/run/duo2-rust-touch.lock` and refuses to open HID/create uinput while either
original touch worker is active or while the pen worker is inactive. Read-only
validation and isolated diagnostics remain available alongside original workers.
ARM64 check mode passed; attempts with originals active and with the emitter
lock held failed before controller access. All original services and GNOME PID
47614 remained active. Release build and strict binary Clippy pass. The updated
binary is staged in the inactive trial service, with `.pre-owner-check` retained.
This does not complete production lifecycle, posture or firmware-only support.
Evidence: `artifacts/mutter-proximity-fix-20261111/touch-ownership-check.log`.


Latest visible pen trial (2026-11-11 local): the user confirmed hover, drawing
and finger touch worked, but GNOME crashed to login and they logged in again.
The core confirms a Mutter 50.5 null-tablet dereference on proximity-out from
the virtual Duo pen. The preceding event sequence is still unknown. Original
iptsd pen and both touch workers are active; emitting Rust trials remain paused.
A defensive source patch is prepared but has not been built or deployed.
Evidence: `artifacts/touch-re-work/pen-envelope-visible-20261111-01/analysis.md`.


The new touch pipeline is being ported from the validated standalone Python
reference into `tools/duo2-touch-core`. Python remains an offline reference and
validation tool. The original iptsd pen and per-panel touch workers
are currently the deployed input stack. The first visible Rust touch trial failed: the
user reported no touch during the trial and still no touch after its first rollback.

## Implemented input stages

- Strict D6 touch envelope and auxiliary record decoding, including mixed
  pen/touch report families, 630-byte heat payloads, firmware blobs with raw
  float bits, opaque telemetry and explicit unsupported-section errors.
- Retained per-panel heat, cycle, noise and pen-status metadata, with matching
  cycle pairing (including cycle zero) and the existing noise/status merge rules.
- Detector input assembly for the tested flat, paired geometry: 30 x 21 per
  receiver, 288-byte stride, region 1 selected for sensor stitching, and a
  padded trailing heat row. Scan-window storage persists between packets.

These input stages do not themselves produce tracked contacts or Linux events.
Horizontal sensor layouts, posture changes and unpaired routing are not covered
by the current fixed geometry. Do not interpret sensor region 1 as a desktop
left/right identity. The selected stitching region comes from the existing
private profile and is not a display mapping.

## Validation (2026-11-10)

Host packet decoding matches the Python decoder for all 19 saved recordings:
356,788 packets, complete auxiliary fields and heat bytes compared. A separate
stateful comparison matches all retained fields after every packet, including
SHA-256 of both complete heat buffers and scan-window buffers, and produces
178,339 paired detector inputs. The paired count deliberately excludes later
firmware-only and irregular-only tracker passes; it is not a final contact count.

Another 4,882 valid/malformed cases cover supported record families, truncation,
mutated envelopes, unsupported sections and record-count bounds. Success/failure,
valid outputs, and auxiliary error offset/code agree. ARM64 runs reproduce the
host checker output for these cases. Four Rust unit tests and strict all-target
Clippy pass.

Evidence:

- `artifacts/touch-re-work/touch-rust-packets-20261110-01/`
- `artifacts/touch-re-work/touch-rust-pairs-20261110-01/`

Full corpus ARM64 input-assembly replay passed: all 356,788 packets and 178,339
paired inputs produce the identical checker output hash as the host:
`e15d156a5ceeb5f22a7b6b09ebfba15088e83a9de343394dd21cf9a64dcb55e2`.
See `arm64-verification.json`. This includes decoding and every retained pairing
state, but not comparison of auxiliary fields unused by pairing on ARM64; those
fields have full host-corpus coverage plus ARM64 synthetic cases. Validation binaries
live in `/var/tmp/duo2-touch-rust-20261110-01` only. They do not read hidraw or
emit Linux input events.

## Integrated pipeline checkpoint (2026-11-10)

The composed paired pipeline now includes all detector policy, palm/tap/pen
rejection components, reports and grouping, firmware-only conversion and
handoffs, and downstream persistent tracking. Tracker stages include lifecycle,
matching and separated groups, backward history, jitter, Kalman filtering,
report eligibility, closure, edge prediction and native report assembly.

Completed evidence under `artifacts/touch-re-work/`:

- `touch-rust-detector-20261110-02`: all 178,339 paired detector passes across
  19 complete recordings match reports, storage, labels, assignments and retained
  state on host and ARM64. This detector-only run excludes tracker feedback.
- `touch-rust-tracker-20261110-02`: all 178,432 tracker frames match complete
  record hashes, histories, outputs, flags, groups and counters on host and ARM64.
  The reference input path includes firmware and irregular-only passes.
- `touch-rust-pipeline-20261110-02`: all 356,788 raw packets / 178,432 output
  frames match complete 484-byte tracker outputs end to end on host and ARM64.
  Clean shadow initialization also yields exactly the same output on both. This includes
  178,339 paired passes, 89 firmware passes, four irregular-only passes and
  16 firmware-to-detector handoffs; 15 auxiliary packets produce no output.
- `touch-rust-tracker-stages-20261110-01`: 4,000 synthetic composed stage cases
  match on host and ARM64, covering coordinates, updates, closure and output.
- `touch-rust-tracker-motion-20261110-01`: 4,000 host motion/Kalman cases.
- `touch-rust-tracker-state-20261110-02`: 4,000 host lifecycle/history/jitter
  cases, including all four history routes (finished, seed, direction, threshold).
- Detector component checks include 4,000 palm operations, 3,200 combined policy
  cases, 6,000 lifecycle actions, 1,200 assignment workspaces, 1,500 matching
  frames, and 4,986 feature/classifier cases. The last also matches on ARM64.

The standalone Python reference supplies expected results; no native library
or emulator is loaded by these Rust replays. Exact replay is evidence for the
recorded contexts, not a claim of full Android behavior on every live posture.

## Live Linux receiver discovery

`touch-rust-shadow-20261110-01` is a successful 15-second idle transport check:
19 reads, no touch packets. All original input services remained active.

The user then performed a 30-second finger-only check on both screens, including
inner edges and two-finger movement (`touch-rust-shadow-20261110-02`). The reader
accepted 1,255 heat packets without errors but produced zero paired frames.
Linux receiver counters are independent, unlike the synchronized Android
recordings: region 0 contributed 1,148 packets and region 1 contributed 107.
Waiting for equal cycle numbers is therefore inappropriate for this live mode.

The new `independent` adapter gives each receiver its own complete engine and
supplies neutral heat for the opposite panel. It does not alter the paired
reference implementation. `touch-rust-independent-20261110-02` replays all 1,255
live packets against two isolated Python engines: every frame matches, with
737 and 59 contact reports respectively, on host and ARM64. Every output also passes native-to-Linux
mapping, expected-panel and type-B slot checks. This is heat-only, flat,
inactive-pen adapter evidence, not yet a live output trial.

## Linux mapping and deployment status

`linux_touch` derives extents from the touch report profile, independently of
the pen implementation. Each physical panel maps to its entire local range;
the existing udev half-desktop transforms perform desktop placement once.
Tests cover both inner edges, the hinge interval, monotonic mapping, panel
migration, absent contacts, rejection and repeated release. No physical gap is
normalized into drawable desktop width.

`touch-shadow` accepts only exact checksummed research profiles and a pinned D6
descriptor. Its tracker starts from zero with explicit geometry fields; it does
not import native pointer fields from research record snapshots. File replays
can select the same clean initialization with `pipeline-check --clean`.

The bounded Rust touch trial was activated briefly and failed user validation.
Do not infer working Linux input from its detector contact counters.
Remaining deployment work: firmware-only receiver coordinate handling,
pen proximity/palm and posture coordination, final profile packaging, uinput
production transport/controller ownership, tested fallback, and physical
inner-edge/multitouch validation before replacing the original touch workers.
The working Rust pen service remains active.

The final nine library tests, all binary builds exercised by the suite, strict
Clippy and Python syntax checks pass. The updated shadow binary is staged in
`/var/tmp/duo2-touch-rust-20261110-01/`; the next step awaits user readiness for
a 30-second live independent-adapter check (left, right, then both).

## Live independent shadow and staged output trial (2026-11-10)

`touch-rust-shadow-20261110-03` is the second user-guided 30-second capture
(left, right, then both). It accepted 1,980 packets, including two telemetry-only
packets, and emitted 1,978 shadow frames / 1,895 contact reports. Receiver frame
counts were 725 and 1,253. Both ended with zero active contacts; each reached
three simultaneous contacts. No pen context was observed and no errors occurred.
Every live ARM64 output exactly matches host replay, which independently matches
the Python reference (`touch-rust-independent-20261110-03`). This verifies shadow
processing; it does not measure end-to-end visible input latency.

`touch-trial` now provides a bounded uinput transport using per-panel pixel axes,
existing device identities/udev placement, type-B slot events, 100 ms receiver
silence release, and the Rust pen service's proximity lock. Pen activity releases
all touch contacts; returning from pen activity resets receiver tracking.
Controller activation uses the existing iptsd D6 arm/active feature sequence.
Unvalidated live firmware-only reports fail the trial instead of emitting
coordinates. This is a flat-topology trial, not the final general runtime.

Staged paths:
- `/usr/local/libexec/duo2-rust-touch-trial-20261110-01/touch-trial`
- `/usr/local/libexec/duo2-rust-touch-trial-20261110-01/run-trial`
- `/etc/systemd/system/duo2-rust-touch-trial.service`

The corrected launcher requires all three original input units to be active,
stops the shared target, restarts pen, and runs touch for 30 seconds.
`ExecStopPost` restarts the complete original target; systemd enforces an
55-second runtime limit. The service is not enabled. The first trial and its
failed user validation are recorded below.
A systemd preflight successfully validated identity, descriptor, profiles and pen
lock access without controller writes or uinput creation (61 ms runtime).
Service syntax verification and strict Clippy pass. Physical Rust output still
requires a successful user-observed trial. All three existing
input services were confirmed active after staging.

## Failed visible trial and recovery (2026-11-10)

The first trial ran from 21:47:30 until approximately 21:48:01. It processed
contacts on both receivers, but the user reported that neither screen responded
and touch remained unavailable after rollback. No physical mapping or usability
validation passed. Evidence: `touch-rust-visible-20261110-01/trial-and-restore.log`
under `artifacts/touch-re-work/`.

Stopping individual touch workers also stopped `surface-duo2-input.target` and
its PartOf pen worker. The launcher now deliberately stops the target, starts
the pen worker before Rust touch, and restores the complete target on exit.
The corrected daemon checks pen-service health. Corrected preflight passed
without creating input devices or writing controller features; no second visible
trial has been started. These changes fix the observed service lifecycle error,
not yet the unexplained lack of visible touch.

The complete original target was restarted at 21:50:37. Both original touch
devices and the Rust pen device reappeared; all services are active and libinput
recognizes both touchscreens. GNOME logged a duplicate touch-down error at
21:48:02 during the first rollback. The user subsequently confirmed touch works again after the complete target
restart. Service activation alone had not established functional recovery.

## Isolated kernel/libinput verification after recovery

`touch-rust-transport-20261110-01` records a successful synthetic transport check
and timed replay of the saved 30-second Linux shadow recording through the full
Rust independent pipeline, mapping, encoder, uinput and libinput on ARM64.
The diagnostic devices use `seat-duo2-check`; the executable verifies udev seat
isolation before emitting. They cannot drive the seat0 desktop. The replay does
not open hidraw or modify the working services.

All 1,978 frames (725/1,253 by receiver) replayed. Libinput reported 73 touch
downs, 73 matching releases and 1,372 motions, with no kernel/protocol errors.
Both diagnostic devices were removed at exit; all four original units remained
active. See `verification.json` and `replay-libinput.log`. This demonstrates the
transport accepts saved input, not that the failed visible trial is explained.

A new `--isolated-shadow` diagnostic mode runs the actual live trial loop with
read-only HID access, no controller feature writes and separate-seat devices.
Original workers remain active. Pen service health is now checked even when
HID reads would block. Live comparison is pending user readiness.

## Live isolated output (2026-11-10)

The user-guided 30-second diagnostic passed with original workers active.
`touch-rust-isolated-live-20261110-01` records 2,492 frames (887/1,605 by
receiver), 3,220 contact reports, and no timeout releases. The diagnostic
libinput seat received 68 downs, 68 releases and 2,767 motions; the concurrent
original-device monitor received 73 downs, 73 releases and 2,634 motions.
Neither monitor logged protocol errors. Monitor windows and algorithms differ:
these counts are not a measure of lost touches or Android parity. All original
units remained active, and diagnostic devices were removed.

This verifies the live Rust processing/event path while original workers own
controller activation. The failed visible trial remains unexplained; controller
ownership, service transition and compositor integration still require a
visible trial. The staged trial is now 30 seconds with a 55-second systemd cap,
keeps pen active during Rust touch, and restarts the complete original target
on exit. It has not yet been rerun. Capture libinput seat0 touch events and
GNOME's input device file descriptors during that trial, rather than relying
only on daemon contact counters. Updated systemd preflight passed without
controller writes or uinput creation; all original units remained active.

## Second visible window (2026-11-10, 22:36)

The corrected 30-second trial completed and restored the complete target.
GNOME held the input device nodes and libinput recognized both Rust touchscreens;
the pen service stayed active. Rust received zero touch frames. The user
confirmed they missed the window and touch works after restoration. This is
service/registration/rollback evidence, not a failed touch detection test or a
physical Rust validation pass. Evidence: `touch-rust-visible-20261110-02`.
Wait for explicit readiness before another timed visible test.

## Third visible window (2026-11-10, 22:38)

After explicit readiness, the 30-second trial accepted 1,032 frames (576/456
by receiver) and 1,073 contact reports. Seat0 libinput accepted 35 matching
down/up pairs on the Rust left device and 41 on the right, with 242/430 motions
and no protocol errors. One receiver-silence timeout released contact. The
raw single-touch event4 device also emitted two balanced contacts in the captured
window; do not attribute every desktop event solely to Rust.

Pen remained active during the trial. The trial exited successfully and the
complete original target restarted; all original units are active. Evidence:
`touch-rust-visible-20261110-03`. User feedback about visible behavior, edges
and restored touch remains pending. This is not yet a physical validation pass.

### Display interruption reported after third trial

The user reported another display-server crash and clarified that touch worked
but the test cut short before they could assess expected behavior. Mark this
trial incomplete, not a physical or stability pass. No further visible test
is running. GNOME still has PID 2775, unchanged from before the trial; its D-Bus
Peer.Ping succeeds. No core dumps, GDM restart events, or GPU fault were found
in the checked window. A 23 ms input-processing lag warning occurred just before
the trial. The daemon reached its planned 30-second finish and rollback completed.
These facts do not explain or rule out the user's observed temporary freeze.
Evidence: `crash-diagnostics.log`, `display-health.log`, and `transition.log`
in the third trial directory. Await clarification of the visible interruption.

### Confirmed pen failure and fallback before the trial

Detailed unit logs reveal that the Rust pen daemon failed at 22:37:57 with
`unsupported pen envelope`, triggering its rollback service. That removed the
Rust override and restarted the shared input target. The third touch trial
started two seconds later with the original iptsd pen worker, despite the unit
being active. Earlier statements that the pen service stayed active do not
establish that the Rust pen implementation stayed active.

The user clarified that the screen remains frozen and they cannot distinguish
display from touch failure. Both DSI outputs are enabled, GNOME responds to
D-Bus, and the screen saver is inactive. The complete original input target was
restarted again at 22:42:28; recovery confirmation is pending. Do not restart
visible trials until this is resolved. The trial launcher now checks the pen
ExecStart implementation before stopping anything, so an active fallback cannot
silently satisfy its prerequisite. The pen envelope failure needs investigation;
the failing raw frame was not retained in the emitting daemon's log.

### Recovery attempt at 22:46 UTC

The user confirmed the full input restart did not resolve the frozen screen.
GNOME rejected FocusSearch over D-Bus, so no overview redraw occurred.
PowerSaveMode was then set to off (3) and on (0) through Mutter's exposed
DisplayConfig property. Both calls succeeded. Kernel logs show both DSI panels
reinitialized, TE transitions present and brightness restored after first frame.
The desktop session was preserved; no GDM restart or reboot was performed.
Functional recovery is awaiting user confirmation. Evidence:
`display-power-recovery.log` in the third trial directory.

### Authorized display-manager restart at 22:48 UTC

The user confirmed the display power cycle did not recover the screen, then
authorized a display-manager restart after being informed it closes apps.
GDM restarted successfully; the old user shell was replaced by greeter PID
38677. GDM, the shared input target, and all original input workers are active.
Visual responsiveness still needs user confirmation. Rust trials remain stopped.
Evidence: `gdm-recovery.log` in the third trial directory.

### Recovery confirmed and pen routing fix staged

The user confirmed successful login after GDM restart. The original iptsd
workers remain active. The pen-envelope failure is now reproduced and fixed
offline by recognizing fully validated heat-touch reports on shared pen IDs.
See `docs/pen-manager-runtime.md` for 142,378 host/ARM64 routing checks and
limits. Corrected pen is staged for read-only shadow only; visible Rust touch
trials remain paused until pen integration is revalidated.
