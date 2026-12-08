# Phase 19 — Modem and telephony

## Initial state

Kernel build `#160` has QRTR built in and working for the ADSP, SLPI, WLAN,
and sensor DSP. The MPSS node was disabled by a stale board-DTS comment that
claimed a separate MBA firmware stage was missing. SM8350 MPSS actually uses
Qualcomm PAS, and the matching signed Microsoft `modem.mbn` was already
extracted and deployed during Phase 6.

The first Phase 19 test enables the MPSS PAS node but retains the upstream
manual-start policy. This registers a stopped remoteproc without booting the
modem until its state file is explicitly changed to `start` over SSH. The
known-good Phase 18 boot entry remains available as rollback.

Initial registration test payload:

- Image build `#160`, SHA-256
  `4f1f17d8c3dc0198c9d53e23be3f13fe5ac9ccc8df3102eedfc718f6beaeb1fe`;
- Phase 19 DTB SHA-256
  `11a2597974094edb05693e6a7877fe9308f6f2536428d3d68b5efe8f538ba9e2`;
- firmware `/lib/firmware/qcom/sm8350/microsoft/modem.mbn`, 81,014,932 bytes.

The initial manual start authenticated successfully and MPSS reached
`running`, while USB and Wi-Fi remained available. Only subsystem-control and
service-registry QRTR endpoints appeared because the rootfs lacked `rmtfs`,
`pd-mapper`, and ModemManager integration. In addition, RMTFS memory, IPA,
and RMNET were configured as external modules even though the development
deployment does not install matching modules.

Build `#161` makes these kernel components built-in. Its Image SHA-256 is
`6e533c3e157d2efcacf1e28ada8bab91042d675be29a52f89444248564551117`.

With `rmtfs`, `pd-mapper`, ModemManager, and the stock signed IPA firmware
installed, the modem publishes its full QMI service set. IPA binds, receives
the MPSS start/running notifications, and creates `rmnet_ipa0`. ModemManager
then creates a `qcom-soc` modem using `qrtr0` and `rmnet_ipa0`, identifies LTE
and 5G NR capability, and detects the physical SIM and active slot. Entering
the physical SIM PIN through ModemManager succeeds; the SIM returns to its
locked state after a cold MPSS boot, as expected.

The IPA firmware bundle must be present during early built-in-driver probing.
The device package therefore installs an mkinitfs file list covering
`ipa_fws.mdt` and segments `b00` through `b04`; packaging the proprietary
payload itself remains part of the device firmware package.

## IPA HWP initialization blocker

The first complete cold-start test exposed the actual radio blocker. With IPA
bound before MPSS, modem firmware repeatedly asserted at
`ipa_hwp_init.c:420` because it did not receive an indication from the IPA
hardware processor. When IPA was bound late, MPSS appeared stable and QMI was
partially usable, but DMS remained `offline` and rejected `online` with
`DeviceNotReady`; this was only a symptom of the incomplete IPA startup.

Microsoft's production Android DT authenticates `ipa_fws` from the dedicated
40 KiB `pil_ipa_gsi` reservation at `0x8b510000`. The initial mainline board
DTS instead referenced the adjacent 64 KiB `pil_ipa_fw` reservation at
`0x8b500000`. Changing `&ipa` to use `memory-region = <&pil_ipa_gsi_mem>`
fixes the firmware placement. On the corrected cold boot:

- IPA initializes and reports setup complete during early boot;
- MPSS remains running with no `ipa_hwp_init` fatal error or recovery loop;
- both IPA QMI endpoints appear (service 49, instances 1 and 2);
- `rmnet_ipa0` is created; and
- ModemManager creates the Qualcomm SoC modem normally.

Validated Phase 19 IPA-memory test payload:

- Image build `#161`, SHA-256
  `6e533c3e157d2efcacf1e28ada8bab91042d675be29a52f89444248564551117`;
- DTB SHA-256
  `96a2761b9324f5fd1c5b02e6d17d926b2a86aae153020a9a9193c89e573c7cc8`;
- initramfs SHA-256
  `a643edc8455414f7a0cc94012c4d2448af422fe4af821f78642571ca069c1c1c`.

The current entry is `pmos-phase19-ipa-gsi-memory.conf`; the previous
`pmos-phase19-modem-manual.conf` entry remains available as rollback.

## Runtime modem configuration over TFTP

After fixing IPA startup, MPSS remained `offline` and DMS rejected the
transition to `online` with QMI error 52 (`DeviceNotReady`). The modem itself,
IPA, RMNET, RMTFS, the SIM, and the QMI services were all healthy. The
`tqftpserv` journal exposed the missing part: MPSS requested files below
`/readonly/firmware/image/modem_pr/`, but the board firmware directory only
contained the executable firmware segments. Requests for the regional modem
payload and both hardware/software MCFG signatures failed with `ENOENT`.

The complete `image/modem_pr` tree was extracted without modification from
the backed-up stock FAT image
`artifacts/phase6-recovery-2023.501.541/modem.img`. It contains 201 files
(about 44 MiB) and is retained at
`artifacts/phase19-stock-modem-runtime/modem_pr`. On the device it belongs at
`/usr/lib/firmware/qcom/sm8350/microsoft/modem_pr`; `tqftpserv` derives that
board-specific path from the MPSS `firmware-name` property.

A corrected cold boot confirms that MPSS now successfully:

- reads `modem_pr/so/707_0_0.mbn`;
- exchanges its writable `mcfg.tmp` state through `tqftpserv`; and
- reads `modem_pr/mcfg/configs/mcfg_hw/mbn_hw.dig`.

Only the optional writable `ota_firewall/ruleset` request still returns
`ENOENT`. The previous missing `modem_pr` errors are gone. The next manual
boundary is entering the physical SIM PIN after a cold MPSS boot. With PIN1
verified, ModemManager successfully changes DMS from `offline` to `online`.
The modem then registers on the home network, attaches packet service, and
reports concurrent LTE and 5G NR access with stable signal quality. This
confirms that the former QMI `DeviceNotReady` failure was caused by the absent
runtime configuration rather than the SIM, RF hardware, or ModemManager.

A proper device-firmware package must install this runtime tree in addition
to the signed remoteproc and IPA images.

## Mobile data

With the modem registered, a ModemManager bearer using APN `internet` and
IPv4/IPv6 preference connected on the first attempt. The network returned a
static IPv4 configuration and exposed it on multiplexed RMNET interface
`qmapmux0.0`. ModemManager does not configure that link itself. Assigning the
negotiated address and adding a single-host route through the negotiated
gateway produced five successful ICMP replies with zero packet loss. RX and
TX counters increased on `qmapmux0.0`, confirming that traffic traversed the
cellular path rather than Wi-Fi or USB.

Normal integration still needs a network-management hook that applies the
bearer's address, gateway, DNS, and MTU to the dynamic QMAP interface. The
validation intentionally installed no cellular default route, preserving the
development SSH paths.

## Suspend and reconnect

The first resume inspection found the modem transport and ModemManager intact,
but synchronization stopped at the expected manual boundary because the SIM
had not been PIN-unlocked since the cold MPSS boot. After the user unlocked it,
the modem reached full power, registered on the home network with concurrent
LTE and 5G NR, attached packet service, and connected the `internet` bearer.

A clean systemd-managed deep suspend with an RTC wake then retained both the
boot ID and ModemManager PID. ModemManager's quick-suspend/resume path restored
home registration and packet attachment without another PIN request, recreated
bearer 1 and `qmapmux0.0`, and reapplied the static IPv4 address, routes, and
DNS configuration. Five pings to `1.1.1.1` bound explicitly to `qmapmux0.0`
returned with zero loss, with matching RX/TX counter growth. This validates
the modem, QMI, IPA/RMNET, registration, bearer, NetworkManager, and live data
path across suspend.

## SMS

An inbound SMS sent from another handset appeared in ModemManager after about
20 seconds as a received `deliver` PDU. Throughout the test the modem remained
registered on the home network and the cellular bearer remained connected.
This validates the modem, WMS QMI service, network subscription, and
ModemManager receive path. The message sender and contents are intentionally
not recorded in the project artifacts.

ModemManager also exposes its voice interface and reports that operation is
not limited to emergency calls. Incoming-call signalling could not be tested:
the installed IoT SIM subscription cannot receive voice calls. Calls and call
audio are therefore deferred without treating the lack of an incoming call as
a port failure.

## Airplane mode

ModemManager service disable alone detaches packet service but deliberately
leaves DMS `online`, so it is not a true airplane-mode test. After disabling
the modem, `--set-power-state-low` changes both ModemManager's reported power
state and raw DMS operating mode to `low-power`; registration disappears and
packet service detaches. Restoring full power and enabling the modem returns
DMS to `online` and automatically restores home-network LTE/5G registration
and packet attachment. No MPSS restart or SIM PIN re-entry is required.

## IMS / VoLTE

The modem publishes the IMS application, IMS settings, and IMS private QMI
services. After binding the primary subscription, the IMS settings service
reports voice, SMS, USSD, and UE-to-TAS enabled; video telephony and Wi-Fi
calling are disabled. The IMS application service reports `not-registered`
over WWAN. Because the installed IoT subscription cannot receive voice calls,
this result does not distinguish carrier/subscription policy from missing
Linux IMS userspace. Full VoLTE registration and call validation are deferred
until a voice-capable SIM is available.
