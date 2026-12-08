# Duo 2 hardware gap audit — November 30, 2026

This is a read-only source and runtime inventory, not proof that an absent node
is impossible to support. Current phone: kernel `7.2.0-rc7-duo2-pb3`. The
captured config enables `VIDEO_QCOM_CAMSS`, `NFC`, `NFC_NCI`, `NFC_NXP_NCI`
and `GNSS` as modules. During the inventory no `/dev/video*`, `/dev/media*`,
`/dev/nfc*`, or `/dev/gnss*` node was present; `/dev/dri/card0` was present.
A missing device node is not sufficient by itself to establish whether a
peripheral is absent, unsupported or exposed through another interface.

The recovered stock `overlay-3.dts` is a Qualcomm board overlay, not a binding
to copy into mainline:

| Stock reference | Finding | Next evidence needed |
| --- | --- | --- |
| `qcom,sn-nci`, I2C address `0x28` | Stock NFC node with vendor IRQ, VEN, firmware and clock-request GPIOs and supplies. The local kernel has NCI drivers, but no direct matching `qcom,sn-nci` driver string was found. | Identify the actual controller and upstream binding/driver compatibility; validate electrical polarity and firmware before adding a node. |
| `fpc,fpc1020` | Stock fingerprint node with reset GPIO 9 and interrupt GPIO 27 in this overlay. | Verify selected board overlay, sensor/transport and secure-world dependency; identify supported driver and authentication integration. Do not assume biometric security from a responding device. |
| `ams,tof8801`, address `0x41` | Stock time-of-flight node with CCI master, enable GPIO 97, IRQ GPIO 116 and supplies. | Verify board selection, bus ownership, exact sensor and mainline driver/binding before enabling power or probing. |
| `qcom,cam-sensor0/2/4/5` | Stock camera configuration uses generic Qualcomm sensor nodes; the node labels alone do not identify physical sensor models. | Recover sensor identities and topology from stock camera metadata, map CCI, CSI PHY, regulators and clocks, then evaluate CAMSS/libcamera support. |
| GNSS | Kernel GNSS framework is modular, but the inventory did not establish the Duo's actual GNSS transport or userspace. | Identify the stock transport and implementation; distinguish modem-assisted location from a standalone GNSS device. |

Evidence sources are `artifacts/phase0-20260814-0718/extracted/dtbo_a/overlay-3.dts`,
the reconstructed kernel source in `artifacts/pocketblue-kernel-candidate`, and
the sanitized live inventory in
`artifacts/duo2-offline-work-20261130/live-hardware-inventory.log`. Different
stock overlays may target different board revisions; placeholders in decompiled
DTBOs require fixup resolution. Never toggle these GPIOs or copy downstream
bindings based solely on this table. Physical validation will be necessary.
