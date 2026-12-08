# Pen manager and runtime reconstruction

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


Crash-fix work (2026-11-11): isolated ARM64 `pen-transport-check` passed 40
balanced, ordered proximity cycles and 40 contact pairs through kernel/libinput,
including 20 eraser switches and repeated idle releases. GNOME PID 47614 and
all original input services were unchanged. This synthetic result does not
reconstruct the crashing live event sequence. A matching Fedora 50.5 source
build and real Mutter proximity-out regression are in progress; see
`tools/mutter-fixes/README.md`. No compositor change has been deployed.


Latest visible pen trial (2026-11-11 local): the user confirmed hover, drawing
and finger touch worked, but GNOME crashed to login and they logged in again.
The core confirms a Mutter 50.5 null-tablet dereference on proximity-out from
the virtual Duo pen. The preceding event sequence is still unknown. Original
iptsd pen and both touch workers are active; emitting Rust trials remain paused.
A defensive source patch is prepared but has not been built or deployed.
Evidence: `artifacts/touch-re-work/pen-envelope-visible-20261111-01/analysis.md`.


Latest live check (2026-11-11 local time): corrected pen passed a user-guided
30-second read-only finger/pen shadow with 5,300 frames (2,070 left / 3,230 right),
3,447 reports, 924 contact reports and no errors. All original input services
remained active. No rare shared-ID heat packet occurred; those have saved-corpus
regression coverage. Evidence: `pen-envelope-live-20261110-01` (UTC date).
The corrected executable is staged at the existing `/usr/local/libexec` path,
with the previous binary retained as `pen-daemon.pre-envelope-fix`. The emitting
override remains absent; the original iptsd pen still controls input. Rollback
now explicitly restarts the complete input target, reflecting systemd dependency
propagation. Visible pen reactivation is pending explicit readiness.


Current deployment (2026-11-10, after recovery): original iptsd pen and touch
workers are active. Rust pen failed with `unsupported pen envelope` at 22:37:57,
triggering automatic fallback and a shared input restart. The user later needed
an authorized GDM restart to recover the frozen desktop and confirmed login.
The relationship between the input restart and desktop freeze is not established.

The envelope failure is reproduced using 30 extended touch packets in the saved
19-recording touch corpus: report IDs 0x0b/0x3d are shared with pen, and these
packets contain heat plus auxiliary envelopes rather than the pen-only envelope.
The precise live failing frame was not retained, so this reproduces the same
failure path rather than proving that frame's exact bytes.

The pen crate now reuses the owned touch packet decoder to recognize only fully
validated heat-touch packets on shared IDs. The daemon and pipeline skip those
before pen state changes. Malformed/unknown packets still reach strict pen
validation; auxiliary-only packets are not broadly suppressed. Fatal diagnostics
now include the bounded 17-byte envelope header, report ID and skipped-touch count.
The read-only observer uses the same routing rule.

Verification: 30 saved touch frames route to touch; 90 malformed variants remain
errors; all 142,258 pen payloads from seven full recordings retain identical
hashes. Host and ARM64 outputs match for all 142,378 cases, SHA-256
`cde5479c790e9386b2913f9714b2d49f6a0b5397b496e827799a6843ccd9393e`.
All 46 library tests and strict all-target Clippy pass. These are routing/payload
checks, not a rerun of all processing-stage differential checks. Evidence:
`artifacts/touch-re-work/pen-envelope-investigation-20261110-01/`.

The corrected ARM64 daemon is staged as `/var/tmp/duo2-pen-envelope-daemon` only.
A 10-second read-only shadow started cleanly, received no pen frames, exited
successfully, and left GDM and all original input units active. Live finger/pen
shadow validation is pending user readiness; no emitting Rust service was enabled.


The bounded offline pen reconstruction is integrated in `tools/touch-re/`.
Complete standalone replay passes all seven eligible existing recordings:
**142,327 frames and 199,229 processing windows**, with exact report bytes,
summary counts and storage-write events. Live Linux pen behavior remains open.

| Implementation | Native memory/instruction comparisons | Recording evidence |
| --- | --- | --- |
| Signed float-to-integer saturation | 20,013 ARM FCVTZS bit patterns | Corrected magnitude batch 02: 8 captures, 156,820 frames, 141,948 calls |
| Retained tracking and angle transfer | 12,000 cases, 3.457 seconds | Explicit tracking-enabled speed-pause pair: 12,321 frames, 4,042 calls |
| HID report packing | 12,000 cases, 24.696 seconds | 8 captures, 156,820 frames, 104,242 calls |
| Identity filtering and final report IDs | 18,000 cases, 39.543 seconds | 8 captures, 156,820 frames; helper composition batch 02 passes |
| Window preparation, reset, presence, panel routing | 12,000 cases, 27.416 seconds (run 03) | 8 captures, 156,820 frames; helper composition batch 02 passes |
| Whole manager report assembly | 3,000 cases, 12.853 seconds | 8 captures, 156,820 frames; helper composition batch 02 passes |
| Recent-pen identity insertion, eviction, protocol and local IDs | 9,000 cases, 6.626 seconds | 8 captures, 156,820 frames, 219,524 calls |

The original recording fixtures do not enable host tracking updates. Tracking
batch 01 correctly rejected zero-call runs as coverage evidence. Batch 02 creates
a separate native baseline and replacement replay, both with `--tracking-feedback`.
That pair proves equality for the declared host-loop experiment, not the actual
Android host lifecycle.

Manager helper batch 01 rejected window type 10 because the adapter initially
bounded the window type at nine. The ELF symbol
`g_PenWindowRelativeLocationOnCycle` is 34 bytes: 17 unsigned-short entries.
Preparation run 03 and helper batch 02 use that actual table bound. They retain
the distinct signed/unsigned timestamp conversions selected by configuration.

The magnitude, processing and composed first runs exposed an infinity conversion
exception. The correction saturates before Python integer conversion; finite
rounding remains truncation toward zero. Composed batch 08 was stopped after the
confirmed multiedge failure and superseded by corrected integrated batch 09.
Its cancellation record verifies that source hashes were unchanged; it is not
presented as a successful corpus replay.

The 100-component integration suite passes 226 tests. Its two private-libm tests
were initially skipped and then each passed separately with the required fixture.
All 12 verifier tests pass. Corrected composed batches 09 (100 components) and
10 (105 components) pass all seven eligible recordings. Whole-flow substitution
supersedes leaf hooks: a zero leaf-hook count is not independent leaf coverage.

The complete manager flow now passes all seven eligible recordings: **142,327
frames and 199,229 calls**. It owns processing, postprocessing, report packing,
identity/history, counters, feedback payload construction and persistence
orchestration. Initialization still comes from the private fixture. The manager's
end timer samples the replay clock; its unused diagnostic duration is omitted.
Active hardware feedback transport is rejected. Persistence uses an explicit
memory-only provider; no device or settings file is written by replay.

| Additional implementation | Synthetic native comparisons | Full recording evidence |
| --- | --- | --- |
| Statistics counters and recent-pen telemetry | 14,000 cases; latest overflow fix also passes | 8 captures, 4,131,971 calls |
| Manager statistics | 6,000 cases | 8 captures, 658,548 calls |
| Feedback eligibility and payload storage | 12,000 cases | 8 captures, 250,866 calls |
| Manager feedback orchestration | 9,000 cases | Included in complete manager replay |
| Manager persistence orchestration | 6,000 cases | Included in complete manager replay |

The newer integrated manager tests pass 18 tests, including the corrected signed
conversion and verifier suite. The initial invocation used the wrong fixture
environment variable and omitted a test module; that failed invocation is retained
and is not coverage evidence.

## Data-only runtime

`pen-standalone-tree-20261109-01` contains a direct parser/manager replay runner.
Its memory adapter exposes bounded data reads/writes and retained ABI slots,
with no instruction executor, hooks or executable library segments. Private
initialization and model extraction happen once in a separate export process.
The resulting fixture contains non-executable initialized regions and 24 lowered
model programs; it remains vendor-derived private data, not new model training
or an independent calibration source.

The standalone archive runs under `python3 -I -S`, without ELF loading, Unicorn,
Capstone or installed packages. Two independent builds and the dependency-closure
builder produce the identical 218,145-byte archive, SHA-256
`ca101fd0e84469eb4c73449bf3bd6d691812b8c728a21729f1225c9ef18f214f`.
The full speed-pause replay matches 12,321 frames and 17,247 processing windows,
including report bytes, summary counts and storage-write events. All seven eligible standalone corpus replays now pass (142,327 frames and
199,229 processing windows). Source manifests remained unchanged during replay.

The old interpolation-pause recording remains excluded from complete processing:
it reaches axis-one DFT selector 255, outside the verified bounded path. Other
stage-level eight-capture results do not remove that whole-flow exclusion.
The older slow-fast and interpolation-pause live-Android projection discrepancies
also remain unresolved. Native replay equality is not live Android parity.

Some transcendental arithmetic uses host math, matching the replay oracle
convention without claiming independent Android libm equivalence. Private ABI
layouts, initialized graphs, calibration and model data remain requirements.
These host results alone do not validate live Linux integration or physical pen
behavior. ARM64 saved-recording replay is now validated separately below. The offline validation and main integration are complete. Linux was subsequently
restored on November 9 with full image readback, successful diagnostic boot and
user-confirmed touch/login/pen function; see `input-android-roundtrip.md`.
ARM64 replay validation subsequently passed separately from the live input services.
The restored pen service still uses the saved baseline implementation.


## Reproduce standalone replay

Build the archive from the integrated sources:

```sh
python3 tools/touch-re/build_pen_data_archive.py /tmp/duo2-pen-replay.pyz
```

Run without site packages or workspace imports, supplying a matching private
fixture, descriptor and saved capture:

```sh
python3 -I -S /tmp/duo2-pen-replay.pyz \
  artifacts/touch-re-work/pen-speed-pause-data-fixture-20261109-01.zip \
  artifacts/input-android-roundtrip-20261018/android-d6-report-descriptor.bin \
  artifacts/input-android-roundtrip-20261018/duo2-stock-pen-speed-pause-20261103-01.jsonl \
  /tmp/duo2-pen-speed-pause.json
```

The output path must not exist. Fixtures are bound to capture and descriptor
hashes; region and model-program checksums are verified on load. They retain
private initialization state and must not be presented as redistributable data.
`export-pen-data-fixture.py` is a separate research exporter: its first argument
is the new fixture ZIP, followed by the normal `probe-pen-replay.py` arguments.
It requires the pinned native library and oracle dependencies for initialization
and model extraction. The standalone runner and archive do not.

The exported state precedes the first parser call. The probe has copied the first
raw packet and sequence number into scratch memory, but no packet processing has
run; replay rewrites the sequence and processes the capture from the beginning.
Private initialization layouts remain an implementation dependency, not a Linux
driver ABI. Feedback transport is disabled, persistence is memory-only, and the
fixture preserves the declared partial position/voltage initialization policy.

Evidence under `artifacts/touch-re-work/`:

- `pen-*-standalone-20261109-01-verification.json`: seven complete comparisons.
- `pen-standalone-batch-20261109-01.log`: six comparisons; speed-pause was run separately.
- `pen-data-runtime-batch-20261109-01.log`: seven no-emulation processing comparisons.
- `pen-manager-flow-batch-20261109-01.log`: seven complete manager substitutions.
- `pen-main-integration-20261109-03.json`: integrated source hashes.
- `pen-integrated-manager-tests-20261109-04.log`: 18 passing integration tests.
- `pen-speed-pause-composed-smoke-20261109-11.json`: final 111-component CLI,
  100-frame/140-window prefix; only parser and manager hooks execute because
  the owned manager directly calls its subflows. This prefix is not a separate
  full-corpus 111-component claim.

Main-source rebuilding reproduces the archive hash above. The integrated fixture
exporter also reproduces every initialized region, model program and manifest
byte of the validated speed-pause fixture. An isolated archive
prefix also matches all 100 reference frames; full corpus evidence comes from
those exact archive source modules running under `python3 -S`.


## ARM64 replay validation — 2026-11-09

Validation completed on the restored Duo under aarch64 Python 3.14.7, using
the pinned standalone archive with `python3 -I -S`. The private fixture and
capture hashes are checked by the runner. It reads saved captures only,
with no hardware feedback, uinput output or live service changes. Each replay
holds a temporary sleep inhibitor and runs at nice 10.

The host orchestrator is `artifacts/touch-re-work/run-pen-arm64-20261109-01.py`;
its log is `pen-arm64-20261109-01.log`, results and exact whole-JSON comparisons
are under `pen-arm64-20261109-01/`. The process stops on the first mismatch.
Private phone staging is `/var/tmp/duo2-pen-arm64-20261109-01`.
All seven eligible captures pass exact whole-JSON equality: 142,327 frames and
199,229 processing windows. Reports, counters, fixture provenance, simulated
storage writes and all other output fields match the validated host results.
See `pen-arm64-20261109-01/summary.json` for complete results and timing.
Six replays exceeded capture duration. These results establish cross-architecture
consistency for the saved fixtures, not real-time performance or live readiness.

| Capture | Frames | Replay seconds | Capture span seconds | Replay / capture |
|---|---:|---:|---:|---:|
| speed-pause | 12,321 | 364.31 | 76.17 | 4.78 |
| geometry-tilt | 12,518 | 78.13 | 57.89 | 1.35 |
| multiedge | 17,767 | 475.81 | 60.59 | 7.85 |
| mixed-power | 21,101 | 204.36 | 80.98 | 2.52 |
| slow-fast | 17,776 | 43.98 | 79.07 | 0.56 |
| perimeter | 41,860 | 311.97 | 129.99 | 2.40 |
| tip-geometry | 18,984 | 118.56 | 89.58 | 1.32 |

Timing includes fixture validation and result collection, uses nice 10, and is
not a controlled live-driver latency benchmark. No active input service was
replaced. Post-run system state is running, controller ready, all input workers
running with zero restarts; the replay sleep inhibitor has released. Private
staged files remain under the recorded /var/tmp path for further research.
Next: profile the slow cases, separate initialization/export overhead from
per-frame work, then design live initialization, voltage and transport adapters.
The excluded old pause capture and live Android discrepancies remain open.


## First Rust core component — 2026-11-10

The live implementation direction is Rust, with Python retained for offline
reference, extraction and regression tooling. Initial crate:
`tools/duo2-pen-core/` (library plus private JSON differential-test CLI).
No live service or input configuration was changed.

A host cProfile run of the first 1,000 speed/pause frames (1,400 windows)
matched the reference frame prefix exactly. It recorded 41,084,586 calls in
13.452 seconds under profiling. Memory-region lookup ran 2,767,979 times
(2.867 seconds cumulative); model evaluation ran 778 times (1.889 seconds
cumulative). These overlapping sampled timings are not full-corpus ARM64
benchmarks. Evidence: `pen-profile-20261110-01.{json,pstats,txt}`. An initial
direct-source invocation lacked Unicorn and failed at import; the successful
profile used the isolated standalone archive and required no Unicorn.

Rust now implements the bounded lowered-model evaluator with typed operations,
indexed registers, ordered binary64 addition, exact missing-tag handling and
checked execution/constant accesses. The crate forbids unsafe code and contains
no private model weights. This is a component port, not a full pen daemon.
JSON decoding and per-evaluation allocations remain research interfaces; the
live core still needs bounded typed state, buffers and transport adapters.

Validation passed:

- Three Rust unit tests covering ordered arithmetic, missing tags and bounds.
- `cargo fmt --check` and Clippy with warnings denied.
- All 24 private models, 132,552 vectors: every constant and adjacent double,
  signed zeros, infinities, NaNs, missing tags, random words and mixed boundaries.
- Exact output-word equality against Python on x86_64 and on the Duo using a
  statically linked aarch64-musl release build (Rust 1.90.0).

Evidence is `artifacts/touch-re-work/pen-rust-models-20261110-01/`, including
verification.json, arm64-verification.json and source-hashes.json. The private
programs/queries are research data and must not be published. Phone staging is
`/var/tmp/duo2-pen-rust-20261110-01`. The ARM64 batch took 35.54 seconds including
SSH/output transfer; host Rust took 8.87 seconds including JSON input. Python
reference generation took 170.26 seconds including vector generation and
serialization, so these timings are not a controlled language speedup comparison.

Next: port bounded signal-processing and retained state, validating each stage
against the Python oracle and then the full seven-capture outputs. Model-stage
equality does not substitute for whole-pipeline Rust replay, real-time latency
validation, live calibration/voltage initialization or hardware feedback support.

## Rust signal, history and pressure components — 2026-11-10

The typed Rust core now includes fixed-size DFT power and peak calculations,
antenna selection, phase/arccos arithmetic, SNR, retained ring history, pressure
smoothing, calibrated pressure curves/index and digital pressure decoding.
Calibration and model data remain caller-supplied private inputs. The JSON
adapters and Python subprocess bridge are offline validation tools, not the
intended live input path.

Signal/history validation: 39,157 exact differential cases on both x86_64 and
the Duo's ARM64 Linux. This includes 100 retained-history traces, floating-point
bit comparisons, exceptional arccos values and bounds rejection. Evidence:
`artifacts/touch-re-work/pen-rust-signal-20261110-01/`, including the ARM64
byte-for-byte verification. Pressure validation: 24,300 exact cases on both
architectures, including 300 smoothing sequences; evidence:
`artifacts/touch-re-work/pen-rust-pressure-20261110-01/`.

Substituting Rust models, DFT power/peak and SNR in the Python orchestrator
matches every complete output JSON in all seven recordings: 142,327 frames and
199,229 windows. Evidence: `pen-rust-bridge-20261110-01/verification.json`.
The pressure-enabled ARM64 bridge also matches the 1,000-frame/1,400-window
speed/pause prefix exactly, with nonzero calls to all four pressure functions;
see `pen-rust-pressure-20261110-01/arm64-bridge-verification.json`.

The core passes nine Rust unit tests, formatting and Clippy with warnings denied.
Ring history and smoothing currently have standalone stateful differential
coverage; they are not substituted in the integrated bridge. The bridge retains
Python parsing/orchestration and IPC overhead, so these results establish stage
integration, not a complete Rust daemon or a real-time speed claim. Remaining
work includes parser and pipeline/state-machine composition, bounded live buffers,
calibration/voltage initialization, Linux transport/uinput and feedback. Existing
Android precision discrepancies and excluded unsupported captures remain open.

The subsequent pressure-enabled host bridge also matches all seven complete
recordings (142,327 frames / 199,229 windows), including all report bytes and
retained output fields. Every recording exercised the Rust curve, second-bin,
pressure-index and combiner paths. Evidence:
`artifacts/touch-re-work/pen-rust-pressure-bridge-20261110-01/verification.json`.
Reproduce with `tools/duo2-pen-core/validate_replay.py ... --pressure`.
Source and release binary hashes are recorded in
`pen-rust-pressure-20261110-01/source-hashes.json`. The post-validation service
snapshot confirms all three live IPTSD workers active with zero restarts.
No live driver replacement was performed.

## Retained speed, pressure entry and section decoding — 2026-11-10

The Rust core now includes `speed.rs`, `entry.rs` and `sections.rs`. Speed uses
explicit profile/state with histories capped at 256 entries; entry pressure uses
an owned 80-byte snapshot to preserve the observed linear expiry scan across
retained header fields. The section decoder owns fixed 0x7000/0xECEC snapshots,
never dereferences pointer fields, and supports the reconstructed section types,
window readiness and bounded payload processing. This snapshot layout is still
a research interface; Linux transport and complete typed pipeline composition
remain separate work.

Speed validation passes 100 sequences / 20,000 updates with every retained scalar,
history, feature and output word compared on host and ARM64. Initial runs exposed
zero-division NaN differences, then an ARM64-generated NaN sign difference for
artificial zero-time input. Explicit invalid-operation handling now matches the
pinned host oracle's words across architectures; this does not establish native
Android equivalence for those artificial inputs. Passing evidence:
`pen-rust-speed-20261110-03/{verification,arm64-verification}.json`. Earlier `-01`
and `-02` attempts retain failed diagnostics and must not be treated as passes.

Pressure-entry validation passes 400 sequences / 100,000 actions on host and
ARM64, including reset, wraparound, full histories and header-crossing expiry:
`pen-rust-entry-20261110-01/{verification,arm64-verification}.json`.

Section validation passes 1,500 host cases / 2,100 actions, including complete
ready-window sequences, malformed lengths and partial mutation before errors:
`pen-rust-sections-20261110-01/verification.json`. The combined parser/speed/entry
plus previously ported stages matches the 1,000-frame / 1,400-window speed/pause
prefix. Evidence: `pen-rust-sections-prefix-20261110-01.json` and stage call counts.
All seven full speed-enabled replays match (`pen-rust-speed-bridge-20261110-02/`).
ARM64 section differential tests and combined 1,000-frame replay also match
exactly; see `pen-rust-sections-20261110-01/arm64-verification.json` and
`arm64-bridge-verification.json`. All seven full section/entry-enabled replays now match exactly; evidence:
`pen-rust-sections-bridge-20261110-01/verification.json`.

The section bridge keeps its worker snapshot and exchanges changed bytes so
Python can still perform the not-yet-ported stages. That is offline differential
scaffolding, not the live transport. No input service has been replaced.

Pressure interpolation/exit is now ported in `interpolation.rs`, using explicit
report indices to preserve aliases between the current report and history.
The core reports pending, emitted and freed slots instead of manipulating native
pointers. Host differential coverage passes 400 sequences / 40,000 actions,
including signed pressure transitions, missing samples, recovery and exit lists:
`pen-rust-reports-20261110-01/verification.json`. The combined 1,000-frame prefix
also matches exactly (`pen-rust-reports-prefix-20261110-01.json`), exercising 776
interpolation updates and two exit calls. The same 40,000 actions and combined prefix also match on ARM64; see
`pen-rust-reports-20261110-01/{arm64-verification,arm64-bridge-verification}.json`.
The full-corpus interpolation/exit-enabled run now matches all seven complete
recordings: 142,327 frames / 199,229 windows, including exact report bytes and
all result fields. Evidence: `pen-rust-reports-bridge-20261110-01/verification.json`.

## Rust read-only HID observer — 2026-11-10

`framing.rs` derives bounded input report sizes from the supplied HID descriptor
and validates numbered bundles, pen envelopes and section boundaries. Host and
ARM64 both match 3,854 oracle cases sampled from all seven saved captures,
including truncated bundles (`pen-rust-framing-20261110-01/`). The adapter finds
42 numbered input report IDs in the saved descriptor.

`pen-observe` is staged in `/var/tmp/duo2-pen-rust-20261110-01/`. It opens only the
Duo 2 D6 character node read-only/nonblocking, reads sysfs descriptor metadata,
creates a private new capture file and stops after the requested 1..60 seconds
or 64 MiB raw input. It performs no controller writes/ioctls or uinput output.
The five-second idle preflight read five valid reports (four 0xfe, one 0x2e),
28 bytes, zero framing errors and zero pen frames. Evidence is
`pen-rust-framing-20261110-01/observer-idle-5s.jsonl` and its summary/verification.
Active pen input remains to be checked with physical hover/strokes on both
panels. This observer does not run the reconstructed pen pipeline live.

The live idle capture also matches the Python framing oracle, and the Linux HID
descriptor is byte-identical to the saved Android descriptor. All three live
input services remain active with zero restarts after the observer preflight.
Eighteen Rust unit tests, formatting and Clippy with warnings denied pass.
Current source and host/ARM64 release hashes are in
`pen-rust-framing-20261110-01/source-hashes.json`.

Next hardware action requires the user: a 30-second pen hover/tap/short-stroke
capture on both panels with the USB cable connected. Do not start until the user
is ready. Staged command (as root, wrapped in a temporary sleep inhibitor):
`./pen-observe /dev/hidraw0 observer-pen-30s-01.jsonl 30` from
`/var/tmp/duo2-pen-rust-20261110-01/`. The output path must be new. Retrieve the
capture, compare framing against the Python oracle, check both panel report
families and recheck worker health. This tests Rust read/framing integration;
complete native Rust reconstruction, calibration and event output remain open.

Before the active pen capture, the user reported a device crash and reboot.
The subsequent host preflight could not reach 172.16.42.1:22; the Duo USB
network interface and device enumeration were absent. No pen recording was
started, and post-crash logs/pstore have not yet been retrieved. Crash cause
is unknown. Restore USB connectivity, inspect boot/worker health and preserve
previous-boot evidence before giving the recording cue.

## Active Linux Rust observer capture — 2026-11-10

After the reported crash/reboot, USB connectivity recovered. Boot ID:
`f3509085-7222-4b82-a40d-d53435ebd273`. All three input workers were active with
zero restarts before and after the capture; the boot ID remained unchanged.
Pstore and its systemd archive are empty. The current journal reports that the
previous journal was corrupted or uncleanly shut down; that does not identify
the crash cause. Saved previous-boot tail/current warnings and error search under
`artifacts/touch-re-work/pen-rust-live-20261110-01/`.

The read-only Rust observer completed the user-driven 30-second recording:
5,861 HID reads, 12,705,590 raw bytes, 5,794 pen frames, zero framing errors and
no size-limit truncation. Both panel report families were present: 3,219 frames
on IDs 0x0b/0x0d/0x1a and 2,575 on IDs 0x3d/0x3f/0x4c. First observed pen data
was at 12.438 seconds; both families had substantial coverage. Python descriptor,
bundle, envelope and section framing agrees exactly with the Rust summary.
The live HID descriptor is still byte-identical to the saved Android descriptor.

Evidence: `pen-rust-live-20261110-01/observer-pen-30s-01.jsonl`, `verification.json`,
`capture-summary.json` and `post-capture-health.txt`. This completes the first
active Rust HID read/framing check on Linux, without replacing the input daemon.
It does not establish lossless delivery, pen precision, Android parity or full
Rust pipeline execution. The saved live capture can now support further offline
parser integration; no additional recording is needed for this framing check.

Previous-boot error search found a concrete graphics fault at 2026-11-10
08:40:21 UTC: Adreno translation fault at IOVA 0, GMU GPU_SET timeout and DRM
hangcheck recovery, followed by a GMU watchdog expiry and a Ptyxis core dump at
08:40:24. The logged Ptyxis stack includes GTK GPU rendering / Freedreno Vulkan.
These events are evidence of a graphics failure in that boot, but their relation
to the user's later reported crash/reboot is not yet established. No graphics
configuration changes were made. Full extracted errors are saved in
`pen-rust-live-20261110-01/previous-boot-errors.log`.

User feedback after this capture: hovering and drawing felt normal for Linux,
with shakiness still visible at edges and corners. Record this as the existing
Linux baseline, not a successful jitter fix. The observer did not change pen
processing. Edge/corner stability remains an open input-quality issue; this raw
HID capture has no paired output coordinates or ground-truth path for measuring it.

Offline Linux capture section check (2026-11-10): all 5,794 pen frames and
11,588 process/ready actions match Rust/Python exactly, including every parser
and info byte mutation and protocol update; zero parser errors on both report
families. Evidence: `pen-rust-live-sections-20261110-01/verification.json`.
Reproduce with `tools/duo2-pen-core/validate_live_sections.py`. Each family owns
a separate cold zeroed state, with antenna counts (60, 42) and ready masks from
the private speed-pause fixture. One ready probe per frame is checked; this does
not reproduce manager consumption, complete window draining, calibrated Linux
initialization, position output or jitter. The next native processing work is
position alpha/IIR and filter selection, followed by saved-corpus integration.

## Rust position filtering — 2026-11-10

`position.rs` now owns adaptive alpha guards, IIR state, filter selection and
transition blending. `kalman.rs` owns the finite four-state Kalman filter and
measurement/process noise. Configuration remains explicit caller data; there
are no model weights, calibration blobs, controller writes or uinput output
in these modules.

Host and Duo ARM64 checks match 90,000 alpha/IIR/selector/blend actions and
40,000 Kalman state updates, including the complete covariance matrix and
error-state preservation. Evidence: `pen-rust-position-20261110-01/` and
`pen-rust-kalman-20261110-02/`. The first Kalman attempt (`-01`) found decimal
JSON transport rounding on fractional binary64 coordinates, not a proven
matrix-algorithm mismatch. Its adapter now transports exact integer bit words;
retain the failed attempt as diagnostic evidence. All five Python reference
modules match their copies in the pinned standalone archive.

The fully combined Rust-stage 1,000-frame / 1,400-window replay matches the
existing complete JSON reference on both host and ARM64, with nonzero IIR,
selector, blend and Kalman calls. ARM64 evidence is the `kalman-prefix-1000.*`
and `arm64-prefix-verification.json` files under the passing Kalman directory.
The Duo retained boot ID `f3509085-7222-4b82-a40d-d53435ebd273`; all three input
workers remained active with zero restarts. Twenty-one Rust unit tests, fmt,
Clippy with warnings denied and Python adapter compilation pass.

This is still offline stage substitution with Python manager orchestration.
The Kalman summation contract follows the pinned Python reference, not a new
claim of native Android/Eigen bit equivalence. Existing edge/corner shakiness
remains open; no live input service or filtering configuration was changed.
Next native work includes post-filter offset correction and stationary jitter
restriction (`pen_position_correction.py`), remaining position reconstruction
and tracking/manager state, then explicit initialization/calibration and Linux
event output. The current saved recordings remain sufficient for those offline
ports; another physical recording is not required yet.

The full combined position/Kalman corpus validation subsequently passed all
seven recordings: 142,327 frames and 199,229 processing windows, comparing the
complete JSON result and requiring nonzero calls to each new position stage.
Evidence: `pen-rust-kalman-bridge-20261110-01/verification.json` and `summary.json`.
The earlier position-only run was stopped after five exact cases because this
completed run covers all its stages plus Kalman; its `superseded.json` records
that distinction. Do not report the partial run as seven completed cases.
Source and binary hashes are in `pen-rust-kalman-20261110-02/source-hashes.json`.
No further user input is needed for the remaining offline ports.

## Rust correction and edge geometry — 2026-11-10

`correction.rs` ports owned offset smoothing/deferred resets and stationary
jitter restriction. Host and Duo ARM64 match all 500 sequences / 100,000 actions,
including retained state and error outcomes. Dedicated tests preserve strict
counter activation, uint32 squared-distance overflow and deferred resets while
holding input. Evidence: `pen-rust-correction-20261110-01/`.

`geometry.rs` ports calibrated edge conversion/table selection and coarse/fine
position combination, including swap/flip handling and distinct candidate/output
updates at subtractive borders. Host and ARM64 match 33,072 cases. Evidence:
`pen-rust-geometry-20261110-01/`; source/binary hashes are in its
`source-hashes.json`. All three Python reference modules match the pinned archive.

The correction-enabled 1,000-frame / 1,400-window replay matches the complete
reference result on host and ARM64. The host geometry-enabled prefix also matches,
but only exercises combination (389 calls), not edge mapping/conversion. Leaf
case coverage and full-corpus edge coverage must be distinguished from that
prefix. Twenty-five Rust unit tests, formatting, Clippy and Python compilation
pass. Full-corpus validation is in progress at this checkpoint.

These are offline replacements inside Python orchestration, not a deployed
filter change. Calibration remains caller supplied. Existing edge/corner
shakiness is still an open live issue; these results establish agreement with
the bounded reference, not an improvement in real pen precision or Android
parity. Remaining native work includes angle/report processing, border/tracking
and manager flow, calibrated initialization and Linux event output.

Correction-enabled full replay now passes all seven recordings exactly. The
geometry-enabled speed-pause prefix also matches on ARM64. A separate 1,000-frame
multiedge prefix matches the complete original Python result on host and ARM64,
including 23 edge-mapping and 23 edge-conversion calls. Evidence:
`pen-rust-geometry-20261110-01/prefix-verification.json`, the saved ARM64 prefix
results/call counts, and `multiedge-reference-prefix.json`. All input workers
remain active with zero restarts and the boot ID is unchanged, as recorded in
`post-validation-health.txt`.

Final correction+geometry corpus result: all seven full recordings match exactly,
covering 142,327 frames and 199,229 processing windows. Rust handled 93,891 offset
updates, 93,891 jitter updates, 58,456 coarse/fine combinations and 7,906 edge
mapping/conversion calls. Evidence: `pen-rust-geometry-bridge-20261110-01/` complete
results, per-stage counts, `verification.json` and `summary.json`. The preceding
correction-only run also completed all seven cases successfully. This closes the
offline offset/jitter and edge/coarse-fine port validation, not live integration.
Existing captures suffice for the next angle/report and manager-state work.

## Rust angles and report interpolation — 2026-11-10

`angles.rs` now owns 79-sample circular median/IIR state, invalid-angle hold and
four-sample gap/interpolation behavior. `report_interpolation.rs` implements
finite XY/pressure interpolation and retained interpolation-mode transitions.
Clock access is injected; the offline bridge requests samples only when needed,
including the observed double-read branch. The existing Rust pressure smoother
now participates in full replay through an explicit previous-value snapshot.

Final host and ARM64 stage tests match 126,528 angle/report actions and clock
requests (66,728 JSON queries), plus 300 pressure sequences / 90,000 retained
updates. Evidence: `pen-rust-angles-20261110-02/` and
`pen-rust-pressure-retained-20261110-01/`. The earlier angle run (`-01`) passed
its original cases, but review found missing negative-zero pressure normalization.
The final revision normalizes it and expands the tests. The old corpus run was
stopped and marked superseded; only the `-02` corpus run can certify this revision.

The actual Python-to-Rust clock bridge passes 2,000 additional cases: 1,400 zero-
read paths, 562 one-read paths and 38 two-read paths, with matching state/results
and exactly 638 fixture-clock calls. Evidence: `pen-rust-angle-clock-bridge-20261110-01/`.
Clock-provider failure remains outside that offline bridge's tested contract.

The combined speed-pause prefix matches the entire original JSON result on
ARM64 (1,000 frames / 1,400 windows), with new stage call coverage but no clock
reads in that prefix. Final full-corpus validation is in progress. Twenty-nine
Rust unit tests, fmt, Clippy with warnings denied and Python compilation pass.
Pinned source verification and binary/source hashes are recorded alongside tests.

This is offline reconstruction equivalence. It does not deploy a Linux pen
filter, resolve existing edge/corner shakiness, or establish Android precision
parity. Remaining native work includes report/history scheduling, triangle and
border/tracking state, manager orchestration, calibration initialization and
Linux event output. Existing recordings remain usable; no new recording is needed
for these offline stages.

The final angle/report-enabled ARM64 multiedge prefix also matches the complete
original Python result (1,000 frames / 1,400 windows). It exercises 335 clock
reads, 412 XY/pressure interpolation calls, 1,536 angle smoothing calls and 746
angle interpolation calls, as recorded in
`pen-rust-angles-20261110-02/arm64-multiedge-verification.json`. Thus clock IPC
has both targeted branch tests and saved-recording integration coverage. The Duo
kept its boot ID and all three input workers remained active with zero restarts;
see `post-validation-health.txt`. No live daemon/configuration was replaced.

Final angle/report corpus validation passes all seven complete recordings:
142,327 frames and 199,229 processing windows. Rust handles
187,782 angle smoothing calls, 131,288 angle interpolation calls,
48,284 XY/pressure interpolations, 48,634 mode updates,
12,106 fixture-clock reads and 93,891 pressure-smoothing calls.
Evidence: `pen-rust-angles-bridge-20261110-02/verification.json`, `summary.json`,
complete results and per-recording call counts. The superseded `-01` run is not
reported as a complete corpus pass. This completes the current angle/report leaf
and pressure-smoothing integration stage; full native pipeline scheduling and
live Linux deployment remain pending. No additional recording was required.

### Native method-transition corrections — 2026-11-10

`transition_correction.rs` now owns triangle method selection, transition
statistics, retained triangle delta and interpolation-correction state. The
caller still supplies candidate tables, report state, mode, geometry and weight.
The implementation preserves signed32 geometry wrapping, binary32 distances,
unordered comparisons, strict 5/300 distance boundaries and ties-away rounding.
It also preserves raw byte flags, disabled-state retention, first-match counter
priority and partial state changes before invalid-weight errors.

Host and Duo ARM64 results match for 20,000 leaf cases and 80,000 stateful
actions (20,800 queries). Of the leaf cases, 2,522 produce a correction, 10,178
suppress it and 7,300 reject invalid weights. Stateful cases include 50,796
successful updates/selections and 29,204 errors with state snapshots checked.
The pure source modules match their pinned archive versions. Evidence lives in
`artifacts/touch-re-work/pen-rust-transitions-20261110-01/`, including query/result
streams, coverage, ARM64 comparison and source/binary hashes. Typed adapter
bounds are described in the crate README; this is not arbitrary-Python-input
compatibility. Thirty-two Rust unit tests, fmt, Clippy with warnings denied and
Python syntax compilation pass.

The all-stage host speed-pause prefix matches the entire original result for
1,000 frames / 1,400 windows, including 400 triangle updates and 792 retained
corrections. The ARM64 multiedge prefix also matches the complete original result (1,000
frames / 1,400 windows), with 363 triangle calls, 775 retained corrections,
335 clock reads and 23 edge conversions. The Duo kept its boot ID and all three
input services stayed active with zero restarts. Full corpus results follow below. No live input daemon has been replaced.

Final transition-enabled corpus validation matches all seven complete recordings:
142,327 frames / 199,229 processing windows, including 46,085
triangle calls and 94,369 retained-correction calls. Evidence:
`pen-rust-transitions-bridge-20261110-01/verification.json`, `summary.json`,
complete results and per-recording call counts. This completes the native
method-transition correction stage. Report/history scheduling, border/tracking
and manager orchestration, initialization/calibration and Linux event output
remain pending. The existing edge/corner shakiness has not been changed or
re-tested by these offline checks. No new recording was required.


### Native report lifecycle and scheduling — 2026-11-10

Native `track.rs`, `border.rs` and `outbound.rs` now own track transitions,
report creation, border prediction/cropping/free-list edits and outbound
hover/contact/split-gap report generation. Host and Duo ARM64 comparisons pass
75,000 track actions, 20,000 complete border graphs and 30,000 outbound actions.
Evidence: `pen-rust-track-20261110-01/`, `pen-rust-border-20261110-01/`,
`pen-rust-outbound-20261110-01/`. The combined full corpus matches all seven
recordings exactly; see `pen-rust-border-bridge-20261110-01/verification.json`
and `summary.json`. The combined ARM64 multiedge prefix matches the complete
original 1,000-frame / 1,400-window result.

`scheduling.rs` now owns retained interpolation queues and reset operations,
calling the previously validated native pressure, mode, angle, triangle,
correction and position stages directly. Forty thousand scheduling checks match
on host and ARM64. All seven full scheduling-enabled recordings match exactly,
including 113,876 scheduling updates, 118 buffer resets and 12,106 fixture-clock
reads. Evidence: `pen-rust-scheduling-20261110-01/` and
`pen-rust-scheduling-bridge-20261110-01/`. The multiedge host prefix exercises
800 scheduling updates and 335 clock reads. The bridge requests only the clock
samples used, re-running the original snapshot while collecting those samples.

Track allocation uses the same snapshot-retry approach: first discover whether
allocation is needed, call the fixture allocator once, then replay with that
storage. Therefore `track_update` counts IPC attempts, including probes; they
are not logical frame counts or real-time performance measurements. Caller
report identity, allocation failure, pending/freed overlap and all emitted
bytes are checked. Rust graph APIs reject out-of-bounds/cyclic input instead of
using native pointers; private tokens remain inert identifiers.

Supporting native suspension/antenna/border-history code passes 70,000 host
checks, and calibrated track-input preparation passes 45,000 host checks.
Both pass integrated multiedge prefix comparisons. ARM64/support full-corpus
checks remain in progress. Distance/contact and zero-force integration are
also in progress. None of this changes the running Linux input path. Full
native signal/manager orchestration, live initialization/calibration and event
output remain required before deployment; edge/corner improvement is unproven.


### Native contact preparation and zero-force postprocessing — 2026-11-10

The support-state and track-input checks now also match on ARM64: 70,000 and
45,000 checks respectively. Native `z_distance.rs` passes 100,000 retained
history/contact checks; `zero_force.rs` passes 100,000 integrated pressure,
distance and calibration-update checks. Both match host and ARM64 result words.
Evidence: `pen-rust-support-20261110-01/`, `pen-rust-track-input-20261110-01/`,
`pen-rust-distance-20261110-01/` and `pen-rust-zero-20261110-01/`.

The complete zero-force-enabled corpus matches all seven saved recordings:
142,327 frames / 199,229 windows, 113,876 zero-force updates,
113,876 track-input preparations, 43,649 suspension updates,
105,541 border-history calls and 271,497 antenna classifications.
See `pen-rust-zero-bridge-20261110-01/verification.json` and `summary.json`.
The combined ARM64 multiedge prefix matches exactly too, including 800 zero-force
updates, 861 border-history calls, 1,652 antenna classifications and 335 clocks.
The calibration updates are applied only to the private replay storage, never
live controller or persistent device calibration.

Native `tip.rs` passes 100,000 host and ARM64 checks of approximate trigonometry
and retained tip offsets. Its combined multiedge host prefix matches exactly,
with 1,186 bearing calls and seven tip-offset calls. Full tip corpus verification
is still pending. Signal-feature construction is being ported next; initial
negative-variance testing found a NaN-sign mismatch, corrected by returning the
reference sentinel before division. The final feature host run is
`pen-rust-features-20261110-02/` (90,000 cases); `-01` is diagnostic only.
Feature ARM64 and corpus checks remain pending. No new live pen service has been
deployed. Further signal/manager orchestration and Linux initialization/output
remain required; physical edge/corner improvement is not established.

### Native signal features and solver inputs — 2026-11-10

The tip/feature superset passes all seven complete host replays (142,327 frames,
199,229 windows), with complete result equality. Evidence:
`pen-rust-features-bridge-20261110-01/verification.json`. Feature corpus coverage
must be read per operation: the analogue moments/feature/quadratic helpers have
standalone tests but are not necessarily exercised by these voltage fixtures.
The feature leaf suite passes 90,000 host comparisons. ARM64 is **not bit-exact**
for that suite: 630 queries differ in model slots 11/12 (sin/cos), each by one
floating-point word step; all other outputs match. See
`pen-rust-features-20261110-02/arm64-comparison.json`. The combined ARM64
1,000-frame multiedge replay nevertheless matches the complete reference result
(1,400 processing windows). This establishes output equality for that sample,
not a general guarantee that transcendental rounding never affects a model.

`centroid.rs` adds active/tail/hover centroids, stitched antenna conversion,
physical-region lookup and coarse tilt/azimuth. All 60,000 host cases pass.
ARM64 differs only in 595 coarse-angle queries, at most two floating-point word
steps; active/tail/hover/coordinate/region results match. The conversion adapter
now accepts empty topology arrays on the bypass branch, as the reference does.
`hover.rs` adds retained high-frequency hover thresholds; its 30,000 stateful
updates match host and ARM64 exactly. A combined centroid/hover ARM64 multiedge
prefix also matches the full reference result. Evidence:
`pen-rust-centroid-20261110-01/` and `pen-rust-hover-20261110-01/`.

`selection.rs` adds edge sample selection, refresh gating, model-area/edge-model
selection and amplitude correction. All 50,000 host and ARM64 checks match
exactly, including complete mutated amplitude state. Its combined host prefix
matches too. `solver_transfer.rs` adds the auxiliary solver snapshot transfer;
10,000 host actions and the combined host prefix pass. Transfer ARM64 and the
seven-recording selection/transfer superset are still running at this checkpoint.
Evidence: `pen-rust-selection-20261110-01/`, `pen-rust-transfer-20261110-01/`,
`pen-rust-transfer-bridge-20261110-01/`.

All 19 source reference modules used by these new stages were checked against
the pinned replay archive and match byte-for-byte. The staged ARM64 binaries
still operate only on offline data. The device retains boot ID
`f3509085-7222-4b82-a40d-d53435ebd273`; all three iptsd services were active with
zero restarts after the centroid/hover checks. Full native signal/manager
orchestration, live initialization/calibration and Linux event output remain
unfinished. No new live pen pipeline or edge-shakiness fix is deployed yet.

The centroid/hover superset subsequently passed all seven full host recordings
(`pen-rust-hover-bridge-20261110-01/verification.json`). Solver transfer now also
passes all 10,000 ARM64 actions with an identical result-file digest, and the
combined ARM64 multiedge prefix remains exactly equal. Processing initialization,
region stitching, magnitude setup, hover classification and reset handling are
now native (`process_state.rs`): 20,000 host/ARM64 checks match exactly, including
partial states on rejected stitch bounds; the combined host prefix matches.
These routines initialize algorithm snapshots, not the live Linux controller.

Hasta symbol aggregation and button state now have 60,000 exact host actions in
`pen-rust-digital-20261110-01/`. Digital postprocessing is being integrated; its
first standalone suite used an oversized source buffer, and the adapter was
corrected to the actual 0x150-byte source contract before further replay.
Digital ARM64/integrated checks remain pending at this checkpoint.

The selection/transfer superset now passes all seven complete host recordings
(`pen-rust-transfer-bridge-20261110-01/verification.json`). Hasta, digital post
and legacy decoding each pass 60,000 exact host/ARM64 actions. The digital-post
validated source size is 0x150 (`pen-rust-digital-post-20261110-02`); the earlier
0x180 standalone run is not the deployed adapter contract. The combined host
prefix through legacy matches; its ARM64 counterpart also matches the complete
reference result. Full digital/legacy corpus checks are still running.

`stage_io.rs` implements beacon/pressure input preparation, output transfer and
retained PUC flags. Its 30,000 host/ARM64 queries match exactly, as does the host
multiedge prefix. `blackprint.rs` implements bounded interference detection;
30,000 host/ARM64 queries match exactly and the host prefix matches. Evidence:
`pen-rust-stage-io-20261110-02/`, `pen-rust-blackprint-20261110-01/`.

`reset.rs` supplies scalar digital/zero-force/border/smoothing resets and initial
Kalman matrices. The existing native ring-history state is now connected to the
offline bridge, including wraparound and exact float words. The retained suite
passes 85,001 host checks (`pen-rust-retained-20261110-01/`); ARM64 and integrated
checks are running. None of these checks replace the remaining manager/signal
orchestration, live calibration initialization, feedback transport or event
output. All staged binaries remain offline checkers, not a running input daemon.

## Rust manager state and output checkpoint (November 10)

The retained-state replay now passes all seven recordings (142,327 frames,
199,229 windows). Additional typed Rust manager stages preserve identity
transitions (12,000 cases), window preparation (10,000), retained tracking
(15,000), report packing (30,000), routing (20,000), recent-pen cache updates
(20,000), and whole report batches (10,000). These synthetic comparisons are
exact on the host and ARM64. The manager tracking fixtures deliberately exercise
tracking updates; the seven recording fixtures disable that path, so their replay
is not tracking coverage.

The combined 1,000-frame multiedge replay is exact with all these manager stages.
The recent cache uses explicit time/random providers. Report batches own timestamp
progression, orientation, panel routing and report identity insertion. They reject
counts above the nine-report bound before changing state. The whole-corpus manager
superset is running in `pen-rust-manager-output-bridge-20261110-01`.

Feedback eligibility, initialization, payload assembly, retained payload fields
and debug identity now have a Rust implementation. Its 30,000 host comparisons
pass; ARM64 and combined replay are pending. It has no hardware transport.
The new manager and feedback checkers are offline tools, not a deployed daemon.
Cold initialization, complete native orchestration and Linux event output remain
unfinished. Existing iptsd left/right/pen units remain active on the device.

Feedback validation subsequently passed all 30,000 cases on ARM64 and the host
1,000-frame integrated replay. Native processing dispatch also passed 20,000 host
and ARM64 comparisons with probe signal stages. This proves dispatch ordering,
contact classification and detection-state mutations; the probe run does not
claim native implementations of the invoked signal flows.

The Linux event encoder has tests for pressure scaling, tool changes, invalid
coordinates and release behavior. A separate uinput transport successfully created
and destroyed a temporary test device on the Duo, emitting only release events.
Its capabilities matched the existing pen (`ABS=1000d000003`, `KEY=c03 ...`),
using the existing 9600x7200/4096/±9000 axes. The processing library remains free
of unsafe code; Linux ioctl calls are isolated in the binary transport module.
This test did not replace iptsd or validate coordinates from the new signal path.

The manager-output corpus superset finished all seven recordings exactly. The
feedback-enabled 1,000-frame replay also matches on ARM64. Magnitude threshold
and compensation tests pass 30,000 cases on both host and ARM64; noise-state and
accumulator helpers pass 40,000; free-axis search/decisions pass 40,000; blocked
bit decisions pass 20,000. Blocked candidate selection passed another 20,000 host
cases with explicit compensation provider events (ARM64 pending). These preserve
ordered provider calls and partial state on errors. The free-axis integrated
prefix exercised 1,325 searches and 2,694 bit decisions with exact final results.

The larger magnitude-enabled corpus is running in
`pen-rust-magnitude-bridge-20261110-01`. New corpus runs copy their bridge scripts,
checker executables and Rust sources into an implementation snapshot with hashes,
so subsequent development cannot change the remaining recordings in that batch.
Magnitude-flow orchestration and other signal/manager glue still require native
integration; no complete live daemon has been installed.

## Native magnitude and cleaning flows (November 10, continued)

The magnitude leaf/search corpus finished all seven recordings exactly. Blocked
candidate selection also passed its 20,000 provider-event cases on ARM64. The
complete native magnitude flow now connects those algorithms with calibrated
compensation, window assembly and bit decisions. Its integrated multiedge prefix
matches; 913 captured whole-flow calls match on both host and ARM64. The complete
whole-flow corpus is in `pen-rust-magnitude-flow-bridge-20261110-01`; five
recordings have passed while the last two are still running at this checkpoint.

Complete power assembly passes 20,000 cases on both architectures. Complete
analog voltage/distance flow passes 12,000 host cases. On ARM64, 483 of those
cases differ only in NaN sign bits (479 distance cases and four whole-flow cases),
including retained history where applicable. No finite numeric differences were
observed in that set. This is not bit-exact ARM64 validation; details are retained
in `pen-rust-analog-zero-20261110-02/arm64-difference-summary.json`.

Auxiliary interpolation/corner subtraction passes 30,000 host and ARM64 cases.
The complete tip/ring cleaning flow passes another 20,000 cases on both. These
include narrowed vector versus scalar power calculations, stitched-panel region
selection, interference fallback, retained enable flags and partial error writes.
The combined 1,000-frame multiedge prefix with magnitude, power, analog zero and
cleaning flows remains exactly equal on the host. A new frozen full-corpus batch
is running in `pen-rust-clean-flow-bridge-20261110-01`.

The latest Rust library tests (38) and strict all-target clippy checks pass.
These additions are offline staged checks. Position/ink orchestration, cold
initialization, controller integration and the complete production dispatcher
remain unfinished; existing iptsd services still provide live input.

The complete magnitude-flow corpus subsequently passed all seven recordings.
Phase/signal-trend checks pass 30,000 cases on both host and ARM64; whole
pre-solver/ring validation passes another 15,000. Their combined host prefix is
exact. Ring-centroid and centroid-tilt calculations pass 20,000 cases on both
architectures. Whole tilt/model-distance processing matches 545 captured calls
on host and ARM64. Prediction dispatch joins feature-vector construction, native
model evaluation and position combination: the next prefix adds 346 dispatch
calls, and all 891 captured tilt/distance/dispatch calls match on both hosts.

Evidence: `pen-rust-pre-solver-20261110-01`, `pen-rust-prels-20261110-01`,
`pen-rust-tilt-flow-20261110-01`, `pen-rust-tilt-cases-20261110-01`,
`pen-rust-predict-flow-20261110-01`, `pen-rust-predict-cases-20261110-01`.
Whole-call tilt and prediction adapters record bounded per-call cases and compare
native state against the reference before accepting the invocation. These remain
offline validation adapters. Edge and full feature-flow integration is underway.
The device retains its original boot ID and all three `iptsd-duo2@` workers are
active; the new pipeline has not replaced them.

## Whole feature, ink and position integration (November 10)

The complete cleaning-enabled corpus has now passed all seven recordings.
Native feature preparation, edge feature preparation and XGBoost orchestration
are connected to complete ink processing. The ink coordinator includes crop,
border/ring centroid, cleaning, pre-solver, retained history, prediction and tilt.
A row/auxiliary scratch alias found during integration is explicitly preserved,
including partial writes on errors. The first failed XGBoost batch is retained;
`pen-rust-xgboost-flow-20261110-02` is the corrected passing prefix.

Complete position orchestration now connects hover/ink selection, vendor profile
selection, boundary and seam handling, recontact history, coordinate conversion
and tip correction. Its 1,000-frame multiedge replay is exact, with 606 complete
position calls. All 2,105 captured calls (including subordinate flows) pass on the
host. ARM64 differences occur in intermediate feature/state words in 118 ink and
118 position calls; their report bytes, position outputs and control/error results
are unchanged in this captured set. This is not a claim of bit-exact intermediate
state or proof that floating differences cannot affect other recordings.

Border/ring support passes 24,000 cases on host and ARM64 after canonicalizing
an arithmetic NaN result. Seam processing passes 16,000 on both. Beacon transfers,
vendor cache selection, voltage history and noise gates pass 20,000 host cases.
The full beacon and analog-pressure coordinators match the multiedge prefix
(518 beacon and 163 analog calls). The initial outer-flow adapter decoded the
pressure calibration table with the wrong layout; the corrected adapter and
passing result are in `pen-rust-outer-flow-20261110-02`.

Evidence: `pen-rust-feature-cases-20261110-01`,
`pen-rust-xgboost-cases-20261110-01`, `pen-rust-ink-cases-20261110-01`,
`pen-rust-position-cases-20261110-01`, `pen-rust-ink-support-20261110-01`
(`arm64-canonical-nan-verification.json`), `pen-rust-seam-20261110-01`,
`pen-rust-beacon-transfer-20261110-01`. Frozen full ink and position batches are
in `pen-rust-ink-flow-bridge-20261110-01` and
`pen-rust-position-flow-bridge-20261110-01`; consult their verification files for
completed recordings. These adapters compare whole-call state against reference
execution; they are offline validation infrastructure, not a live Python runtime.

The full pressure coordinator has been implemented and still needs integration
validation. Production processing/manager wiring, cold calibration initialization,
controller transport and deployment remain unfinished. No replacement daemon is
installed. The three existing iptsd workers continue providing live input.

The ink-enabled full corpus subsequently passed all seven recordings exactly.
Beacon transfer/history/noise cases also pass all 20,000 on ARM64. The 2,786
captured outer-flow cases preserve all beacon/analog output bytes on ARM64; the
same 118 nested intermediate feature-state differences remain documented.

Complete pressure processing now includes input assembly, analog selection,
native position, digital combination, pressure curves and output transfer. The
position object is embedded in processing state; its writes must be copied back
before output transfer, including on nested errors. The corrected implementation
passes all 163 pressure calls in the multiedge prefix:
`pen-rust-pressure-flow-20261110-02`, with 2,949 captured host cases in
`pen-rust-pressure-cases-20261110-01`.

Complete track-input processing likewise preserves the embedded report-pool
allocation, free-list and track-manager writes before finalizing the input state.
It passes 800 captured calls in `pen-rust-filter-flow-20261110-01`. That prefix
also adds 768 complete filter-selection/IIR calls; it does not exercise Kalman.
Whole smoothing and a speed-pause prefix that exercises Kalman are being checked.
The live workers have not been replaced.

### Native coordinator integration checkpoint (2026-11-10)

The complete position-enabled host batch passed all seven recordings. Complete
track, filter and smoothing prefixes passed on ARM64: respectively 1,600, 1,558
and 1,600 captured calls, with exact typed-state comparisons. Evidence is in
`pen-rust-smoothing-flow-20261110-01/*-arm64-verification.json`. The separate
frozen full smoothing batch is `pen-rust-smoothing-flow-bridge-20261110-01`;
its verification file records completed recordings (do not infer completion
from the existence of that file).

`report_pipeline.rs` connects interpolation, smoothing, border prediction,
suspension and outbound reports over one shared fixed report arena. All 1,600
captured prefix calls passed exactly on ARM64, including retained queues and
free-list state (`pen-rust-report-pipeline-20261110-01/arm64-verification.json`).

`post_flow.rs` owns timing rollover, digital-mode dispatch, reset ordering,
identity and final output fields. Its 6,000 independent control-flow probes
passed on both host and ARM64 (`pen-rust-post-flow-20261110-01`). Probe stages
test orchestration, not signal algorithms. `post_runtime.rs` binds the real
native zero-force, track, speed and shared-report stages. Its 800 multiedge and
800 speed/pause normal-path calls pass whole scalar/output comparisons on the
host and ARM64 (`pen-rust-post-runtime-20261110-01/arm64-verification.json`).
Adapter-owned list/vector/matrix storage is normalized in this comparison;
the individual typed histories have separate stage validators. The whole-post
adapter currently checks calls containing zero, track, speed and reports; it
does not claim coverage of digital-only calls or all reset paths.

`process_runtime.rs` now binds the signal-processing coordinator to native
setup, power, magnitude, beacon/position/SNR, analog-zero, legacy and pressure
stages. It compiles and passes strict clippy, but the new coordinator bindings
still require integration replay validation. Calibration is caller-selected for
the current vendor/mode; a persistent runtime must supply that selection and
apply shared calibration updates. Startup calibration, manager/controller
integration and live deployment remain unfinished. No replacement daemon has
been installed, and no improved edge/corner behavior has yet been established
on live Linux input.

The frozen full smoothing batch subsequently completed all seven recordings
exactly. Connected postprocessing also passed all 1,600 captured calls on ARM64.
Signal-coordinator coverage now includes the captured legacy, digital, pressure
and inactive paths, after calibration-query warmup: 1,388 multiedge and 1,395
speed/pause calls pass on the host in `pen-rust-process-runtime-20261110-03`.
The initial 12/5 windows are not claimed by this coordinator adapter; its unused
stage bindings are seeded from previously observed calibration queries. Used
stage calibration is captured for each call. This is validation scaffolding,
not a proposed live calibration cache.

The 1,388 multiedge signal calls on ARM64 preserve all output, source, database
and analog-history values. Exactly 118 calls differ only in retained processing
feature bytes, consistent with the prior position comparisons; see
`multiedge-arm64-differences.json`. The 1,395 speed/pause calls also preserve all output, source, database and analog-history values; 137 calls differ only in retained processing state (`speed-pause-arm64-differences.json`).

`manager_flow.rs` adds native window/lift sequencing, recent identity updates,
report assembly, feedback assembly and persistence policy. Processing,
postprocessing, telemetry, clock and persistence are explicit providers. Its
multiedge prefix passes all 1,400 windows using checked reference providers:
each provider first verifies its complete incoming state before applying its
recorded result. This validates manager orchestration independently; it does not
yet connect all stages into a standalone live manager. Evidence is in
`pen-rust-manager-flow-20261110-01`. Startup calibration loading and concrete
manager providers remain required before deployment.


### Native calibration binding (2026-11-10)

`calibration_bundle.rs` loads the initialized private data export with bounded
reads, pinned library/layout identity and SHA-256 verification of every region
and the model data. `calibration_memory.rs` treats addresses as inert lookup
keys and supports checked overlays of current state. This is initialized data
loading, not a cold-start implementation or a deployed pen service.

Processing configuration selection matches 1,388 multiedge and 1,395 speed/pause
captured calls. Magnitude selection matches 913 multiedge calls. Native position
calibration selection plus execution matches all 606 saved multiedge position
calls. The concrete process runtime now supports binding calibration from the
owned bundle at stage execution; integration validation is ongoing.

Manager orchestration matches all 1,400 multiedge and 1,400 speed/pause calls on
both host and ARM64. Those manager tests still use checked stage providers;
they do not establish a complete independently running manager pipeline.


### Persistent native startup pipeline and staged daemon (2026-11-10)

`native_pipeline.rs` now owns parser and manager state, concrete processing and
postprocessing, report queues, calibration/model selection, and history updates
across frames. The new unseeded startup export runs the pinned initializer once
offline and carries no recorded position or voltage warm-state seed. It retains
the documented synthetic storage/neutral alignment initialization assumptions;
it is not full Android lifecycle reconstruction. Exported model-program hashes
match the earlier fixtures. Capstone's `fp`/`lr` register names are normalized to
their architectural aliases during offline export.

All seven full recordings match the independent data-only reference from this
startup template: **142,258 accepted frames and 199,160 windows**. These counts
exclude optional control/recontact families, unlike the older seeded-fixture
corpus. Evidence: `pen-native-corpus-20261110-01` and
`pen-native-startup-full-multiedge-20261110-01`.

The full multiedge run also matches every report byte on the Duo: 17,765 frames,
24,871 windows, 15.52 seconds wall time for 88.884 seconds of recorded input.
All seven complete recordings now match on ARM64: 142,258 frames / 199,160
windows, with no replay errors or reference failures. Aggregate evidence is
`pen-native-corpus-20261110-01/arm64-verification.json`; current-source host
checks are in `pen-native-current-source-20261110-01`. Intermediate floating
feature-state differences remain possible and are not claimed bit-exact.

`pen-daemon` now includes the two receiver pipelines, existing pen-ownership
policy, 9600 x 7200 Linux mapping, tool/button/pressure/tilt events, proximity
lock shared with touch workers, inactivity release and atomic recent-pen history
storage. It opens HID read-only and does not program the controller. A 10-second
shadow startup run completed on the device, but contained **no pen frames**.
The earlier saved 30-second Linux recording runs through both native receivers
without errors (3,219 right / 2,575 left frames).

The daemon, private calibration and launch/rollback scripts are staged at
`/var/lib/duo2-rust-pen/releases/20261110-01`. The existing pen service still runs;
the activation drop-in has not been installed. The fallback unit restores iptsd
on failure once activated, and a timed rollback must protect the first live test.
A fresh physical hover/drawing check on both screens is pending user readiness.
No claim is made yet that edge/corner shake has improved in live use.

The older snapshot bridge batch `pen-rust-post-runtime-bridge-20261110-01`
matched all seven per-recording results but failed its aggregate coverage gate
(`selection_amplitude` missing). It is not counted as a passing batch. The full
persistent startup replays above validate the new integrated runtime directly.
Strict all-target Clippy and all 43 library tests passed for the staged source.
Deployment hashes and the original-service/idle-shadow evidence are in
`pen-rust-deployment-20261110-01`; the activation override remains absent.

Fresh live shadow check after reboot (2026-11-10): the first active attempt
failed with `Unsupported physical window` before its first progress summary.
The original iptsd services remained active; no Rust activation occurred.
The saved-corpus parity does not cover this live failure. A diagnostic build now
reports transmitter/axis/center/ROI/counts/mode and records normalized receiver
frames during bounded shadow runs only. It is staged separately in `/var/tmp`;
a new physical capture is required before fixing or activating the runtime.

The second active shadow capture passed: 4,430 left + 5,948 right frames,
2,107 left + 3,685 right reports, contacts on both receivers. Seventy replay
startup offsets (up to 600 frames each) passed, without reproducing the prior
physical-window failure. Capture and suffix evidence are in the deployment
artifact directory. This does not establish a fix for the first failure.

The first systemd activation failed with EXEC permission denied for both launcher
and fallback under `/var/lib`. Original iptsd was restored over SSH. Executables
now live under `/usr/local/libexec/duo2-rust-pen-20261110-01`; private calibration
and history remain under `/var/lib`. The diagnostic daemon (SHA-256
`3db0c425919eca9cc3ac9fa180be74daf96a1adbd73a5118ba9e13e533441750`) and rollback
script both passed systemd execution checks. Rust live activation succeeded at
19:08:38 UTC, created `input60`, with both touch workers active. Timer
`duo2-rust-pen-timeout-02.timer` will restore iptsd after five minutes unless
cancelled following user validation. Physical feedback remains pending.

Live trial accepted (2026-11-10 19:10 UTC): user confirmed "Works on both
screens" for hover/drawing. More than 12,000 selected reports were processed
without runtime failure. The timed rollback was stopped and verified inactive;
Rust remained active, both touch workers active, and `OnFailure` still points to
`duo2-rust-pen-rollback.service`. See `live-accepted.txt`. This establishes basic
live functionality, not an edge-shake improvement or long-term stability claim.
The earlier one-off physical-window rejection remains an open issue. Manual
rollback: `/usr/local/libexec/duo2-rust-pen-20261110-01/rollback`.

Post-acceptance alignment regression: user reports a nonlinear outward cursor
offset near each inner display edge (left panel cursor left of pen; right panel
cursor right of pen). Thus basic hover/drawing acceptance did not establish
alignment correctness. Inspection found no old iptsd pen processing in the live
path, no udev pen calibration matrix, and GNOME tablet area all zero. Rust's
Linux adapter currently scales the combined native range linearly.

Startup geometry inspection (`geometry-inspection.txt`) finds sensor-order
report dimensions 12019/17455, region widths 11767/8115, horizontal region
conversion enabled through the split-region path, position gap 810, seam antenna
edges 20/21 with coordinate thresholds 8323/8717, and native seam correction
enabled. Manager routing has gap 0 and relative routing disabled. These are
separate stages: the position gap is not disproved by the routing gap being zero.
This is a candidate native-to-Linux mapping mismatch, not a confirmed root cause.
Known-position physical samples are needed before choosing panel extents or
removing a gap. No mapping or calibration was changed during this inspection.

Center-to-inner-edge hover measurement: `shadow-geometry-01.jsonl` and
`geometry-summary.json` retain both receiver streams and per-second replay
coordinates. Late left inner hold was approximately native X=8339 (Linux4586);
late right hold X=9360 (Linux5148), compared with Linux seam X=4800. This
confirms outward displacement at the user's approximate inner-edge positions,
but is not an exact panel-boundary calibration. There were no contact reports.
Initial left hold X=5939 is not an established screen-center anchor; do not fit
a transform from the instruction timing alone. No live mapping changed.

Full-width attempt (2026-11-10): initial shadow startup reproduced the previously
unexplained bound failure after two receiver frames: axis 0 center 14 with ROI
[0,0], mode 5. This implicates missing startup bounds rather than a truly
out-of-range antenna; no startup fix is claimed. Switched to independent raw
observer, recording 12,173 pen frames / 45 seconds with zero framing errors.
Both normalized receiver replays succeeded. Recorder restart missed the first
left outer-edge pass; most subsequent motion was near the hinge.

Contact reports repeatedly reach left X=8518 and right X=8937, matching the
native configured panel width 8517 (one-unit rounding allowance) and mirrored
width 17455-8517=8938. The prior global normalization maps the physical hinge
to an unused band in Linux desktop coordinates. `linux_pen::sample_tiled` now
maps each native panel independently to half the Linux tablet width and clamps
the non-display gap to the seam. It uses the native report configuration's
panel width (cfg+0x68), not the distinct position-stage antenna gap 810. Native
processing, pressure, tilt and Y mapping remain unchanged. Five focused tests
pass, including complete-X-range monotonicity/mirror symmetry; daemon Clippy
passes. This establishes a mapping correction, not complete physical accuracy.

Corrected ARM64 binary installed under the existing executable path, prior
binary retained as `pen-daemon-before-tiled`. A fresh five-minute timer
`duo2-rust-pen-tiled-timeout.timer` protects this physical trial. Acceptance is
pending; timer restores original iptsd if not cancelled. Evidence:
`fullwidth-summary.json`, `fullwidth-mapping-analysis.json`, `tiled-activation.txt`.

Follow-up user comment about an undrawable inner strip arrived at 19:23:58 UTC.
The updated daemon had received zero pen frames since restart, so that comment
cannot yet validate the tiled mapping change; asked user to test again now.
Further startup inspection: outbound split width=420, axis=1, boundary=8518,
scale approximately 0.999943, split config[0x88]=1. In this branch split marks
gap state but does not suppress/subtract those reports. This independently
supports the final mapping's hinge-gap issue; it does not justify disabling
native seam/contact correction. Await fresh physical feedback before cancelling
the current trial timer or changing additional calibration.

Trial outcome checked at 20:01 UTC: timed rollback restored original iptsd at
19:29:23 UTC. Every progress record during the corrected Rust trial had zero
pen frames/reports/contacts. Therefore the subsequent user response "Edges are
reachable now" cannot establish corrected-Rust behavior; original iptsd is now
active. Do not mark the mapping physically validated or the corrected daemon
accepted. Evidence: `tiled-trial-end.txt`. Await readiness for a new trial.

Corrected mapping reactivated on explicit readiness at 20:02:46 UTC; PID9729,
uinput input69, both touch workers active. Timer
`duo2-rust-pen-tiled-trial-02.timer` is scheduled for 20:07:45 UTC with one-second
accuracy. Asked for immediate inner-edge scribbles and alignment feedback.
Acceptance remains pending. See `tiled-trial-02-start.txt`.

Corrected mapping accepted at 20:04 UTC: user confirmed "Both edges reachable
and aligned" while PID9729 was still active. Logs show contact on both panels
and over 12,000 selected reports, without runtime failure. Stopped
`duo2-rust-pen-tiled-trial-02.timer` and verified it inactive, Rust active, both
touch workers active, and automatic OnFailure fallback retained. Evidence is
`tiled-accepted.txt`. Installed binary SHA-256:
`930374f89018f68322f7c1a58d0b2d385af0bcfb69bbfac8ab0b2798439560c9`.
This validates inner-edge reachability/alignment for this test, not all display
positions, tilt angles, startup behavior or long-term stability.

### Final pen switchover (2026-11-10 20:11 UTC)

The active build includes the physically validated gapless tiled mapping and a
startup synchronization fix. A new hidraw reader may first receive completed
position windows before section 93 has supplied the physical ROI. Pipeline
startup now drains those windows without generating reports until that bounds
section has been decoded successfully; subsequent processing is unchanged.
The exact two-frame failure capture now completes without error or output.
Appending a complete receiver stream resumes processing and produces 2,676
reports from 5,901 input frames on both host and ARM64, without errors. This
fixes the captured missing-initial-bounds case, not every possible stream loss.

All seven complete host recordings still match exactly (142,258 frames /
199,160 windows). All 45 library tests and strict all-target Clippy pass.
Evidence and the retained validation script are in
`pen-rust-startup-final-20261110-01/`. The seven full ARM64 parity runs predate
this startup-only change; the new ARM64 check specifically covers failure and
recovery. No new whole-corpus ARM64 pass is claimed.

Final executable SHA-256:
`0d60691ea06a672a15176f318c754911e9e62aac776169833f9a1521077dd8d9`.
It is installed at `/usr/local/libexec/duo2-rust-pen-20261110-01/pen-daemon`.
The persistent pen-service override remains installed, all trial timers are
inactive, and the enabled `surface-duo2-input.target` requires the pen service
alongside both existing touch workers. A service restart loaded saved history
and created input72; all three services were verified active. The earlier
accepted tiled binary is retained as `pen-daemon-before-startup-fix`.
Automatic OnFailure fallback to original iptsd remains in place; manual rollback
is `/usr/local/libexec/duo2-rust-pen-20261110-01/rollback`.

The operational switchover is complete. A cold reboot has not been performed for
this final build; long-term stability, general edge jitter and the independent
GPU freeze remain open. The new touch pipeline is not deployed by this change.
