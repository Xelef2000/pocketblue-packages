# Phase 14 — Bluetooth

## Status

The QCA6490/WCN6855 Bluetooth controller now starts automatically on a cold
boot of the normal `pmos-duo2.conf` entry.  UART HCI, controller firmware,
BR/EDR, BLE discovery, BlueZ startup, and simultaneous Wi-Fi traffic are
working.

Pairing and reconnecting a physical BLE keyboard, including its integrated
touchpad, is validated.  Headphone pairing and AAC A2DP playback are also
validated with a WH-1000XM4.  The headphones also reconnect automatically
after deep suspend and resume, with post-resume A2DP playback physically
confirmed.

## Hardware and stock data

Bluetooth is the UART half of the same QCA6490/WCN6855 module used for Wi-Fi.
The recovered stock wiring is:

- QUP serial engine 13 at `0x00a94000`
- UART CTS/RX on GPIO0/GPIO2
- UART RTS/TX on GPIO1/GPIO3
- BT enable on GPIO65, active high
- WLAN enable on GPIO64, active high
- shared clock-status signal on GPIO153

The controller and Wi-Fi endpoint use the common `qcom,wcn6855-pmu` power
sequencer.  This coordinates their shared rails while controlling the BT and
WLAN enable lines independently.

## Mainline changes

`sm8350.dtsi` now describes `uart13` as a Qualcomm GENI UART with the stock
four-wire pin configuration.  The Duo 2 DTS enables it and adds a
`qcom,wcn6855-bt` serdev child at 3.2 Mbit/s with the WCN PMU regulator outputs.

Bluetooth core, LE, HIDP, HCI UART, the Qualcomm HCI protocol, and UHID are
built in.  This is required because the current rootfs does not install the
external modules from the separately built development kernel.  UHID is also
required for BlueZ's input-hog profile to expose BLE HID devices through
`/dev/uhid`.

These selections and their built-in ECDH crypto dependencies are asserted by
`config/duo2-debug.config`.  Setting them only in the arm64 defconfig was
insufficient: Kconfig could resolve Bluetooth and its transport back to
modules.  A complete comparison against `/proc/config.gz` from the known-good
kernel verified that the input-test configuration differs only by
`CONFIG_UHID=y`.

The WCN6855 binding schema check and the kernel/DTB build both pass.

## Firmware

The exact Microsoft Bluetooth firmware was extracted from the backed-up stock
partition:

`artifacts/phase0-20260814-0718/partition-backups/bluetooth_a.img`

Both A/B images contain identical files.  The required generation-10 files
are `image/hpbtfw10.tlv` and `image/hpnv10.bin`; the partition also contains
board-ID-specific `hpnv10.bXX` variants.  This controller reported no specific
board ID and selected the generic NVM.

The files are proprietary and are not added to pmaports.  They are installed
locally under `/usr/lib/firmware/qca/`.  Compatibility aliases
`wcnhpbtfw10.tlv` and `wcnhpnv10.bin` point to the stock names expected by the
newer upstream naming convention.

Because the UART driver is built in, firmware must be in the initramfs.  The
device package now installs `bluetooth-firmware-initfs` as
`30-surface-duo2-bluetooth.files`.  A clean firmware-package or user-assisted
extraction workflow is still needed for reproducible fresh installations;
`linux-firmware-qca` currently contains generation 21, not these Microsoft
generation-10 blobs.

## Validation

On cold boot the controller reported:

```text
Bluetooth: hci0: QCA Product ID   :0x00000013
Bluetooth: hci0: QCA SOC Version  :0x400c0110
Bluetooth: hci0: QCA ROM Version  :0x00000100
Bluetooth: hci0: QCA Patch Version:0x00001017
Bluetooth: hci0: QCA Downloading qca/wcnhpbtfw10.tlv
Bluetooth: hci0: QCA Downloading qca/wcnhpnv10.bin
Bluetooth: hci0: QCA FW build version: BTFM.HSP.1.0.0-00941-QCAHSPROMZ-1.7786.2
Bluetooth: hci0: QCA setup on UART is completed
```

BlueZ 5.87 is enabled and active.  The controller advertises BR/EDR, LE,
advertising, secure connections, privacy, central/peripheral roles, and HIDP
support.  A 12-second discovery returned 48 reports, including LE public,
LE random, and BR/EDR devices.

During discovery, Wi-Fi remained associated and 20/20 Internet pings
completed with zero loss.  No ath11k firmware crash or HCI transport failure
occurred.  A further reboot into the promoted normal entry brought up both
BlueZ and Wi-Fi automatically.

An A1915 BLE keyboard was paired, bonded, trusted, disconnected, and
reconnected.  With `CONFIG_UHID=y`, BlueZ created three Linux input devices:
keyboard, consumer control, and touchpad.  The keyboard was then used to enter
credentials and complete a login on the Linux console, validating the full
controller, GATT HID, UHID, evdev, and console-input path.  The device address
is intentionally omitted.

A WH-1000XM4 was discovered over BR/EDR and exposed A2DP, AVRCP, HFP, and HSP
services.  The initial profile connection failed with `Protocol not available`
because the console rootfs had PipeWire and WirePlumber but lacked their BlueZ
SPA plugin and active user services.  Installing `pipewire-spa-bluez`,
`pipewire-systemd`, `pipewire-pulse`, `pipewire-pulse-systemd`, and
`wireplumber-systemd`, then enabling the PipeWire sockets and WirePlumber,
created an AAC A2DP sink.  A generated stereo test tone played through that
sink and was audibly confirmed on the headphones.  Test-only `pipewire-tools`
and `sox` were installed to generate and play the tone; they are not runtime
requirements.  Headphone and controller addresses are omitted.

A later clean suspend/resume validation used systemd's normal suspend path
with an RTC wake 30 seconds later.  SSH disappeared while the device slept and
returned on the same boot.  BlueZ logged a controller resume, automatically
reconnected the trusted WH-1000XM4, and recreated the PulseAudio A2DP sink.
An eight-second 880 Hz tone played through that sink and was physically heard,
validating controller, BlueZ, audio-policy, and headphone reconnect together.

BlueZ still reports `Protocol not supported (93)` when it tries to create an
RFCOMM socket for the Hands-Free profile, and reports that the kernel lacks
BNEP support.  These do not affect A2DP playback, but kernel support for
Kernel package r35 enables modular RFCOMM/RFCOMM TTY and BNEP, including the
BNEP multicast and protocol filters.  After a clean reboot both modules were
autoloaded by BlueZ (`rfcomm` with four users and `bnep` with two), and the
previous `Protocol not supported` and `kernel lacks bnep-protocol support`
messages were absent.  BlueZ also exported `org.bluez.NetworkServer1` with
working `Register`/`Unregister` methods on `/org/bluez/hci0`.  This establishes
the kernel and daemon prerequisites; HFP/HSP routing and Bluetooth PAN still
need end-to-end functional tests with a peer.

The public controller address is intentionally omitted from project evidence.
The factory record was identified as the 9-byte
`/bluetooth/.bt_nv.bin` file on the stock `persist` partition: a three-byte
header followed by six address bytes.  The stock Qualcomm NVM has a zeroed
BD_ADDR tag, so Android's proprietary `btnvtool` is expected to combine these
two sources during controller setup.

Mainline currently downloads the zeroed NVM and the controller consequently
uses a generated address.  Controlled tests established that:

- Qualcomm's `0xfc14` set-address command returns success.
- The address can be inserted into the in-memory NVM tag and is visible before
  Bluetooth core's normal HCI Reset.
- WCN6855 loses that setup across the Reset; post-init attempts did not produce
  a stable public address.
- Skipping the open-time Reset prevented the platform test entry from reaching
  userspace, so that approach was reverted.

The stock `persist` partition was mounted read-only throughout.  No unique
address is stored in this repository or its evidence files.  Address
provisioning remains an upstreaming task but does not block discovery or
pairing tests.

## Deployment

The tested payload is deployed to the normal `pmos-duo2.conf` entry:

- kernel: `98d87f4b0fdbc0884b95559636511ec34979c7511d48e23cd415f424ab569208`
- initramfs: `68e4eff05fc9c1f25f7edbc1cdff0d38cef66ccc28e5e9e22958c9b9f352c243`
- DTB: `2a52dbee128371a407110bb932cad2461920b5fb227eba45f4ff3821a70120de`

The previous normal payloads are retained as the corresponding
`*.pre-phase14-bluetooth-20260819` files on the EFI partition.  The separate
`pmos-phase14-bluetooth-test.conf` entry is also retained.

The isolated input-device validation used kernel
`f9e3ada72b7905bb76de70b777493586fcf0fb5c9a2312f7d477acd8d900a562`
with the existing test-entry DTB and initramfs.  The loader default was
restored to `pmos-duo2.conf` immediately after the successful boot.

## Remaining work

1. Validate AVRCP media controls, HFP/HSP microphone routing, and Bluetooth
   PAN now that kernel r35 provides RFCOMM/RFCOMM TTY and BNEP.
2. Implement stable factory-address provisioning from the read-only `persist`
   record without committing a device-unique identifier.  The current blocker
   is WCN6855 losing both the NVM-injected and vendor-command address across
   Bluetooth core's HCI Reset.
3. Define a reproducible proprietary-firmware extraction/package workflow.
4. Validate reconnect with the BLE keyboard and other device classes; A2DP
   headphone reconnect after deep suspend is complete.

## Pocketblue live recovery, November 12

Boot4ff2d79a on the Plasma-capable image. Kernel completed WCN6855 firmware
setup, rfkill unblocked, but BlueZ exposed no adapter. Management configuration
reported missing public-address. Mounted stock persist read-only with noload,
validated9-byte bluetooth/.bt_nv.bin record (header010106), and supplied its
six-byte address to btmgmt index0 public-addr on-device. Raw record and address
were not saved or printed. Persist was unmounted; no partition writes.

Provision command succeeded. Controller became configured, powered and visible
to BlueZ.12-second scan succeeded and saw16 unique peer addresses. The scan
client exited; a separate scan-off returned1 (verify Discovering property).
No pairing attempted. Awaiting user-selected peer name/model. Runtime-only:
boot/rebind address provisioning and suspend/reconnect remain to implement and
validate. Historical pmOS reset/address issues mean this live success alone
must not be described as stable factory-address provisioning across boots.

Sleep comparison: previously armed unplugged test never passed the unplug
wait, expired without suspend or an RTC alarm. No new unplugged result.

User paired Fairbuds XL after the session recovered without intervention.
BlueZ confirms paired/bonded/trusted/connected; PipeWire exposes Fairbuds XL
as the default sink. Short low-amplitude playback test started; audible
confirmation pending. No re-pairing or service restart was required.

User confirmed hearing the Fairbuds XL test tone. Pairing, connection,
default output selection and audible playback pass. Stereo channels were
not tested separately. Automatic boot address provisioning and paired
headphone reconnection after sleep remain pending.

November13 reconnect check: after user turned on Fairbuds XL, they were
already connected before any agent connect command. AAC A2DP sink available;
three-second low-amplitude test tone playback command succeeded. Audible
confirmation pending. This validates automatic connection after headphone
power-on on a resumed Duo, not continuity through suspend. Address provisioning
at boot remains unimplemented. Evidence: artifacts/bluetooth-20261113/.

User confirmed the November13 reconnect tone was audible. Ready for
connected-headphone suspend trial;60-second RTC cycle armed12:25 UTC,
Fairbuds confirmed connected and Bluetooth powered before request.
Evidence directory: artifacts/bluetooth-20261113/connected-sleep/.

Connected Fairbuds trial November13: kernel deep entry12:25:08, exit12:25:10
with ADSP client3 signal0, before12:26:07 RTC alarm. Connected before and
after, AAC sink available without agent reconnect command; post-wake tone
command passed. Audible/touch confirmation pending. This is a short recovery
check, not a60-second or long-sleep Bluetooth pass. Alarm cleared, recorder
finished, all observed services active; no configuration changes.

User heard connected-sleep post-wake tone; Bluetooth short-cycle audio
recovery passes. User also reports touch delayed/frozen; overall wake test
fails physical responsiveness. Accessibility-only recovery diagnostic pending.
