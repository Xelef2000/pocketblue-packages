# Surface Duo 2 DTS gap analysis

This document records the first comparison between the upstream board DTS and
the Android device tree recovered during Phase 0.  It is an inventory, not a
request to copy Android bindings into mainline.

## Sources examined

* Upstream: `linux-mainline-clean/arch/arm64/boot/dts/qcom/sm8350-microsoft-surface-duo2.dts`
* Android base tree: `artifacts/phase0-20260814-0718/extracted/vendor_boot_a/android-vendor.dts`
* Android DTBO set: `artifacts/phase0-20260814-0718/extracted/dtbo_a/`

The DTBOs are Qualcomm `lahaina` (SM8350) overlays.  They are selected by
`qcom,board-id`; for example `overlay-0` is board id `0x10008`, revision `6`.
They contain both generic Qualcomm panel definitions and Duo-specific
`elgin` definitions, so they must be treated as a reference rather than as a
direct board DTS.

## Already represented upstream

The upstream board DTS supplies the board model/compatible, PM8350 family
regulators, reserved TLMM GPIO ranges, UART, UFS rails and reset GPIO, USB
PHY rails, USB controller enablement, and firmware names for ADSP/CDSP/MPSS/
SLPI.  This is sufficient for the Phase 1--3 boot, UFS and USB-networking
baseline.

## Board-specific gaps found in the Android overlays

| Area | Android reference | Mainline direction |
| --- | --- | --- |
| Dual internal display | Two `elgin` command-mode OLEDs (`dsi0 c3`, `dsi1 r2`) and synchronized mode, 1344x1892, DSC, 60/90 Hz, panel reset/TE GPIOs and panel rails | Write upstream DRM panel driver(s), model each DSI link and graph endpoint in the Duo DTS, then add only standard DRM/DT bindings. |
| Display extras | Qualcomm `qcom,mdss-*` data plus `surface-*` AOD, ELVSS, external-trigger and refresh-rate commands | Do not copy proprietary properties.  First establish basic modeset; evaluate AOD/VRR only after standard panel support works. |
| Digitizer | `hid-over-spi`, 32 MHz, GPIO84 interrupt, 1.8 V supply | Add a standards-compliant HID-over-SPI node and pinctrl state after confirming the bus controller and GPIO mapping. |
| NFC | `nq@28` and vendor GPIO/power properties | Map the exact chip and use its upstream binding/driver, or defer if no upstream driver exists. |
| ToF / cameras / fingerprint | `ams,tof8801`, Qualcomm camera nodes, `fpc,fpc1020` | Independent Phase 8 work.  Each needs its own upstream binding/driver assessment; do not add vendor-only nodes. |
| Surface utility / SMEM | `surface,surface_util`, `surface,oem-smem`, `surface,ponhob-smem` | Downstream-only interfaces.  Keep out of the DTS unless an upstream driver and binding are designed. |

## GPIO and regulator inventory requiring confirmation

The Android display reference uses reset GPIO50 / GPIO51, TE GPIO82 / GPIO83,
and display frequency GPIO166 / GPIO167.  Its panel rails resolve to PM8350
family regulators (`L12C`, `L13C`, `L2B`, `L1D`).  These values are useful
bring-up leads, but must be verified against hardware behavior and the
upstream regulator naming before being placed in the board DTS.

The digitizer reference uses GPIO84 for interrupt and PM8350C L3 as its
supply.  ToF uses GPIO97 enable and GPIO116 interrupt.  The recovered nodes
also identify SPI, I2C/CCI and camera buses that have no corresponding
Duo-specific upstream children yet.

## Scope and patch order

1. Keep generic SM8350 controller, binding and driver corrections separate
   from the board series.
2. Add only small Duo-specific DTS changes that reference already-upstream
   bindings.
3. Submit panel binding/driver work before its board DTS enablement.
4. Run `dtbs_check` for the board after every DTS series and boot-test each
   increment using the existing USB SSH recovery path.

This leaves the current boot DTS unchanged: no Android downstream property
has been imported.

## Narrow DTS correction

The upstream board DTS labelled PM8350B LDO5 as `vreg_l5b_0p88`, but its
`regulator-name` incorrectly repeated the LDO3 name.  This has been corrected
to `vreg_l5b_0p88`.  It is a board-local naming fix; the rail's voltage and
all existing supply references are unchanged.

## Validation

On 2026-08-14, the rebuilt
`sm8350-microsoft-surface-duo2.dtb` passed `dt-validate` with the complete
`linux-mainline-clean/Documentation/devicetree/bindings` schema directory.
The validator is installed in the project-local `.venv-dtschema` environment.
