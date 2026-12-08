# Phase 7 — GPU bring-up

## Completed kernel bring-up

- Built DRM/MSM, SM8350 GPU clock controller, LLCC, OCMEM, and related DRM
  scheduler dependencies into the kernel.  This resolved the prior deferred
  probe timeout for the GPU SMMU (`3da0000.iommu`).
- Enabled the Adreno 660 node and the MDSS parent.  MDSS is needed as the DRM
  master even though neither unported Duo panel pipeline is enabled.
- Extracted the signed device-specific zap shader read-only from the untouched
  stock `vendor_a` logical partition via temporary TWRP.  The MDT header is
  installed as `qcom/sm8350/microsoft/a660_zap.mbn`, with `b00`, `b01`, and
  `b02` segments alongside it.  See `artifacts/phase7-gpu/vendor-extract/`.
- Added generic A660 GMU and SQE firmware from the pinned linux-firmware
  20260110 source.  A local `/etc/mkinitfs/files/20-duo2-a660.files` puts the
  generic blobs and signed zap set in the early initramfs.

## Verified on hardware

The first successful GPU boot logged:

```
msm_dpu ae01000.display-controller: bound 3d00000.gpu (ops a3xx_ops)
[drm] Initialized msm 1.13.0 for ae01000.display-controller on minor 0
[drm:adreno_request_fw] loaded qcom/a660_sqe.fw from new location
[drm:adreno_request_fw] loaded qcom/a660_gmu.bin from new location
[drm] Loaded GMU firmware v3.1.10
```

`/dev/dri/card0` and `/dev/dri/renderD128` are present after reboot.

## Remaining work

- No Duo display panel is enabled yet, therefore DRM correctly reports no CRTC
  or display modes.
- Mesa/Freedreno and Turnip tests remain.  The console rootfs currently lacks
  DNS, so `drm_info` and Mesa test packages could not be downloaded for an
  actual render submission test.
- Test runtime PM/DVFS and sustained rendering after a Mesa workload can be
  installed or copied to the device.
