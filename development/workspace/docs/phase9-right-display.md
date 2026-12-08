# Phase 9 — Right display bring-up

## Current result

The Surface Duo 2 right Elgin R2 MP OLED is active as an independent mainline
DRM output. The first successful dual-panel build uses:

- kernel SHA-256: `3fb94251bda1e2ba3d3ff08818e0d07f0729e9597b414c26618a94cbf87218fb`
- DTB SHA-256: `0b3b10a4c24bbdeed9f7ec25589f6aee5ecbfba8b66e0214d2662d834cc6af1b`

The deployed files are `/efi/vmlinuz` and
`/efi/sm8350-microsoft-surface-duo2.dtb`. Project Mu boots the ESP mounted at
`/efi`; similarly named files under `/boot` are not used by this boot entry.

Live verification:

| Item | Left / DSI0 | Right / DSI1 |
| --- | --- | --- |
| DRM connector | `card0-DSI-1`, connected | `card0-DSI-2`, connected |
| Mode | 1344x1892 at 90 Hz | 1344x1892 at 90 Hz |
| DSI PLL | 759,999,902 Hz | 759,999,902 Hz |
| Pixel clock | 126,666,651 Hz | 126,666,651 Hz |
| DSI IRQ count after boot | 383 | 382 |
| Backlight | `ae94000.dsi.0`, 0–2047 | `ae96000.dsi.0`, 0–2047 |
| Panel power-mode read | operational | `0x9c` |
| Physical TE | GPIO82 active | GPIO83 active |

Both CRTCs are active. There are no DSI transfer failures, DPU kickoff
timeouts, frame-done timeouts, or panel-dead events after the fix.

The final 90 Hz validation reported both panel power modes as `0x9c`, physical
TE activity on GPIO82 and GPIO83, and balanced DSI interrupt counts (321/322
at capture time). The generic refresh-rate implementation was also validated
with both panels at 60 Hz: the DRM state reported 60 Hz, both PLLs ran at
approximately 700 MHz, and both pixel clocks ran at approximately 116.667 MHz.
The validated 60 Hz pair is retained on the ESP as
`/efi/vmlinuz.phase9-validated-60` and
`/efi/sm8350-microsoft-surface-duo2.dtb.phase9-validated-60`.

Independent brightness was verified by changing only the R2 backlight from
589 to 256 and back to 589 while the C3 backlight remained at 589.

Independent runtime enable/disable was completed with kernel package r16 and
device package r24. The panel driver's debounced `bl_power` handling now also
updates DRM topology and emits a hotplug event. An inactive connector exposes
no modes; its active peer clears the TILE property and advertises its native
1344x1892 modes as a normal single-panel monitor. Mutter consequently changes
between one 2688x1892 tiled monitor and one 1344x1892 monitor instead of
leaving half of the desktop outside the visible panel.

The supported userspace interface is:

```sh
sudo surface-duo2-display-mode both
sudo surface-duo2-display-mode left
sudo surface-duo2-display-mode right
surface-duo2-display-mode status
```

The command enables the destination panel before removing the old topology,
then recreates the three IPTSD virtual devices. Mode-dependent udev properties
map both touch sources into their halves of the tiled monitor, or expand the
active touch source and corresponding half of the combined pen range across a
single panel. Dual, left-only, right-only, and restoration transitions were
physically validated; the active display stayed clean and touch plus pen
landed correctly in every mode. Direct `bl_power` writes remain useful for
driver diagnostics but intentionally do not perform the userspace input remap.

An earlier r15 test sent a runtime DCS Display Off before requesting the DRM
hotplug. That duplicated the panel-disable operation and could race the atomic
modeset, producing a DSI `-110`. Kernel r16 only updates the requested topology
in the backlight worker; DRM's normal panel disable/enable callbacks now own
the DCS and rail sequencing. A fresh right-only then dual-panel round trip on
r16 logged only the two expected topology requests, with no DSI command error,
DPU kickoff/frame-done timeout, or atomic-commit failure.

Kernel r17 fixes monitor-setting loss across those topology changes. The DSI
panels do not provide EDID, so Mutter previously assigned `unknown` vendor,
product, and serial fields. DSI-1 represents both the 2688x1892 tiled monitor
and the 1344x1892 left-only monitor; because those states had the same monitor
key, Mutter repeatedly loaded a mode from the wrong state, logged `Invalid
mode`, and fell back to a default scale.

The panel driver now publishes minimal valid internal-panel EDIDs with the
common identity `MSH` / `Surface Duo 2` and topology-specific serials:
`DUO2-TILED`, `DUO2-LEFT`, and `DUO2-RIGHT`. Modes are still supplied by the
panel driver rather than by EDID. Mutter now stores three independent monitor
profiles. A live test persisted tiled mode at 1x while left-only remained 2x,
reloaded both values after switching, restored tiled mode to 2x, and produced
no stored-configuration or invalid-mode errors. Kernel r18 corrects the
manufacturer PNP ID to Microsoft's `MSH` and replaces placeholder chromaticity
bytes with valid color characteristics so colord also accepts the synthetic
EDID. Normal runtime switching subsequently retained the selected scale.

An artificial rapid-switch stress test, which combined topology changes with
persistent `gdctl` writes every few seconds, eventually crashed GNOME Shell in
Mutter's delayed monitor-configuration restore/save path. This did not recur in
normal switching. Posture-driven automation must debounce topology changes;
reproduce the stress case against current unmodified Mutter before carrying a
local compositor workaround.

A later `left -> right -> both` test exposed a second failure below the
compositor: the command-mode DSI pipelines entered frame-done, kickoff, and
CTL-start timeouts. A suspend/resume cycle did not reset the wedged hardware; a
normal reboot restored both panels and the next boot had no DPU/DSI timeouts.
Device r35 therefore serializes requests and writes only topology attributes
whose value must actually change, avoiding redundant hotplug cycles.

Paced validation with that helper proved redundant writes were not the whole
cause. Left-only and right-only each worked, but right-only to TILE made Mutter
restore the wide logical monitor while the newly enabled left panel remained
black. The left panel emitted valid TE, then its first frame and subsequent DSI
brightness/status commands timed out. The panel enable path still contained a
bring-up-only 250 ms GPIO polling loop after Display On, even though physical TE
had already been established. Kernel r22 removes this obsolete probe from the
atomic modeset path. The transition must be retested on r22; if it still fails,
capture the DPU commit ordering and implement bounded kernel recovery rather
than adding more userspace delay.

Kernel r22 passed both symmetric runtime restoration tests. Starting from a
clean tiled desktop, `both -> right -> both` enabled C3 again with a successful
first frame, brightness write, and delayed `GET_POWER_MODE=0x9c`; `both -> left
-> both` did the same for R2. GNOME resized correctly, the per-topology pen
association followed every mode, all touch/pen mappings were physically
correct, and neither direction logged a frame-done, kickoff, CTL-start, or DSI
command error. This establishes the stale 250 ms diagnostic as the cause of
the reproducible paced transition failure.

Device r46 subsequently passed ten consecutive `left -> right -> both` cycles
(30 topology transitions) on kernel r32. Both `topology_enabled` attributes
ended at `1`, D6 remained `ready`, all three IPTSD workers remained active, and
the test interval contained no DPU/DSI frame-done, kickoff, atomic-commit, or
timeout error. This stress run exposed two userspace ordering problems rather
than a new display-engine failure: the helper published the destination mode
after recreating the virtual input devices, and repeated intentional restarts
could hit systemd's service start limit. Device r46 publishes the mode before
the restart and clears the failed state only for the three explicitly restarted
IPTSD instances. Their normal crash-loop protection remains enabled. A repeated
r46 run produced no start-limit failure, so rapid serialized topology switching
is now considered stable; capture and add bounded kernel recovery only if a
future modeset can still reproduce a wedged pipeline.

Brightness synchronization also survives single-panel operation. With only
C3 active, a GNOME slider change updated both backlight objects to 2047 while
R2 remained powered off; R2 restored at 2047 on returning to TILE. The reverse
test updated both objects to 505 with only R2 active, then restored C3 at 505.
Both tests remained visually clean and produced no display-engine or DSI
error.

An atomic KMS `kmscube` run successfully created an EGL 1.5 context using
Mesa Freedreno (`FD660`, OpenGL ES 3.2). This proves accelerated KMS scanout,
but `kmscube` selects one connector, so it is not counted as the required
simultaneous dual-output GPU stress test.

## Root cause of the initial failure

The first Phase 9 DT exposed the panel and connector but DSI1 host power-on
failed before panel initialization:

```text
dsi_link_clk_set_rate_6g: Failed to set rate pixel clk, -22
msm_dsi_host_power_on: failed to enable link clocks. ret=-22
```

The DSI1 DISPCC byte and pixel source muxes remained parented to the 19.2 MHz
crystal. DSI0 appeared healthy only because firmware had left its muxes
parented to PHY0. The device-tree `assigned-clock-parents` mechanism cannot
reliably solve this circular dependency: DISPCC consumes the PHY PLL clocks,
while each PHY consumes the DISPCC interface clock.

The fix gives the SM8350 DSI1 host explicit optional handles for its DISPCC
source muxes and PHY1 PLL outputs. The host reparents the source clocks after
PHY1 is available, immediately before setting link rates. This follows the
strategy already used by newer Qualcomm DSI controller generations.

After the fix, DSI1 reaches the expected rates, its generated DSC PPS exactly
matches the stock R2 MP PPS, all panel commands complete, GPIO83 emits TE, and
frames complete normally.

## Remaining Phase 9 work

- Run a dual-display accelerated GPU stress test.
- Measure clocks and panel rail votes with one OLED disabled.

Runtime refresh switching remains intentionally deferred to Phase 30.

## Unrelated boot-time errors

Ten `arm-smmu 15000000.iommu` context faults occur during the firmware
framebuffer handoff (SIDs `0x820` and `0xc20`). They are confined to the boot
timestamp and do not continue at runtime. Track their cleanup separately; they
are not DSI1 frame or panel failures. The corresponding visible noise between
the Project Mu boot selector and the Linux console is deferred to Phase 30 as
a clean GOP-to-native-DRM handoff task.
