# Surface Duo 2 remote firmware plan

## Kernel-side requirements

The board DTS enables four Qualcomm PAS remote processors and requests these
firmware paths:

| Processor | DTS node | Required firmware path |
| --- | --- | --- |
| ADSP | `adsp` | `qcom/sm8350/microsoft/adsp.mbn` |
| CDSP | `cdsp` | `qcom/sm8350/microsoft/cdsp.mbn` |
| modem | `mpss` | `qcom/sm8350/microsoft/mba.mbn`, then `modem.mbn` |
| SLPI | `slpi` | `qcom/sm8350/microsoft/slpi.mbn` |

The Phase 6 kernel profile builds QRTR, Qualcomm Q6v5 PAS, GLINK-SMEM and
PMIC-GLINK into the kernel.  This avoids an unavailable-module failure in the
minimal pmOS rootfs and exposes the transport needed by the USB Type-C and
battery services once modem firmware is running.

## Initial firmware inventory

`Recovery/ota_c1-12-customer_2023.501.541/payload.bin` was inspected without
flashing it. Its delta `modem.img` is not a complete FAT image, so complete
read-only copies of the existing `modem_a` and `dsp_a` partitions were taken
over pmOS SSH into `artifacts/phase6-recovery-2023.501.541/`. The source
partition hashes are recorded alongside them. `pil-squasher` produced the
following local, uncommitted firmware files:

* `adsp.mbn`, `cdsp.mbn`, `modem.mbn`, and `slpi.mbn`
* PAS metadata: `adspr.jsn`, `adspua.jsn`, `cdspr.jsn`, `modemr.jsn`,
  `slpir.jsn`, and `slpius.jsn`
* DSP runtime modules from `dsp_a` for later FastRPC work; the SLPI subset is
  now recovered under `hexagonfs/sdsp/` with `fastrpc_shell_2` and the required
  sysmon/stability skeleton libraries

The stock partitions do not contain a standalone `mba.mbn`. The SM8350 MSS
driver requires it as the first `firmware-name`, so modem bring-up remains
blocked until its source and signing requirements are understood. Do not use
`modem.mbn` as a substitute for MBA.

The first boot with ADSP, CDSP, and SLPI enabled reset back to fastboot before
userspace. Rebuilding the same kernel with all four remoteproc nodes disabled
booted successfully. Keep them gated in the board DTS and enable one processor
per test build, preserving the ESP backup and resetting the A/B boot slot only
when a failed test exhausts its retry counter.

ADSP was then tested alone with a diagnostic kernel that suppresses automatic
remoteproc start. The node registers and remains offline without firmware;
manual start with verified `adsp.mbn`, `adspr.jsn`, and `adspua.jsn` causes an
immediate hardware reset. The exact Android ramoops reservation at
`0xa9000000` was added and the `PSTORE_RAM` backend built in for a repeat
attempt. It registered correctly, but was empty after the reset, so this reset
does not leave a kernel-visible persistent record. Further ADSP progress needs
a hardware/firmware-side trace source (for example a confirmed UART path) or
validated firmware/PAS requirements from an existing working SM8350 mainline
port.

A Phase 11 audit found that the initial extraction missed `slpius.jsn` even
though it exists in the backed-up `modem_a` FAT image and stock Android loads
it alongside `slpir.jsn`. It has now been recovered into both the source and
assembled artifact trees. It describes the SLPI `sensor_pd` protection domain;
the existing `slpir.jsn` describes `root_pd`. Mainline's in-kernel PD mapper
already contains both domains, so this fixes the firmware inventory but does
not by itself prove the earlier SLPI reset is resolved.

That audit also found that the earlier attempt to suppress remoteproc
auto-boot modified `qcom_q6v5_adsp.c`, while SM8350 SLPI is bound by
`qcom_q6v5_pas.c`. The current diagnostic fixes the correct PAS path and keeps
SLPI offline until a deliberate sysfs start. This is why the next test must
first prove an `offline` SLPI node at a normally booted Linux userspace.

## Firmware source and packaging policy

Firmware is proprietary and must not be committed to this project or to
pmaports.  Obtain the recovery image through Microsoft's official Surface
Recovery Image service using this Duo 2's serial number, retain the original
archive and record its SHA-512 digest.  The recovery archive contains a
`payload.bin`; extract its firmware partitions without flashing them.

The future `firmware-microsoft-surface-duo2` pmaports package will use an
auditable source archive or locally supplied blob workflow and install the
files under `/usr/lib/firmware/qcom/sm8350/microsoft/`.  It must include all
loader/metadata files required by each PAS image (for example `mba.mbn` and
the associated `.jsn` files), not just the four top-level `.mbn` files.

## Bring-up order

1. Extract and inventory the official recovery payload; map partition images
   to the four DTS names and supporting metadata.
2. Build/install the firmware package in pmOS.
3. Enable ADSP alone in a test DTB and confirm it reaches `running` through
   `/sys/class/remoteproc/`; repeat for CDSP and SLPI.
4. Confirm PAS authentication in the kernel log, then QRTR and GLINK services.
5. Trigger a controlled stop/start and confirm crash recovery before enabling
   PMIC-GLINK Type-C role switching.
