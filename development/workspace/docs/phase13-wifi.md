# Phase 13 — Wi-Fi

## Status

Core Wi-Fi bring-up and normal networking are working. PCIe trains at Gen3 x1,
the QCA6490 endpoint enumerates as `17cb:1103`, ath11k recognizes it as WCN6855
hw1.1, the stock firmware starts, and `wlan0` performs passive 2.4 and 5 GHz
scans without a firmware crash. WPA2, WPA3-SAE, DHCP, DNS, Internet access,
profile reconnect, reboot autoconnect, and a bounded sustained transfer have
been validated.

6 GHz operation remains untested. Platform deep suspend now resumes, and a
systemd-managed cycle has validated Wi-Fi reconnect through association, DHCP,
DNS, routing, and Internet access.

## Mixed WPA2/WPA3 credential failure

Testing against a conventional router later appeared at first to reproduce the
old DHCP problem, but the station had never associated. In the router's mixed
WPA2/WPA3 mode the AP repeatedly rejected authentication with IEEE 802.11
status 15 (`CHALLENGE_FAIL`), which NetworkManager eventually summarized as
`ssid-not-found`. A temporary open-network profile associated immediately,
proving the ath11k radio and basic authentication path were healthy. Forcing
the saved profile to WPA2/RSN progressed through authentication and association
to the four-way handshake, where wpa_supplicant explicitly reported a PSK
mismatch. Re-entering the router's current password fixed both modes.

With the corrected profile, the device obtained `192.168.76.126/24` from an
ordinary DHCP server and passed routing, DNS, HTTPS, and Internet ping tests.
Restarting NetworkManager reconnected automatically in seven seconds with the
same `00:03:7f:12:20:ca` address and a fresh lease. A subsequent RTC-timed deep
suspend retained the boot and NetworkManager process, reassociated and renewed
DHCP in about five seconds, and again passed DNS, HTTPS, and Internet traffic
with no ath11k/MHI error. Therefore status 15 on a WPA2/WPA3 transition network
should be checked with a WPA2-only diagnostic before investigating DHCP or the
driver; in this instance both messages represented one stale credential.

## Stale-clock DNS failure

A later image appeared associated with Wi-Fi but had no Internet access.
Link, DHCP, the default route, gateway reachability, and raw Internet traffic
were all healthy: both `192.168.1.1` and `1.1.1.1` replied. Direct DNS queries
to the DHCP server also succeeded. `systemd-resolved` was rejecting every
answer with `DNSSEC validation failed: signature-expired` because the device
clock was one month behind.

Bootstrapping the clock from the host and restarting `systemd-resolved` and
`systemd-timesyncd` immediately restored DNS, HTTPS, and NetworkManager's
`connected:full` state. Timesyncd then contacted an NTP server and updated
`/var/lib/systemd/timesync/clock`, so this installed rootfs now retains a sane
lower bound across reboots.

This was not an ath11k or routing failure. A durable cold-boot solution is
still needed: EFI `rtc0` cannot be read, while PMK8350 `rtc1` reads and provides
alarms but rejects `RTC_SET_TIME`. If the saved timesync timestamp becomes too
old, DNSSEC can fail before hostname-based NTP is able to correct the clock.

## Hardware and stock data

The stock Android vendor DT describes `qcom,cnss-qca6490` on PCIe root complex
0. The recovered wiring is:

- PCIe0 PERST: GPIO94, active low
- PCIe0 CLKREQ: GPIO95, `pcie0_clkreqn`
- PCIe0 WAKE: GPIO96, active high
- WLAN enable: GPIO64, active high
- PMU host rails: PM8350 S10/S11/S12, PM8350C S1, and PMR735A S2
- PCIe PHY rails: PM8350 L5 and L6

The factory WLAN MAC is in the Phase 0 `persist.img` backup at
`/wlan/wlan_mac.bin`. It is an Android text record, not an ath11k board file.
Do not overwrite the factory `persist` partition.

## Mainline changes

The Duo 2 DTS now describes the PCIe host and PHY, GPIO94/95/96 pinctrl, the
WCN6855 PMU power sequencer and rails, and the `pci17cb,1103` endpoint.

The decisive PCIe fix is in `drivers/clk/qcom/clk-regmap-phy-mux.c`. The newer
rate-based PHY mux implementation left the GCC PCIe PIPE clock on the 19.2 MHz
reference source even though the PHY output was running at 125 MHz. Restoring
the enable/disable mux-switching implementation from upstream revert
`0aec16a93bac` switches GCC to the PHY source and allows the link to train.
That upstream revert specifically records PCIe breakage on SM8350/Eliza.

The ath11k WCN6851 support series was backported with a new
`ATH11K_HW_WCN6855_HW11` revision. Hardware version 1.0x10 selects the
`WCN6855/hw1.1` firmware directory and 32 MSI vectors. `num_vdevs` remains 3;
the proposed value 4 was reported by the series author to crash this firmware.

Temporary 1 ms LTSSM sampling and raw PHY-register logging used to isolate the
clock fault have been removed from the final source.

## Firmware

The exact firmware was extracted from the backed-up stock modem image:

`artifacts/phase6-recovery-2023.501.541/modem.img`

The FAT image contains `image/amss.bin`, `image/m3.bin`, `image/regdb.bin`, and
`image/bdwlan.elf`. They are installed on the device under
`/usr/lib/firmware/ath11k/WCN6855/hw1.1/`, with `bdwlan.elf` installed as
`board.bin`.

The blobs are proprietary and are not committed to pmaports. A reproducible
stock-firmware extraction/package workflow remains required for a clean
installation.

Because ath11k is built in, it probes before the root filesystem is mounted.
The device package therefore installs `wifi-firmware-initfs` as
`/usr/share/mkinitfs/files/30-surface-duo2-wifi.files`; this places the hw1.1
directory in the initramfs. Without it the early firmware request fails with
`-2`, although a late PCI reprobe after mounting the rootfs succeeds.

## Verified clean boot

The clean-boot test produced:

```text
qcom-pcie 1c00000.pcie: PCIe Gen.3 x1 link up
ath11k_pci 0000:01:00.0: MSI vectors: 32
ath11k_pci 0000:01:00.0: wcn6855 hw1.1
ath11k_pci 0000:01:00.0: chip_id 0x0 chip_family 0xb board_id 0xff soc_id 0x400c0110
ath11k_pci 0000:01:00.0: fw_build_id WLAN.HSP.1.1.c3-00267-QCAHSPSWPL_V1_V2_SILICONZ-1.7786.35
```

`wlan0` appears automatically without a late reprobe. A passive scan completed
with return code 0 and found six BSSes on 2412, 2437, 2462, 5540, and 5785 MHz.
No ath11k firmware crash or WMI/QMI failure occurred.

## Association and traffic validation

NetworkManager associated successfully with a mixed WPA2/WPA3 5 GHz network.
The normal WPA-PSK profile and a temporary SAE-only profile both connected;
the SAE profile was removed afterward. DHCP, the default route, DNS resolution,
and Internet reachability all worked. The link used channel 149 with 80 MHz
802.11ax/HE rates.

An explicit disconnect/reconnect passed, as did saved-profile autoconnect after
a normal reboot. A 64 MiB HTTPS transfer to `/dev/null` completed in 4 seconds,
approximately 128 Mbit/s of payload throughput. A subsequent ten-packet ping
had no loss, and the kernel logged no ath11k firmware crash or WMI/QMI failure.
The network password is not stored in project artifacts or documentation.

## Suspend and reconnect

After the platform suspend fixes, a clean systemd-managed deep-suspend cycle
retained the boot ID and GDM process. NetworkManager resumed, ath11k/WPA
re-associated, DHCP restored the saved profile, DNS resolved, and two Internet
pings completed without loss. Three explicit disconnect/reconnect cycles also
passed before suspend.

Follow-up folded-back testing exposed a network-specific failure that initially
looked like broken resume. The WCN6855 resumed, authenticated, received a
lease, and passed Internet traffic. About 36 seconds later wpa_supplicant roamed
between two BSSes in the same mesh. NetworkManager correctly restarted DHCP,
but the local DHCP server would not renew the lease. The interface still passed
raw traffic immediately when assigned the previous address, including after an
ath11k PCI rebind, proving that the resumed radio and data path were healthy.

The saved profile now uses the permanent hardware MAC instead of a generated
local address. Device package r34 also installs NetworkManager defaults that
disable scan MAC randomization and use `wifi.cloned-mac-address=permanent` for
new profiles. The local server subsequently refused all new DHCP identities,
so its already-issued address was configured statically for the final isolation
test. Another real deep-suspend cycle remained associated and passed Internet
traffic beyond the roam window. DHCP must be returned to `auto` after the local
server's lease state is repaired; no AP-specific BSSID or address is packaged.
The same result was repeated after installing r34 and removing the temporary
NetworkManager override: effective packaged defaults were `scan-rand-mac-address=no`
and `wifi.cloned-mac-address=permanent`.

The current kernel exposes no device in `/sys/class/power_supply`, so Wi-Fi
power consumption cannot be measured internally until Phase 15 battery/power
support exists. External measurement remains an alternative.

Evidence:

- `artifacts/phase13-wifi-pipe-mux-fix-online.txt`
- `artifacts/phase13-wifi-clean-boot-initramfs.txt`
- `artifacts/phase13-wifi-passive-scan-success.txt`
- `artifacts/phase13-wifi-association-validation.txt`

The cleaned Wi-Fi kernel and DTB are deployed to the normal
`pmos-duo2.conf` entry. Kernel build `#14` booted successfully, initialized PCIe
and ath11k, reconnected the saved profile, acquired DHCP, and reached the
Internet. The deployed hashes are:

- kernel: `7cb7a139af6ca71ee940ed20121271f44255d79b6f53902df8fd8b47fb408aaf`
- DTB: `da607c82bf46622d14e28ad7970cf186278f079cd049ce4dbcea1e816cbb41be`

The previous normal payloads are retained as
`/efi/vmlinuz.pre-phase13-wifi-20260819` and
`/efi/sm8350-microsoft-surface-duo2.dtb.pre-phase13-wifi-20260819`. The
diagnostic `pmos-phase13-wifi-stock-order-test.conf` entry also remains
available.

## Remaining work

1. Define a redistributable or user-assisted extraction path for the four stock
   firmware files.
2. Integrate the factory MAC from `persist` without committing a device-unique
   identifier; the stock vendor board/calibration payload is already loaded.
3. Exercise 6 GHz where regulatory conditions and an AP permit it.
4. Measure radio power using the now-available Phase 15 battery telemetry or with external
   equipment, and validate Bluetooth coexistence when Phase 14 is available.
