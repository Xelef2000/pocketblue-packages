# Phase 8 — Surface Duo 2 display analysis

## Topology recovered from stock Android DT

The Android `vendor_boot_a` DT and matching DTBO overlays identify the Duo 2
board family as `elgin` and expose two independent command-mode OLEDs:

| Panel | Android node family | Controller |
| --- | --- | --- |
| Left | `elgin_dsi0_c3` | DSI0 / PHY0 |
| Right | `elgin_dsi1_r2` | DSI1 / PHY1 |

Stock Android also defines a synchronized dual-panel mode.  Both are DSC OLED
panels.  The base DT provides separate TE/reset GPIO and regulator wiring for
the two paths; DSI0 additionally has Microsoft `freq-force`/`freq-sel` GPIOs.

## Important constraint

The stock overlay contains distinct EV2, EV3, DV, and MP command sequences.
The exact sequence must be chosen only after determining this device's panel
revision.  Do **not** use the existing mainline BOE SW43404 driver: it targets
a different 1080x2160 module, while the generic stock SW43404 reference mode
is 1440x2880 and does not identify the Duo-specific Elgin panel.

## Current state

### Command-mode DSC transport correction (2026-08-16, pending device test)

The DSI link is now powered and accepts the complete stock panel
initialisation sequence.  The resulting interface frame counter advances, and
the panel has progressed from a permanent black screen to brief white/purple
line corruption.  This proves that power, GPIO82 TE routing, PPS delivery,
and the DSI command path are no longer the primary stop point.

Comparison with the Microsoft MP panel definition found one remaining
transport mismatch: its DSC mode explicitly has
`qcom,mdss-dsc-slice-per-pkt = <2>`.  The upstream DSI command-mode driver
only implemented its implicit default of one slice per packet.  With two
672-pixel slices, it therefore used a one-slice word count rather than the
required 1345-byte DCS packet (two 672-byte slices plus the DCS command),
and advertised two packets per line instead of one.  Local source now adds a
generic `drm_dsc_config.slice_per_pkt` transport field (zero remains the
existing one-slice default), uses it for command compression and stream word
count calculation, and sets Elgin to two.  The test kernel was deployed and
logged `wc=1345`, `slice_pkt=2`, and zero DSI command-transfer errors; the DPU
ping-pong write pointer nevertheless remains at zero and the user saw no
image.  This transport correction is retained as the accurate panel setup but
is not the remaining scanout fix.

An experimental DSI0/left-panel path is present in the local mainline tree:

- MP Elgin C3 timings recovered from stock: 1344x1892, command mode, DSC 1.1,
  two 672x946 slices, 8 bpc / 8 bpp, and a 700 MHz lane rate at 60 Hz.
- DSI0 supplies are validated as L6B 1.2 V (`vdda`) and L5B 0.88 V (`vdds`);
  panel rails are L13C 3.0 V, L12C 1.8 V, and L2B 3.07 V. Reset is GPIO 50,
  TE is GPIO 82.
- The DSI host now requests and programs 700 MHz (live clock: 699999902 Hz).
  Stock frequency-route GPIOs 166/167 are also configured early for the 60 Hz
  path.

The original PLL failure was an early orphan-clock prepare while PHY common
power was still down. A local SM8350 v4.2 prepare guard powers the common PHY
blocks before that prepare, after which PHY0 locks at 699999902 Hz and panel
commands work. The stock MP PPS and command sequence were recovered and the
panel driver now sends them in the stock order and transport modes: LP setup
and PPS, followed by HS Display On. This removed the persistent framebuffer
corruption; the panel now gives only a brief flash before turning black.

The current blocker is the first command-mode scanout. DRM accepts the
1344x1892 DSC framebuffer, but every console damage commit reports all of:

- `vblank wait timed out on crtc 0`;
- `dpu_encoder_phys_cmd_prepare_for_kickoff ... ret:-110`;
- `dpu_encoder_frame_done_timeout ... enc35 frame done timeout`.

An instrumented command encoder confirms this is downstream of the initial
command-frame trigger: its interface frame counter advances (5 to 24 during
one boot), while the ping-pong write pointer remains at line 0 and no
ping-pong completion interrupt arrives. The next investigation target is
therefore the DPU-to-DSI command-transfer datapath, rather than panel command
initialisation or TE source selection.

The panel TE pin is known to be GPIO82. It was verified at runtime that the
panel device can mux GPIO82 to `mdp_vsync`, but trying the primary, external,
and internal DPU VSYNC selectors did not produce a frame-done interrupt. A
temporary legacy ping-pong tearcheck test behaved identically. Matching the
downstream command encoder's TE timing (`hw_vsync_mode = 0`, timeout height
`0xfff0`) also retained the frame-start/frame-done timeouts. Combining that
timing with a static GPIO82 pinctrl route did not bring up USB networking and
was restored through temporary TWRP. The downstream driver also votes for
`RPMH_LN_BB_CLK3` as `ext_trig_clk` before panel enable. Reproducing that vote
through the mainline panel driver likewise did not bring up USB networking and
was restored. Both tests are deliberately absent from the source baseline and
deployed ESP; the current known-good baseline retains the stock panel sequence
and boots pmOS/USB networking reliably.

Next work: capture/program the downstream command-transfer or tearcheck state
that causes the first DPU ping-pong completion. Do not treat the brief flash
as first pixels, and do not enable the right panel until this path completes.

## Downstream vs mainline command-transfer comparison (2026-08-15)

Static comparison of the DPU->DSI command-transfer boundary against the
downstream SDE/DSI reference. Result: **no single obviously-wrong register was
found.** The mainline paths compute values equivalent to downstream:

- `dpu_encoder_phys_cmd_setup_intf_cfg()` binds INTF, PP (`bind_pingpong_blk`),
  MERGE_3D (via `mode_3d`) and DSC into the active CTL config, then programs
  `INTF_CONFIG2` compression/widebus. Structurally equivalent to downstream
  `sde_encoder_helper_update_intf_cfg()`.
- For `has_intf_te` panels only the RD_PTR/TE interrupt moves to the INTF block
  (`dpu_encoder_phys_cmd_atomic_mode_set`, mainline). Frame-done is still the
  ping-pong `intr_done`. So the `wait_for_idle -110` timeout is genuinely PP
  write-side completion, matching `wr_line=0`.
- DSI command-mode DSC stream config (`dsi_host.c:dsi_timing_setup` +
  `dsi_update_dsc_timing`): `wc = slice_chunk_size + 1`, STREAM0 width =
  `DIV_ROUND_UP(bytes_per_line*8, bits_per_pclk)`, `pkt_per_line = slice_count`.
  These equal downstream `dsi_ctrl_hw_cmn.c` `stream_ctrl`/`stream_total`
  (WORD_COUNT `stride+1`, width `/6` widebus or `/3`).
- Widebus is consistent across DPU and DSI (both call
  `msm_dsi_host_is_wide_bus_enabled`, gated on DSI 6G >= v2.5.0 + DSC).
- Mainline enables the command engine (`dsi_op_mode_config`:
  `CMD_MODE_EN | ENABLE`, CMD_MDP_DONE irq).

Leading remaining hypotheses (all need a live read to confirm/deny), since the
values are right in source but the frame still stalls:

1. **Widebus / version detection wrong on HW.** If SM8350 DSI minor-version
   detection does not report >= v2.5.0, `msm_dsi_host_is_wide_bus_enabled` is
   false and STREAM0 width is computed with `/3` instead of `/6` (2x wrong),
   so the DSI frame never completes and back-pressures the DPU write pointer.
2. **CTL active bindings not latched** (`CTL_INTF_ACTIVE` / `CTL_DSC_ACTIVE` /
   `CTL_MERGE_3D_ACTIVE`), or `INTF_CONFIG2` compression/widebus bits not set,
   so no compressed data reaches the ping-pong.
3. **DSC block (`dpu_hw_dsc`) pic_width/slice programming** disagreeing with the
   panel PPS.

Read-only instrumentation added to test 1 and 2 in a single boot (see below);
these changes do not alter programming and boot pmOS/USB normally.

## Live hardware capture (2026-08-15, kernel Image 1e0aa339)

Deployed the read-only diagnostic kernel via `/efi` (backup
`vmlinuz.pre-duo2diag` = 637da248...). Boot dmesg + DPU debugfs:

```
duo2-diag: cmd DSC widebus=1 wc=673 hdisp=224 slice_chunk=672 slice_cnt=2 |
  STREAM0_CTRL=0x2a10039 STREAM0_TOTAL=0x76400e0 CMP_CTRL=0x39003941
  CMP_CTRL2=0x2a0 MDP_CTRL2=0x6
te state: rd_init:1892 rd_frame:16 rd_line:13754 wr_line:0 intf_frame:22
duo2-diag: ctl0 FLUSH=0x0 START=0x0 INTF_ACTIVE=0x2 DSC_ACTIVE=0x3 MERGE_3D_ACTIVE=0x0
duo2-diag: intf1 INTF_CONFIG2=0x1111
DSI FIFO status=0xaaaa1210   (dev_err_once, ~4.68s)
```

debugfs `crtc-0/status`:
```
crtc:91 width:1344 height:1892
  mixer:0 ctl:0 width:672 height:1892
  mixer:1 ctl:0 width:672 height:1892
  plane:43 stage:1  fb:93 XR24 1344x1892  sspp[0]:sspp_8
encoder-0: intf:1 vsync:28 underrun:0 frame_done_cnt:146 INTF_MODE_CMD
```
(`frame_done_cnt` = frame_done_**timeout**_cnt.)

**Decoded — every configuration stage is correct:**
- DSI DSC stream: widebus=1 (so `/6` width path), WC=673 (`0x2a1`),
  STREAM0_TOTAL H=224/V=1892 (`0x0e0`/`0x764`), slice width 672 (`0x2a0`),
  MDP_CTRL2 databus-widen+burst. **Hypothesis 1 rejected** — the DSI stream is
  programmed exactly right on hardware.
- INTF_CONFIG2 `0x1111` = DATABUS_WIDEN(0) + DATA_HCTL_EN(4) + bit8 +
  DCE_DATA_COMPRESS(12). Compression enabled at the INTF. Correct.
- CTL: INTF_1 active, DSC_0+DSC_1 active (`0x3`), MERGE_3D=0. The absent
  merge_3d is **intended** for DSC merge (`get_3d_blend_mode` returns
  BLEND_3D_NONE when `dpu_encoder_use_dsc_merge` is true). **Hypothesis 2
  rejected.**
- Source path: 2 mixers (672 each) <- plane 43 / sspp_8 / fb 1344x1892.
  Full pipe SSPP_8 -> LM0/LM1 -> 2 PP -> 2 DSC(merge) -> INTF_1 -> DSI is bound.

**New, sharper conclusion:** with `wr_line=0`, `underrun=0`, `vsync=28`, the
INTF is not starving mid-frame — the DPU never emits **line 0**. TE is
delivered (vsync_cnt increments). So the break is at the *start* of the
pixel-fetch / DSC-emit handshake, not in datapath binding, DSI stream config,
PHY, rails, or panel DCS init. All of those are now positively confirmed good
on hardware.

**Remaining suspects (need next capture):**
1. **DSC block programming for merge** (`dpu_hw_dsc` regs): pic_width per DSC,
   `DSC_MODE_SPLIT_PANEL|MULTIPLEX`, `initial_lines`, ich_reset. If a DSC engine
   never releases its first line, PP write stalls at 0 with no underrun.
2. **DSI MDP FIFO not draining** (`DSI FIFO status=0xaaaa1210` seen once):
   read DSI_STATUS0 / int-status live during the stall to see if the MDP FIFO
   backs up.
3. **SSPP_8 fetch** actually starting (LM/SSPP CTL_LAYER active + sspp fetch).

Next instrumentation: dump `dpu_hw_dsc` config registers + the CTL LM/SSPP
active regs + DSI_STATUS0 at the kickoff-timeout, in one more boot.

## Full DPU register snapshot (2026-08-15) — no rebuild needed

The stock `dpu_encoder_frame_done_timeout()` already calls
`msm_disp_snapshot_state()` on the first timeout, which dumps every DPU block
(CTL/INTF/PP/SSPP/LM/DSC) to a devcoredump. Regenerated it with a reboot and
captured it live (devcoredumps auto-expire ~5 min). Saved:
`artifacts/phase8-dpu-snapshot/devcd1.txt`. This made the planned DSC/DSI probe
build unnecessary.

Decoded key blocks (active pair DSC_0=dce_0_0, DSC_1=dce_0_1):

- **DSC_0/DSC_1 config — correct and identical to downstream:**
  - `DSC_CMN_MAIN_CNF=0x83`: split(bit0)+multiplex(bit1)+1 slice/enc (bits[8:7]=1).
  - `DSC_PICTURE_SIZE=0x07640540` = 1344x1892; `DSC_SLICE_SIZE=0x03b202a0` =
    672x946.
  - `DSC_CTL` (pp mux): DSC_0->0 (PP_0), DSC_1->1 (PP_1).
  - `DSC_CFG=0x23801` = enable(0)+bpc8(11)+split(12)+multiplex(13)+cmd-mode(17).
    Byte-for-byte what downstream `sde_hw_dsc_1_2` programs.
  - **Runtime status:** `ENC_OUT_STATUS=0x0` (no output produced),
    `ENC_GENERAL_STATUS=0x32`, `ENC_HSLICE_STATUS=0x1d`, `ENC_INT_STAT=0x3b0`.
- **CTL_0:** DSC_ACTIVE=0x3, INTF_ACTIVE=0x2, MERGE_3D_ACTIVE=0x0 (all correct).
- **INTF_1:** `INTF_CONFIG2=0x1111` (compress+widebus); tearcheck height 0xfff0;
  tear rd_ptr regs live.
- **PINGPONG_0/1:** main block has **no registers** (len 0) on SM8350 - the PP
  is empty and all tearcheck lives in the INTF (this is why `has_intf_te`). The
  "wr_ptr" we watch is an INTF-tear register.
  `PP_DSC_MODE` at PP offset `0x0a0` is a legacy pre-DPU-7 register, not a
  missing SM8350 write: mainline deliberately assigns `setup_dsc`/
  `enable_dsc` only when `core_major_ver < 7`, while SM8350 is catalogued as
  DPU 7.0. The downstream Microsoft-derived driver makes the same distinction:
  it exposes the PP DSC feature only below hardware 7.0. On SM8350, DSC enable
  and PP binding instead live in the dedicated DCE/DSC blocks (`DSC_CFG` and
  `DSC_CTL`), both of which the capture proves are programmed correctly.
- **SSPP_8 (source):** `SRC_SIZE=0x07640540` (1344x1892), format `0xc0000101`,
  unpack `0x03020001` (XR24). Source pipe is programmed.
- Mixers: LM0/LM1 present, 672 each.

**Clocks (live clk_summary, no reboot):** all display clocks enabled and
running - pclk0 63.6 MHz, byte0 87.5 MHz, vsync 19.2 MHz, esc0 19.2 MHz, and
`disp_cc_mdss_mdp_clk` (MDP core, which clocks the DSC on SM8350) 200 MHz
(enable_cnt 2). No missing clock.

### Conclusion of the snapshot pass

**Every configured register in the DPU/DSI pipeline matches what downstream
programs, and every required clock is running - yet the DSC produces no output
(`OUT_STATUS=0`) and the INTF write pointer never advances, with zero
underruns.** This positively rules out register *configuration* as the fault
across DSI stream, INTF, CTL bindings, DSC (config + enable + mux), SSPP source,
mixers, PHY, rails, and panel DCS init. The remaining difference between
mainline (fails) and downstream (works) must be **non-config**:

1. **MDP core-clock vote.** mainline requested `core_clk_rate=166 MHz` (crtc
   state), rounded to the 200 MHz OPP. Compare against what downstream votes for
   this DSC panel - under-voting the MDP/DSC clock can leave a fully-configured
   DSC pipeline unable to complete a frame. Highest-value next check.
2. **Enable/flush/trigger sequencing** between LM/DSC/PP-INTF/CTL-start, or a
   global MDP/QoS/danger-safe or `CTL_DSC_FLUSH` step mainline orders
   differently.
3. **DSC ENC status decode** (`GENERAL_STATUS=0x32`, `INT_STAT=0x3b0`,
   `OUT_STATUS=0`) - needs the SM8350 DSC status-bit map to tell if the encoder
   is erroring or simply idle/starved.

The full snapshot is in `artifacts/phase8-dpu-snapshot/devcd1.txt` for the next
session.

## MDP core-clock hypothesis — tested and REJECTED (2026-08-15)

Downstream does not compute the MDP core clock in-kernel: `sde_core_perf.c`
reads it from a userspace-set CRTC property (`CRTC_PROP_CORE_CLK`), and its
no-bw-control fallback uses `max_core_clk_rate`. mainline computes
`vtotal*hdisplay*vrefresh*105%` ~= 166 MHz (-> 200 MHz OPP). Device
`max_core_clk_rate=460 MHz`, so downstream would plausibly run 2.3x faster.

Tested live without a rebuild via the core_perf debugfs: set `fix_core_clk_rate
=460000000`, `fix_core_ab/ib_vote=15500000`, `perf_mode=2` (FIXED), then forced
commits with fb blank toggles. Confirmed `disp_cc_mdss_mdp_clk` and perf
`core_clk_rate` both rose to **460 MHz**. Result: frame-done timeouts continued
(53->59 across forced commits) and `te state` still `wr_line:0`. **The MDP core
clock is not the cause** (consistent with the zero-underrun evidence). perf_mode
restored to 0.

Remaining leads: enable/flush/trigger **sequencing** (why `intf_frame` advances
but no pixel line is ever written), and decoding the DSC ENC status
(`GENERAL_STATUS=0x32`, `INT_STAT=0x3b0`, `OUT_STATUS=0`). The signature
"INTF frame period starts but zero pixel lines written, zero underruns" points
at the SSPP->LM->DSC pixel path producing nothing when the frame is triggered,
rather than a bandwidth/clock shortfall.

## Fetch / blend / tearcheck verification from the snapshot (2026-08-15)

Continued decoding the captured `artifacts/phase8-dpu-snapshot/devcd1.txt`
against the source. All correct, matching downstream:

- **CTL_LAYER_0/1 = 0x01080000** = BORDER_OUT (bit24) | SSPP_DMA0 at blend
  stage 1 (`fetch/mix` shift 18, `mix=2` -> `2<<18=0x80000`). The plane->mixer
  blend binding is correct for both mixers.
- **CTL_FETCH_PIPE_ACTIVE (0xFC) = 0x1** = BIT(0). `fetch_tbl[SSPP_DMA0]=0`, so
  the source pipe *is* in the per-frame fetch-active set. Not a missing fetch.
- **INTF_1 tearcheck** decoded: `TEAR_CHECK_EN=1`, `SYNC_CONFIG_VSYNC=0x001800a2`
  = BIT(19) counter-en + BIT(20) + `vsync_count=0xa2` (162 =
  19.2MHz/(vtotal*60), correct), `SYNC_CONFIG_HEIGHT=0xfff0`,
  `VSYNC_INIT_VAL=START_POS=0x764` (1892), `RD_PTR_IRQ=0x765`, `MDP_VSYNC_SEL=0`
  (= DPU_VSYNC_SOURCE_GPIO_0). **BIT(20) is the external-TE-enable bit**
  (`connect_external_te(true)` sets it on enable) - not an error; downstream
  `sde_hw_intf.c` is byte-identical in this whole path.

### Important caveat about "TE works"

`vsync_cnt` incrementing does **not** prove real panel TE pulses. The rd_ptr IRQ
fires whenever the tear counter crosses `RD_PTR_IRQ` (1893); a free-running
counter (`INT_COUNT_VAL` rd_ptr_line_count = 0x35d9 = 13785, far above
vtotal 1892) would raise that IRQ on its own. So the earlier "TE is fine"
conclusion is not established - the counter looks like it may be free-running
rather than TE-reset. Distinguishing real TE pulses from counter free-run needs
a live test (e.g. GPIO82 edge count vs tear counter), which requires pmOS.

## Overall conclusion after this pass

Every mainline DPU/DSI register and code path examined - datapath binding, DSC
config/enable/mux, DSI DSC stream, INTF compression, clocks (incl. forced max),
core-perf sequencing, SSPP fetch-active, CTL_LAYER blend, and the INTF
tearcheck/external-TE programming - is correct and matches the downstream SDE
reference. **The fault is not in mainline's DPU/DSI register programming.** The
two suspects that remain both require live testing:

1. **Physical TE path**: whether panel TE (GPIO82) actually reaches the MDP TE
   input (GPIO_0), vs the tear counter free-running. `vsync_cnt` cannot tell
   these apart. The handover records that a static GPIO82->mdp_vsync route was
   tried but broke USB; the routing is unresolved.
2. **Panel-side handshake**: whether the Elgin panel is actually driving TE and
   accepting continuous command-mode DSC frames (brief-flash-then-black).

### Blocker (resolved 2026-08-16)

pmOS was restored. Live probe immediately confirmed the root cause below.

## ROOT CAUSE FOUND & PARTIAL FIX (2026-08-16)

**Root cause: the panel TE (GPIO82) was never routed to the MDP.** Live check on
the diagnostic kernel: `pin 82 (GPIO_82): UNCLAIMED`. The DTS had no `te-gpios`
and no `mdp_vsync` pinctrl at all - only `reset-gpios`. So the INTF external-TE
was enabled but the physical TE reached nothing; the tear counter free-ran and
no command-mode frame completed. (`vsync_cnt` incrementing had been a false
"TE works" signal - it was the free-running counter crossing RD_PTR_IRQ.)

**Fix applied (DTS only, kernel unchanged):** added an `mdp_vsync` pinctrl state
muxing GPIO82 -> `function = "mdp_vsync"` (GPIO82 is in the SM8350 mdp_vsync pin
group; stock uses `qcom,platform-te-gpio = GPIO82`), and referenced it from the
panel node `pinctrl-0` - matching the mainline `eliza-mtp.dts` cmd-panel
pattern. The earlier failed attempt used a *static route/hog* (wrong for a
panel-driven input) which is likely why it broke USB; the proper panel-node
pinctrl state does not.

New DTB `baf387f1...` deployed (backup `sm8350-...dtb.pre-te-mdpvsync` =
`194e870a`). After reboot: **USB survived**, and
`pin 82 (GPIO_82): device ae94000.dsi.0 function mdp_vsync group gpio82`.

**Result - datapath now moves (was fully stalled):**

| signal | before TE fix | after TE fix |
| --- | --- | --- |
| INTF `wr_line` | 0 (always) | **12** |
| DSC `ENC_OUT_STATUS` | 0x0 | **0x3** (producing output) |
| DSC `ENC_HSLICE_STATUS` | 0x1d | 0x25 |
| `dsi_isr` interrupts | 21236 (error churn) | **0** (clean) |

So the TE routing was the missing piece to get the SSPP->LM->DSC->DSI pixel path
flowing. Snapshot saved: `artifacts/phase8-dpu-snapshot/devcd-te.txt`.

## Remaining issue: mid-frame stall at line 12

The transfer now starts cleanly but the DPU write pointer freezes at ~line 12
and frame-done still times out; `wr_line` holds at 12 across samples, no DSI
errors, `dsi_isr`=0. Signature = DSI->panel backpressure: the DPU fills the DSI
line buffer (~12 lines) and then the panel does not drain it, so the write
pointer stalls. With TE now working, the DSI HS-rate / pixel-rate and the
panel-side DSC PPS actually matter (earlier "DSI-rate variations: no visual
change" tests predate the TE fix and should be revisited). Next: probe the DSI
controller state at the line-12 stall and re-examine the panel DSC PPS / HS rate
vs what the panel actually accepts.

### PPS and fourth-rail follow-up (2026-08-16)

An unconditional panel-enable log showed that packing `ctx->dsi->dsc` at that
point produces an incomplete, mostly-zero PPS. The DSI host populates the DSC
configuration later in its lifecycle. Sending that generated PPS is invalid;
the driver now sends the verified 128-byte Microsoft MP PPS. The line-12 stall
is unchanged with the verified PPS, so it is not its remaining cause.

The Microsoft Android DTS also establishes that each Elgin panel needs a fourth
rail, `ddic-supply = <&L1D>`, at 1.216 V (`pm8350b_l1`). Mainline had only
`vdd`, `vddio`, and `vdda`. A test that relabeled/reprogrammed mainline's
PM8350B LDO1 and moved the USB QMP PLL to LDO5 failed to boot and returned to
Fastboot. There was no pstore record. It was fully reverted through TWRP:
the ESP now again uses `vmlinuz` SHA-256 `6c8b971b...` and DTB SHA-256
`baf387f1...`; Project Mu was restored to `boot_a`. Do not retest this by
repurposing an existing regulator until the board's complete PMIC rail mapping
and all consumers are verified.

### Follow-up source comparison (2026-08-15)

Two apparent downstream differences were checked and are not current causes:

- Downstream's DCE code supports an ICH-reset override in `ENC_DF_CTRL`, but
  enables it only for half-panel partial updates. The active Duo 2 framebuffer
  is a full 1344x1892 update, so both downstream and mainline correctly leave
  those bits clear.
- `SSPP_8`'s scanout address is not zero. `SRC0_ADDR` is at offset `0x14`, and
  the capture records its mapped IOVA as `0x00002000`; the zero at offset
  `0x04` is not an address register.

The next discriminating test should force an SSPP solid fill for one commit.
It bypasses memory fetch while retaining LM, DSC, CTL, INTF, DSI, and the panel.
If `wr_line` advances, investigate the SSPP/IOMMU fetch path; if it remains
zero, focus on the DPU-to-DSC trigger/emit handshake. Make this a temporary,
recoverable diagnostic kernel change only.

### SSPP solid-fill test — REJECTED (2026-08-15)

A temporary kernel forced a white SSPP solid fill for the active DPU 7.x
scanout. This bypasses the framebuffer source address and IOMMU fetch but leaves
the LM, two DSC blocks, CTL, INTF, DSI stream, PHY, and panel path intact. It
made **no difference**: `intf_frame` advanced (5, 12, 18), `wr_line` stayed
zero, and every frame still timed out. The source-fetch/IOMMU/VBIF path is
therefore ruled out. The failure is after solid-fill generation: the
LM-to-DSC/CTL/INTF command-transfer emission handshake.

The test Image SHA-256 was
`f29c11b24293e9a23f19e80218927a688a8d555ffe5db67b856e724ed314b31a`.
It is deliberately not retained in source; restore ESP
`vmlinuz.pre-solidfill` (`1e0aa339...`) before the next experiment.

### CTL kickoff / two-level flush trace — REJECTED (2026-08-15)

Two temporary logging Images traced the actual command-mode commit sequence on
the Duo. They were restored afterward; the deployed `/efi/vmlinuz` is again
the verified baseline `1e0aa339...`.

Every failed commit performed `CTL_PREPARE` before `CTL_START`, and START saw
the expected top-level flush mask `0x4208c0`. On the first modeset, the SM8350
two-level CTL flush wrote `INTF_FLUSH=0x2` (INTF_1) and
`DSC_FLUSH=0x3` (DSC_0 + DSC_1). Later damage commits continued to write
`DSC_FLUSH=0x3` before START. The top-level bit 30 present on later commits
has a zero peripheral submask; it is not a missing DSI/DSC sub-flush.

This verifies the actual mainline order is PREPARE -> two-level FLUSH -> START,
not merely that those calls exist in source. The downstream difference in when
the cached flush state is cleared is therefore not the cause of the no-line-0
failure. Drop CTL kickoff sequencing as a primary lead; the remaining focused
lead is decoding the DSC encoder status / its required non-register runtime
state.

### DSC setup calculation trace — REJECTED (2026-08-15)

A temporary logging Image captured the inputs at
`dpu_encoder_prep_dsc()` immediately before the DCE engines are programmed:

```text
pic=1344x1892 slice=672x946 count=2 bpc=8 bpp=128
xmit=512 dec=592 enc_w=672 initial_lines=2 mode=0x3 engines=2
```

`mode=0x3` is split-panel + multiplex (DSC merge). The current mainline
initial-line calculation produces **2**, and the downstream SDE calculation
with the same panel values also produces 2. Thus the DSC setup inputs and
runtime calculation agree; neither initial-line latency nor a panel DSC PPS
parameter mismatch explains the stalled first line. The Image was removed from
the ESP and the verified baseline `1e0aa339...` restored.

### DSI FIFO status decode — consequence, not a separate root cause (2026-08-15)

The baseline kernel reports `DSI FIFO status=0xaaaa1210` once and then its
error worker repeatedly reports state `0x4`.  State `0x4` is
`DSI_ERR_STATE_FIFO`, not a protocol or PLL error.  The generated 6G register
map and the downstream SM8350 controller driver decode the meaningful high
bits of `0xaaaa1210` as HS FIFO underflow on data lanes 0--3 (bits 19, 23, 27,
and 31); the other set bits are FIFO state/watermark bits.  In particular, the
command-MDP FIFO-underflow bit (7) is clear.

This is expected once a command frame has begun but the DSC/INTF path emits no
first line: the DSI lanes have nothing to serialize.  It corroborates the
existing `ENC_OUT_STATUS=0` / `wr_line=0` conclusion, but does not identify an
independent DSI host setup defect.  Mainline's generic error worker logs every
nonzero FIFO status while downstream filters/masks explicit error bits, which
explains the noisy repeated `dsi_err_worker: status=4` messages.  Do not treat
that logging difference as a display fix.

## Rejected: mainline DSC `initial_lines` calculation (2026-08-15)

The downstream DCE code would calculate three initial lines for the Duo 2's
8 bpc, 8 bpp, two-slice mode, while mainline's helper calculates two.  A test
kernel ported that calculation and then added an unconditional diagnostic at
the call site.  The active test still captured `ENC_DF_CTRL=0x257c0002` and
never printed the diagnostic, while retaining the identical frame-done
timeouts and `0xaaaa1210` DSI FIFO status.  The helper
`dpu_encoder_prep_dsc()` is therefore not reached by the active console
commit; changing it cannot program this pipeline.  The experiment was
reverted in source.  The test snapshot is
`artifacts/phase8-dpu-snapshot/devcd-lines3.txt`.

Calling that helper explicitly after resource enable was also tested as a
cold-boot workaround. It booted normally but left the same FIFO status,
zero-line output, and frame-done timeout, so it too was reverted. DSC setup
and stale UEFI state are not the immediate blocker; the remaining boundary is
the command-mode start/request path from INTF to DSC.

The handoff path can skip `atomic_enable`, leaving the cached encoder DSC
pointer empty even though DSC resources are routed. Refreshing that pointer
from the DSI host at `prepare_for_kickoff()` and programming the DSC blocks was
also tested. It restored the expected configuration but did not produce output
or alter the timeouts, so that workaround was reverted as well. The next
meaningful step is to port the downstream command-encoder state machine rather
than continue changing DSC setup values.

## Attempted live reference

On 2026-08-15, slot B was selected solely to obtain a known-good Android PLL
register dump. It is not marked unbootable, but its retry count decremented
from 7 to 6 and it returned directly to Fastboot. A one-time `fastboot boot`
of the preserved original `partition-backups/boot_b.img` behaved the same.
Nothing was flashed; the active slot was returned to A and pmOS booted again.
Consequently, live Android register comparison is unavailable until stock
Android is restored.

An existing downstream Android-common 5.4 `Image` and its MP DT overlay were
also tested on the ESP with the pmOS initramfs.  After the Project Mu selector,
the display went black while the UEFI on-screen keyboard remained available;
the host saw neither USB networking nor Fastboot.  This is not a usable UEFI
boot path for that Android kernel (and does not establish a display result).
TWRP was used to restore the saved mainline kernel and DTB; their SHA-256
hashes matched the pre-test files and mainline kernel `#30` booted normally.
Keep the downstream tree as a source-level register/sequencing reference only.

## Live stock Android baseline (2026-08-15)

Stock Android `2023.501.541` was subsequently restored on slot A and rooted
with a Magisk-patched copy of the matching OTA `boot.img`.  This establishes a
working reference OS.  Project Mu and the pmOS ESP/root were then restored
from the verified host backups using the exact GPT sector geometry documented
in `docs/android-pmos-transition.md`; Project Mu is again installed in
`boot_a` and pmOS is again the active development environment.

The rooted Android runtime confirms both physical DSC connectors are active:

```
card0-DSI-1: connected, enabled, 1344x1892x90x123348cmd
card0-DSI-2: connected, enabled, 1344x1892x90x123334cmd
surface display state: display_c3 375 display_r2 355
```

This is the first live confirmation that the C3 and R2 paths can operate
simultaneously at 90 Hz.  Android boot log records two
`dsi_display_set_mode` calls for 1344x1892 at 90 Hz, and both `dsi_ctrl` IRQs
are active.  The complete capture is
`artifacts/pre-android-restore/android-display-baseline.txt`; the exact stock
kernel config is `android-2023.501.541-kernel.config.gz` in the same folder.

Direct DPU-register comparison is still unavailable from this production
kernel: it has neither `CONFIG_DEBUG_FS` nor `/dev/mem`.  Magisk root exposes
DRM connector state, `/sys/devices/.../display_state`, boot dmesg, and DRM
vblank tracing, but not the downstream DPU debug register blocks.  A dedicated
instrumented Android kernel (or an explicit downstream register-dump hook) is
therefore required for a register-for-register comparison.

## Sources

- `artifacts/phase0-20260814-0718/extracted/vendor_boot_a/android-vendor.dts`
  fragments 30–44
- `artifacts/phase0-20260814-0718/extracted/dtbo_a/overlay-11.dts`

## Stable left-panel scanout achieved (2026-08-16)

The left Elgin C3 MP panel now displays the complete Linux boot log and a
stable login prompt at its native 1344x1892 resolution and 60 Hz. The final
transport settings are:

- one DPU DSC encoder, two 672x946 soft slices, and two slices per DSI packet;
- exact Microsoft DSC 1.1 PPS/rate-control values;
- 700 MHz DSI lane rate with Microsoft's 14-byte D-PHY timing;
- **116,666,667 Hz DSI pixel-clock request**, derived exactly like downstream:
  `700 MHz * 4 lanes / 24 bpp`;
- GPIO82 routed as `mdp_vsync`, with DPU timer0 used for the current tearcheck
  trigger workaround;
- Project Mu panel initialization and one encoded command-mode null byte.

The decisive blocker after TE was fixed was pixel-to-byte pacing. The previous
46,666,666 Hz request produced briefly decoded grid/bar content, then the DDIC
dropped from healthy DCS power mode `0x9c` to `0x08` and blanked. A 63,636,364
Hz test behaved the same. At 116,666,667 Hz the clock framework realizes
116,666,651 Hz, the delayed panel status remains `0x9c`, DSI interrupts advance,
and there are no frame-done or kickoff timeouts.

The DSI 6G register map was also verified during this pass. Mainline shifts
the MMIO base by four bytes for 6G hosts, so its generated symbolic offsets
already address the same physical registers as the downstream Qualcomm driver;
an apparent extra four-byte register correction was rejected and removed.

Known-good EFI copies:

- `/efi/vmlinuz.known-good-display`, SHA-256
  `d73355ecd0318d88ddd29cf7bd02567e7fbbf7f25ecabfff49531bf435b83451`
- `/efi/sm8350-microsoft-surface-duo2.dtb.known-good-display`, SHA-256
  `815c80ef2bfada64279f3d41c1cf6a1b9866e9a0cd41e81763caef1667905282`

This closed the first-pixels/native-resolution/60-Hz blocker at that point.
The later sections record completion of 90 Hz, brightness, blank/unblank,
runtime power-down, and suspend/resume.

## DCS brightness control (2026-08-16)

The Elgin driver now registers a standard raw backlight device as
`/sys/class/backlight/ae94000.dsi.0`, with the stock panel range 0-2047 and a
default level of 589 (`0x024d`). It uses the upstream 16-bit, MSB-first DCS
brightness helper, matching the effective wire encoding of Qualcomm's stock
`qcom,mdss-dsi-bl-inverted-dbv` path.

A live nonzero test changed the panel from 589 to 256 and back to 589. The
change was clearly visible, scanout remained stable, and the panel retained
healthy DCS power mode `0x9c` with no DSI or frame timeout. The deployed test
kernel SHA-256 is
`8817a777c9987c9bad962c1f1bb810f1e6b5502a8818b4e58a803f40d612fb36`;
the earlier known-good display kernel remains available at
`/efi/vmlinuz.known-good-display`.

### Dual-panel GNOME brightness failure (2026-08-25)

The later GNOME image exposed two brightness sliders, but both controlled the
left panel and rapid changes could corrupt command-mode scanout. This is two
separate faults rather than one compositor policy issue:

- Mutter's `org.gnome.Mutter.DisplayConfig.Backlight` property reported both
  `DSI-1` and `DSI-2` at 656, while the two actual sysfs values were 656 and
  589. Both raw backlight devices were parented below their MIPI-DSI panel
  devices. Mutter matches a raw backlight by finding its DRM-connector parent;
  without one, both outputs fell back to the first raw device.
- Microsoft's downstream path holds `panel_lock` across every DCS brightness
  transfer. The experimental Elgin driver had no equivalent serialization,
  while Mutter submits slider updates asynchronously and each callback also
  temporarily changes `dsi->mode_flags`.

Kernel package r7 therefore provides a kernel-only correction: move each
backlight device below the connector passed to `get_modes()`, protect panel
commands and `mode_flags` with a panel mutex, and coalesce ordinary brightness
writes to one DCS command per approximately 12 ms. The zero-brightness
first-frame gate remains synchronous. After deployment, sysfs resolved the left
backlight below `card0-DSI-1` and the right backlight below `card0-DSI-2`.
Mutter's live `Backlight` property then exposed one active entry per connector,
both initially at the correct sysfs value of 589. The sliders controlled the
correct panels, but the 12 ms coalescing interval still allowed repeated DCS
writes during Mutter's redraw burst and corrupted each panel independently;
fast or large changes could leave the full panel persistently corrupted.

A controlled test after reboot kept GDM static and changed only the left raw
backlight from 708 to 400 for ten seconds and back to 708. It changed brightness
without any corruption. This rules out the brightness value and byte order and
isolates the trigger to overlap between runtime DCS transfers and active
command-mode redraw. Kernel r8 changes the worker to a 500 ms trailing-edge
debounce: every slider event postpones the transfer, so only the final value is
sent after compositor redraw has settled. It also uses `system_dfl_wq` instead
of the deprecated `system_wq`. With r8 deployed, moderate and rapid large-range
changes on both GNOME sliders retained the correct per-panel mapping and caused
no transient or persistent corruption. The deliberate cost is approximately
500 ms of brightness latency after slider activity stops.

### Standard DRM tiled-monitor topology (2026-08-25)

Kernel package r12 keeps both physical DSI connectors, CRTCs, and independent
TE/vblank timing, but assigns the C3 and R2 connectors to locations `(0,0)` and
`(1,0)` in one standard `2x1` DRM TILE group. Each tile remains 1344x1892 and
the group is marked as one physical monitor. This avoids inventing a virtual
connector that would hide the hardware's independent scanout and failure
semantics.

With the legacy two-logical-monitor `monitors.xml` removed, Mutter 50.4 reported
one 2688x1892 built-in monitor with combined 60 Hz and 90 Hz modes. GNOME
Display Settings showed one display, the desktop was continuous, and maximized
and fullscreen windows spanned the complete surface. The deployed r12 kernel
therefore validates the kernel-to-compositor TILE path.

TILE also intentionally reduces GNOME to one brightness control, associated
with the representative left connector. Because the physical panels still
require separate DCS writes, r13 adds panel-driver mirroring: a request received
through either raw backlight copies the value to its tile peer and schedules
both existing 500 ms corruption-safe workers. Live testing confirmed that both
panels follow moderate, rapid, and low slider changes. Their stored and actual
brightness values matched at 1036 after testing, with no visible corruption or
DSI/frame errors. The left panel changes briefly before the right because the
two independent DSI command queues are serviced sequentially.

### Flicker-free low brightness (2026-09-01)

The Elgin OLEDs visibly flicker when their physical DCS brightness falls below
the panel's PWM boundary. Controlled raw-DBV tests narrowed this device's clean
boundary to 560: values at and above 560 were stable, while lower values
progressively flickered. Microsoft's downstream display source independently
documents a nominal boundary of DBV `0x280` (640). Its December-era workaround
disables encoder idle power collapse below that point.

That downstream workaround was tested directly rather than assumed. Kernel
r52 set SM8350 `has_idle_pc=false` globally, yet both panels still flickered at
raw DBV 220. The deployed r53 kernel restores normal idle-PC support; retaining
the global disable would waste power without fixing the remaining physical PWM
flicker. The stock MP panel initialization, PLC enable (`0x55 0x04`), DCS
brightness byte order, and C3 PLC parameter sequence already match the current
driver, so no additional known panel command was missing.

A live proof kept both physical backlights at a stable value and applied a 25%
CRTC gamma ramp to both scanout pipelines. The display became substantially
dimmer and the flicker disappeared. The production implementation therefore
uses Mutter's existing color-management pipeline instead of embedding a
compositor policy in the panel driver:

- device package r47 tags both backlights with
  `ID_BACKLIGHT_FLICKER_FREE_MIN=560`;
- Mutter r6 uses ordinary raw backlight control from 2047 down to 560;
- below 560, it holds both physical DBVs at 560 and scales the tiled monitor's
  reference luminance by `logical_brightness / 560`;
- returning above the boundary restores reference-luminance factor 1.0.

The initial Mutter r5 prototype updated the color state synchronously from the
Shell brightness callback. This reproduced the exact hazard documented by
Mutter's software-backlight implementation: invalidating the onscreen during a
frame-clock dispatch briefly showed rotated or stale screen elements. Mutter
r6 schedules the combined color/backlight transition on the main-loop idle
queue before issuing the physical write. Repeated slider movement then showed
no transient artifacts.

Final validation explicitly requested the minimum logical value 20 through
`org.gnome.Mutter.DisplayConfig.SetBacklight`. Mutter continued to report
logical value 20 while sysfs reported physical DBV `560` for both panels. Both
panels were equally dim, flicker-free, and corruption-free. This preserves the
full useful UI range while avoiding the OLEDs' unstable physical PWM region.

An earlier GNOME session also logged repeated offscreen-effect allocation
failures (`Failed to create texture 2d due to size/format constraints`). Debug
symbols and a live GDB capture showed that the failed callers included Shell
theme transitions, blur/shadow nodes, and generic offscreen effects. Requested
textures were ordinary premultiplied RGBA8 (`COGL_PIXEL_FORMAT_RGBA_8888_PRE`)
and were small: observed sizes included 50x50, 104x44, 152x152, 208x64, and
826x822. This rules out combined-display geometry or a maximum-size limit.

A raw AArch64-register capture at Cogl's GL3 proxy check confirmed the actual
mapping: `GL_TEXTURE_2D`, `GL_RGBA8`, `GL_RGBA`, and `GL_UNSIGNED_BYTE`. For a
208x64 request, `GL_PROXY_TEXTURE_2D` reported width 208, so the check succeeded.
An independent surfaceless EGL/OpenGL test identified Mesa 26.1.6 Freedreno
FD660, reported `GL_MAX_TEXTURE_SIZE=16384`, and successfully ran the same proxy
query from 50x50 through 8192x8192 with no GL error. After deploying kernel r8
and starting from clean scanout, repeated Quick Settings transitions produced
no new warning. The prior warning storm is therefore treated as secondary,
session-local GL state damage following display corruption, not evidence for a
persistent Mutter geometry bug or a Freedreno RGBA8 limitation. No speculative
userspace patch is carried; if it recurs, capture that damaged session's proxy
result and GL error before restarting GNOME.

The first full fbdev power-down/unblank tests also restored scanout and panel
power mode `0x9c`, but exposed a full-screen noise frame before the console
returned. Inspection found that the experimental driver's off path had
collapsed Microsoft's two stock waits into one: stock requires Display Off,
120 ms, Sleep In, then 110 ms. The driver was corrected to preserve both
delays; clean-transition validation remains pending.

## Clean blank/unblank (2026-08-16)

The resume artifacts had two distinct causes. The recurring rectangular DSC
corruption occurred because the DTS still selected the free-running DPU
`timer0` tear source even though GPIO82 was now correctly routed to
`mdp_vsync`. Switching `qcom,te-source` to the physical primary input
`mdp_vsync_p` removed the recurring corruption. This test only became
meaningful after the pixel-clock fix; older TE-selector failures predated it.

One full-screen noise frame remained because Display On exposed uninitialised
panel GRAM before the first Linux command-mode frame. The driver now holds DCS
brightness at zero through Display On and the first frame interval, then
restores the requested backlight level after 100 ms. Two live five-second
power-down/unblank cycles returned directly to a clean console with no noise,
zero underruns/timeouts, and panel power mode `0x9c`.

Current artifacts:

- kernel SHA-256:
  `e6340b1e5d02fe0fe6b03dc06705c3baabe5f8457f21ca9b10cb74f6eb5d569f`
- external-TE DTB SHA-256:
  `bfe62d90bd0c55840de6b9070bb3593d7f4d4fd324bd363f847aa4686f468404`

Runtime power-down was verified during a subsequent clean blank cycle. DSI
pixel, byte, byte-interface, and escape clocks all reached enable/prepare count
zero. The panel-exclusive L12C, L1D, and L13C regulator enable counts reached
zero; the shared L6B, L2B, and L5B rails each released exactly one display
vote. All clock and regulator votes restored on unblank. The only remaining
diagnostic is a nonfatal `encoder is disabled` CTL_START wait message during
shutdown; it does not correspond to an underrun, timeout, or failed resume.

## 90 Hz and system suspend/resume (2026-08-16)

A controlled 90 Hz boot uses the stock Elgin MP `timing@1` values: unchanged
1344x1892 geometry, porches, DSC PPS, and 14-byte D-PHY timing; DCS `0x76=1`;
760 MHz DSI lanes; and a 126,666,667 Hz pixel-clock request. DRM reports the
active mode as 1344x1892 at 90 Hz with a 254.793 MHz mode clock. The DSI host
reports 760/126.667 MHz, GPIO82 emits TE, panel power mode returns `0x9c`, and
there are no underruns or frame-done timeouts. This validates 90 Hz as a boot
mode; advertising both modes and switching at runtime remains future cleanup.

The runtime-switching gap is structural rather than a missing second mode in
`get_modes()`. The experimental panel stores one `refresh_rate` selected at
probe and uses it for DCS `0x76`; both DSI controller nodes independently pin
`qcom,hs-rate=760000000` and `qcom,pixel-rate=126666667`, which the local MSM
DSI changes use instead of rates calculated from the DRM mode. The panel API
has no mode-set callback, so simply advertising 60 and 90 Hz would let DRM
change its nominal mode without changing the panel timing selector or the
700/760 MHz lane and 116.667/126.667 MHz pixel-rate tuple. A safe implementation
needs a mode-aware bridge in front of the panel (or an equivalent upstreamable
interface), with the selected refresh propagated to the MSM DSI host before
its clock/PHY setup and DCS `0x76` sent while scanout is quiescent. Both panel
instances must complete the same transition in one atomic modeset.

Kernel package r9 implements the first runtime-switching test. Each connector
now advertises otherwise-identical 60 and 90 Hz modes, with 90 Hz preferred.
The local MSM DSI host retains both validated clock tuples and selects one from
`drm_mode_vrefresh()` during its bridge `mode_set`, before PHY/clock enable. It
also propagates the chosen lane rate to the attached MIPI-DSI device, allowing
the panel's subsequent full disable/prepare/enable sequence to send the matching
DCS `0x76` value. Unsupported refresh rates are rejected on hosts carrying the
Elgin rate profile. Both changed objects and the Duo 2 DTB compile cleanly with
LLVM in the clean `db_mu` environment. Live atomic-switch validation remains
pending; kernel r8 remains the known-good rollback.

Live r9 testing confirmed that Mutter can atomically select both advertised
modes and that each DSI host programs the matching lane clock, pixel clock, and
panel DCS selector. Both panels are clean at 90 Hz. Either mixed arrangement
(left 60/right 90 or left 90/right 60) is also clean, proving that both panel
instances and both DSI pipelines can operate at 60 Hz. Corruption appears only
when both CRTCs run at 60 Hz simultaneously, most visibly during interaction in
the upper part of the left display.

The failure is a shared DPU core-clock aggregation issue rather than DSI timing
or memory bandwidth. Forcing the DPU performance state to its maximum core and
bandwidth values removed the corruption. Releasing the fixed average/instant
bandwidth votes while retaining a fixed core clock remained clean, and lowering
that fixed clock to 250 MHz also remained clean. Thus no bandwidth override is
required; simultaneous dual-60 scanout needs a 250 MHz DPU core floor. Kernel
package r10 adds an SM8350 catalog value for that dual-CRTC minimum and applies
it while aggregating the active CRTC requirements. The affected DPU objects,
DSI host, panel, and Duo 2 DTB compile successfully with LLVM. Its final test is
to deploy r10, verify that reboot cleared the debugfs override, then repeat a
synchronized 90 -> 60 -> 90 visual test.

That final validation passed on deployed package `7.2_rc7-r10` (kernel build
`#11`). After reboot, debugfs reported `perf_mode=0` and zero fixed core/AB/IB
votes. The normal governor selected `core_clk_rate=250000000`. Mutter switched
both connectors from 90 Hz to 60 Hz together; both DSI hosts selected
700/116.667 MHz, both panels remained visually clean during upper-screen
interaction, and no DSI/DPU underrun or frame-done timeout appeared. Switching
both connectors back to 90 Hz selected 760/126.667 MHz and was also visually
clean. Runtime 60/90 Hz switching and the dual-CRTC clock-floor blocker are
therefore complete.

The first suspend attempt entered s2idle but could not wake. The board DTS had
left `pon_pwrkey` and `pmk8350_rtc` disabled, while the only registered
`rtc-efi` device returned `-EIO`. After enabling both PMK8350 children, they
still did not bind because `CONFIG_POWER_RESET_QCOM_PON` and
`CONFIG_RTC_DRV_PM8XXX` were modules and the experimental rootfs has no
matching module installation. Building both drivers into the kernel provides
`pmic_pwrkey`, `/dev/rtc1` (`rtc-pm8xxx`), and working wake sources.

Eight-second `rtcwake -d /dev/rtc1` tests passed for both `freeze` (s2idle) and
`mem` (deep). In both cases the display followed its full off/on sequence,
brightness was restored after the first frame, SSH returned, and the panel
settled at power mode `0x9c` with the 90 Hz DRM mode still active. No DSI/DPU
underrun, vblank, or frame-done timeout was logged.

Current deployed artifacts:

- kernel build 105, SHA-256
  `e7de17939d70a9d7c1f1c41d2ea81610b7a52024a5ca3580e6ae4a486652eef8`;
- DTB SHA-256
  `39d7e20c10596ce2a2dfa00928de769668a8c76b7532733451ae6a3142f0f944`.

The exact pre-90 60 Hz build 103 rollback pair is preserved locally as
`artifacts/vmlinuz.stable-60-build103` and
`artifacts/duo2.stable-60-build103.dtb`.

## Latest controlled tests (2026-08-16)

The current left-panel configuration has the GPIO82 TE route, GPIO52 external
trigger pinmux, two-DSC/two-slice command transport, exact Microsoft C3
initialisation bytes, and the 14-byte Microsoft D-PHY timing override.  With
that configuration the screen passes the UEFI framebuffer-corruption stage and
briefly shows recognizable test content: white at the top/middle and a red grid
elsewhere.  One boot showed this twice.  It then turns black and the DPU keeps
reporting frame-done timeouts; frames are therefore still not completing.

At boot the DPU packs a DSC PPS which differs slightly from the extracted
Microsoft PPS.  The panel driver deliberately sends the Microsoft PPS; this
is necessary for any visible output.  A controlled test instead sent the
generated PPS (thereby matching the DPU encoder configuration) and produced
only black after framebuffer hand-off.  The deployed kernel has been restored
to the Microsoft PPS.  This establishes that the next task is to make the DPU
encode the vendor PPS configuration, not to replace the panel PPS with the
generic calculated variant.
