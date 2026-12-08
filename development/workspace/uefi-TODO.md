# Surface Duo 2 — Full postmarketOS Port Checklist

## Phase 0 — Preserve Android and establish recovery

* [ ] Record exact Surface Duo 2 model, firmware version, bootloader version, and Android build
* [ ] Unlock the bootloader
* [ ] Confirm `fastboot` and `fastbootd` access
* [ ] Dump the partition table
* [ ] Back up all partitions that can reasonably be backed up
* [ ] Back up `boot`
* [ ] Back up `vendor_boot`
* [ ] Back up `dtbo`
* [ ] Back up `vbmeta`
* [ ] Back up modem-related partitions
* [ ] Back up persist/calibration partitions
* [ ] Save the original Android DTB/DTBO
* [ ] Extract the Android kernel command line
* [ ] Extract downstream device trees with `dtc`
* [ ] Save Android `dmesg`
* [ ] Save regulator/clock/debug information where accessible
* [ ] Save I²C/SPI device enumeration
* [ ] Save DRM/input/IIO enumeration
* [ ] Save audio topology/configuration files
* [ ] Save Qualcomm firmware files
* [ ] Document and test a known-good recovery path to stock Android

---

# Phase 1 — Development environment

* [ ] Build current mainline Linux for ARM64
* [ ] Build the existing `sm8350-microsoft-surface-duo2.dtb`
* [ ] Set up `pmbootstrap`
* [ ] Create a local postmarketOS device package
* [ ] Set up reproducible kernel and U-Boot builds
* [ ] Enable useful kernel debugging options
* [ ] Establish fast boot-image deployment
* [ ] Establish reliable retrieval of logs after failed boots
* [ ] Investigate UART/debug connector availability
* [ ] Keep known-good boot images available

---

# Phase 2 — U-Boot boot.img stage

Use the Android boot partition to start **U-Boot first**, rather than embedding the Linux kernel directly as the primary boot payload.

* [ ] Confirm Android boot-image format expected by the Duo 2 bootloader
* [ ] Determine boot-header version and partition constraints
* [ ] Port or configure U-Boot for SM8350
* [ ] Add `microsoft,surface-duo2` board support where required
* [ ] Make U-Boot boot reliably from the Android `boot` partition
* [ ] Package U-Boot into a valid Android `boot.img`
* [ ] Preserve AVB/bootloader requirements necessary for unlocked boot
* [ ] Verify framebuffer or serial/USB console from U-Boot
* [ ] Verify UFS access from U-Boot
* [ ] Verify USB support from U-Boot if feasible
* [ ] Verify memory map and reserved regions
* [ ] Load DTB from a filesystem or dedicated location
* [ ] Load Linux `Image` independently from U-Boot
* [ ] Load initramfs independently from U-Boot
* [ ] Boot mainline Linux via `booti`
* [ ] Pass a clean kernel command line
* [ ] Verify device-tree fixups do not break reserved memory
* [ ] Add a simple boot menu or fallback mechanism
* [ ] Add serial/USB-visible boot diagnostics
* [ ] Preserve a path to boot a known-good recovery kernel
* [ ] Document how to update kernel/DTB without reflashing U-Boot
* [ ] Investigate distro-style boot using `extlinux.conf`
* [ ] Investigate EFI boot from U-Boot where useful
* [ ] Decide whether U-Boot becomes the permanent pmOS bootloader layer

### Milestone

* [ ] **Qualcomm bootloader → Android boot.img → U-Boot → independently replaceable Linux kernel + DTB + initramfs**

This should become the standard development path before substantial device enablement work.

---

# Phase 3 — Minimal mainline boot

* [ ] Boot current upstream Linux from U-Boot
* [ ] Reach kernel console
* [ ] Reach initramfs
* [ ] Boot postmarketOS userspace
* [ ] Verify all CPU cores
* [ ] Verify PSCI/GIC/timers
* [ ] Verify RPMh
* [ ] Verify SPMI/PMICs
* [ ] Verify clocks/interconnects
* [ ] Verify GPIO/pinctrl
* [ ] Verify reserved memory
* [ ] Verify firmware loading
* [ ] Eliminate serious probe failures and kernel warnings
* [ ] Verify UFS
* [ ] Mount pmOS root filesystem from internal storage
* [ ] Test sustained UFS I/O

---

# Phase 4 — DTS cleanup and upstream foundation

* [ ] Compare upstream Duo 2 DTS with Microsoft downstream DTS
* [ ] Compare with Android DTBO overlays
* [ ] Identify missing regulators/GPIOs/buses
* [ ] Identify downstream-only properties
* [ ] Replace downstream bindings with upstream bindings
* [ ] Validate using `dtbs_check`
* [ ] Separate generic SM8350 fixes from Duo-specific changes
* [ ] Keep Duo-specific patches narrowly scoped

---

# Phase 5 — USB and development connectivity

* [ ] Verify USB gadget mode
* [ ] Verify USB Ethernet
* [ ] Verify SSH over USB
* [ ] Verify charging while USB networking is active
* [ ] Verify USB-C orientation
* [ ] Verify host mode
* [ ] Verify USB storage/input devices
* [ ] Verify hubs
* [ ] Verify role switching
* [ ] Investigate DisplayPort Alt Mode
* [ ] Verify suspend/resume

### Milestone

* [ ] **Mainline Linux boots from U-Boot, mounts internal storage, and is reliably manageable over USB SSH**

---

# Phase 6 — Remote processors and firmware

* [ ] ADSP
* [ ] CDSP
* [ ] modem
* [ ] SLPI where applicable
* [ ] PAS authentication
* [ ] GLINK
* [ ] QRTR
* [ ] firmware packaging
* [ ] remoteproc crash recovery

---

# Phase 7 — GPU

* [ ] Bring up Adreno 660
* [ ] Verify GMU
* [ ] Verify firmware
* [ ] Verify DRM render node
* [ ] Verify Freedreno OpenGL ES
* [ ] Verify Turnip/Vulkan where supported
* [ ] Test sustained GPU load
* [ ] Verify DVFS/runtime PM

### Milestone

* [ ] **Reliable hardware-accelerated Mesa**

---

# Phase 8 — Left display

* [ ] Identify panel
* [ ] Determine DSI topology
* [ ] Recover init sequence
* [ ] Determine regulators/reset GPIOs
* [ ] Determine DSC and refresh-rate requirements
* [ ] Implement/adapt DRM panel driver
* [ ] Get first pixels
* [ ] Native resolution
* [ ] 60 Hz
* [ ] 90 Hz
* [ ] brightness
* [ ] blank/unblank
* [ ] runtime power-down
* [ ] suspend/resume

### Milestone

* [ ] **One panel works as a normal mainline DRM output**

---

# Phase 9 — Right display

* [ ] Bring up second panel
* [ ] Enable second DSI path
* [ ] Expose separate DRM connector
* [ ] Independent enable/disable
* [ ] Independent brightness
* [ ] Correct orientation/layout
* [ ] 60/90 Hz
* [ ] Dual-display GPU stress test
* [ ] Verify real power saving when one OLED is disabled

### Milestone

* [ ] **Two independent accelerated DRM outputs**

---

# Phase 10 — Touchscreens

* [ ] Identify touch interface/controller
* [ ] Bring up left touch
* [ ] Bring up right touch
* [ ] Implement HID-over-SPI support if necessary
* [ ] Correct transforms/orientation
* [ ] Associate each touch device with its output
* [ ] Multitouch
* [ ] edge behavior
* [ ] suspend/resume

### Milestone

* [ ] **Both panels have correctly mapped touch input**

---

# Phase 11 — Hinge and posture sensors

* [ ] Identify hinge sensor
* [ ] Expose hinge angle through IIO
* [ ] Calibrate range
* [ ] Detect closed/book/flat/folded-back/tent states
* [ ] Add hysteresis
* [ ] Keep UI policy out of the kernel

---

# Phase 12 — General sensors

* [ ] Accelerometer
* [ ] Gyroscope
* [ ] Magnetometer
* [ ] Ambient light
* [ ] Proximity
* [ ] Hall sensors
* [ ] `iio-sensor-proxy`
* [ ] automatic rotation

---

# Phase 13 — Wi-Fi

* [ ] Driver
* [ ] Firmware
* [ ] Calibration data
* [ ] 2.4/5/6 GHz as applicable
* [ ] WPA2/WPA3
* [ ] suspend/resume
* [ ] power consumption
* [ ] stable sustained traffic

---

# Phase 14 — Bluetooth

* [ ] Controller bring-up
* [ ] Firmware
* [ ] BLE
* [ ] input devices
* [ ] headphones
* [ ] reconnect after suspend
* [ ] Wi-Fi coexistence

---

# Phase 15 — Battery and charging

* [ ] Battery gauge
* [ ] Voltage/current/temperature
* [ ] Charging detection
* [ ] USB PD
* [ ] Charging limits
* [ ] Thermal limits
* [ ] Low-battery behavior
* [ ] Validate against Android
* [ ] Full charge/discharge tests
* [ ] Measure single-display vs dual-display consumption

---

# Phase 16 — CPU frequency, thermal and power management

* [ ] CPUFreq/OPPs
* [ ] CPU idle
* [ ] thermal sensors/zones
* [ ] throttling
* [ ] runtime PM
* [ ] deep idle
* [ ] suspend
* [ ] wake sources
* [ ] repeated suspend/resume
* [ ] overnight drain

### Milestone

* [ ] **Acceptable mobile-device battery behavior**

---

# Phase 17 — Buttons and haptics

* [ ] Power
* [ ] Volume
* [ ] Haptics
* [ ] Wake behavior
* [ ] Suspend behavior

---

# Phase 18 — Audio

* [ ] ADSP audio
* [ ] Codecs
* [ ] Speaker amps
* [ ] Speakers
* [ ] Microphones
* [ ] USB-C audio
* [ ] Bluetooth audio
* [ ] PipeWire
* [ ] ALSA UCM
* [ ] suspend/resume

### Milestone

* [ ] **Normal desktop/mobile audio**

---

# Phase 19 — Modem and telephony

* [ ] Modem remoteproc
* [ ] QRTR
* [ ] SIM
* [ ] LTE/5G registration
* [ ] Mobile data
* [ ] SMS
* [ ] Calls
* [ ] Call audio
* [ ] Airplane mode
* [ ] Investigate VoLTE/IMS

---

# Phase 20 — Surface Pen

* [ ] Identify protocol
* [ ] Pressure
* [ ] Tilt
* [ ] Buttons
* [ ] Eraser
* [ ] Palm rejection
* [ ] Correct output association

---

# Phase 21 — Cameras

* [ ] Enumerate sensors
* [ ] CAMSS
* [ ] Sensor drivers
* [ ] Actuators
* [ ] Calibration
* [ ] Raw capture
* [ ] libcamera
* [ ] ISP integration
* [ ] Video

Cameras remain non-blocking for an initial high-quality port.

---

# Phase 22 — Fingerprint reader

Treat this as a **major optional project**, not a normal bring-up task.

* [ ] Identify exact fingerprint sensor
* [ ] Identify bus and power/reset requirements
* [ ] Determine whether communication is direct or mediated by trusted firmware
* [ ] Determine whether a TEE/QSEE trusted application is required
* [ ] Locate and understand Android HAL interaction
* [ ] Determine whether enrollment/matching occurs on sensor, AP, or TEE
* [ ] Determine whether protocol is encrypted/authenticated
* [ ] Investigate availability of public documentation
* [ ] Investigate existing Linux/libfprint work for the sensor family
* [ ] Capture Android-side protocol behavior where legally/practically possible
* [ ] Implement kernel transport driver if required
* [ ] Implement userspace/libfprint backend if feasible
* [ ] Handle secure storage/enrollment
* [ ] Integrate with PAM
* [ ] Integrate with Plasma lock screen
* [ ] Evaluate security implications before enabling authentication use

### Milestone

* [ ] **Fingerprint works only if it can be implemented without compromising authentication security**

Failure to complete this phase should **not** prevent the Duo 2 from being considered a complete everyday Linux port.

---

# Phase 23 — postmarketOS packaging

* [ ] Clean device package
* [ ] Mainline kernel package
* [ ] U-Boot package
* [ ] Build Android `boot.img` containing U-Boot
* [ ] Package bootloader configuration
* [ ] Package firmware
* [ ] Display/touch config
* [ ] ALSA UCM
* [ ] Modem config
* [ ] Sensor config
* [ ] Power-management config
* [ ] Clean install
* [ ] Upgrades
* [ ] Submit to postmarketOS

---

# Phase 24 — Generic dual-screen desktop support

* [ ] Treat both OLEDs as separate Wayland outputs
* [ ] Define generic internal output grouping
* [ ] Preserve physical hinge gap
* [ ] Independent panel enable/disable
* [ ] Group-level fullscreen/spanning
* [ ] Generic `move to other output`
* [ ] Prototype in KWin
* [ ] Keep Surface Duo specifics outside compositor core

---

# Phase 25 — Duo posture daemon

`duo-postured`

* [ ] Read hinge angle
* [ ] Read orientation
* [ ] Expose posture through D-Bus
* [ ] `CLOSED`
* [ ] `BOOK`
* [ ] `FLAT`
* [ ] `TENT`
* [ ] `LEFT_ONLY`
* [ ] `RIGHT_ONLY`
* [ ] `FOLDED_BACK`
* [ ] Automatically power unused OLED off
* [ ] Move windows before disabling an output
* [ ] Support manual override
* [ ] Handle boot and resume in arbitrary posture

---

# Phase 26 — Double-tap screen switching

* [ ] Implement only in one-screen/folded-back mode
* [ ] Use a clean gesture source
* [ ] Avoid stealing raw touchscreen events if possible
* [ ] Generic `switch active internal output` action
* [ ] Enable target panel
* [ ] Move workspace
* [ ] Disable previous panel
* [ ] Update touch mapping
* [ ] Debounce
* [ ] Configurable/disableable

---

# Phase 27 — Plasma Mobile integration

* [ ] Boot Plasma Mobile
* [ ] Correct scaling/orientation
* [ ] Two-output operation
  * KWin 6.8 tiled-monitor fork backports the upstream `!1174` DRM tile-group
    support, adds rotation-aware tile viewports and tiled touch input mapping,
    and packages as `kwin-6.8.2-3.fc44.duo2.4`. Source, spec and validation
    checklist: `pocketblue-packages/surface-duo2/kwin/`. The Plasma Mobile task
    switcher also has an Android-style two-app split that follows rotation
    (left/right in landscape, top/bottom in portrait) without convergence
    mode. Opening another app from recents or a fresh launch replaces the
    focused split half, the peer is unminimized, and exiting split restores
    both apps full-screen. duo2.4 fixes the combined pen's 180
    degree inversion in portrait; hardware-validated 2026-12-03/04.
* [ ] Dynamic panel enable/disable
* [ ] Posture daemon integration
* [ ] App spanning
* [ ] Active-screen switching
* [ ] Book mode
* [ ] Flat mode
* [ ] Single-screen mode
* [ ] External display behavior
* [ ] Upstream generic KWin pieces

---

# Phase 28 — Phosh integration

* [ ] Boot Phosh
* [ ] Correct scaling/orientation
* [ ] Dual outputs
* [ ] Dynamic output switching
* [ ] Posture daemon integration
* [ ] Document limitations

---

# Phase 29 — External display / desktop mode

* [ ] DisplayPort Alt Mode
* [ ] Hotplug
* [ ] External audio
* [ ] Keyboard/mouse dock
* [ ] Charging while docked
* [ ] Desktop layout
* [ ] Suspend/resume while docked

---

# Phase 30 — Daily-driver reliability

* [ ] Suspend in all postures
* [ ] Resume in all postures
* [ ] Wi-Fi reconnect
* [ ] Bluetooth reconnect
* [ ] Modem reconnect
* [ ] Touch/display/GPU/audio survive resume
* [ ] 100+ suspend cycles
* [ ] Measure suspended drain

---

# Phase 31 — Thermal/endurance testing

* [ ] CPU stress
* [ ] GPU stress
* [ ] CPU+GPU
* [ ] Dual 90-Hz displays
* [ ] Wi-Fi
* [ ] Cellular
* [ ] Charging under load
* [ ] Multi-hour daily-use tests

---

# Phase 32 — Upstreaming

## U-Boot

* [ ] Submit generic SM8350 support improvements
* [ ] Submit Surface Duo 2 board support
* [ ] Add documentation for Android `boot.img` deployment
* [ ] Avoid carrying downstream-only boot hacks

## Linux

* [ ] DTS improvements
* [ ] Panel drivers
* [ ] Touch
* [ ] Hinge sensor
* [ ] Audio
* [ ] Battery/charger
* [ ] Generic SM8350 fixes

## postmarketOS

* [ ] U-Boot package
* [ ] Device package
* [ ] Firmware packaging
* [ ] Installer/recovery docs
* [ ] Hardware matrix

## KDE / Phosh

* [ ] Upstream only generic dual-screen/multi-output improvements
* [ ] Keep posture and Duo gesture policy external

---

# Recommended development order

1. **Recovery and stock backups**
2. **U-Boot in Android `boot.img`**
3. **U-Boot loads replaceable kernel + DTB + initramfs**
4. **Mainline boot + UFS**
5. **USB SSH**
6. **DTS cleanup**
7. **GPU**
8. **One display**
9. **One touchscreen**
10. **Second display**
11. **Second touchscreen**
12. **Hinge sensor**
13. **Wi-Fi**
14. **Battery/charging**
15. **Thermals + CPU power management**
16. **Suspend**
17. **Audio**
18. **Bluetooth**
19. **Plasma Mobile**
20. **Posture daemon**
21. **One-screen mode**
22. **Dual-screen app spanning**
23. **Modem**
24. **Surface Pen**
25. **Cameras**
26. **Fingerprint reader**
27. **External-display polish**
28. **Upstreaming and long-term maintenance**

# Definition of a complete everyday port

* [ ] U-Boot-based boot flow
* [ ] Mainline kernel
* [ ] Internal storage
* [ ] USB
* [ ] GPU
* [ ] Both displays
* [ ] Both touchscreens
* [ ] Wi-Fi
* [ ] Bluetooth
* [ ] Battery/charging
* [ ] Buttons
* [ ] Sensors
* [ ] Hinge sensing
* [ ] Audio
* [ ] Suspend/resume
* [ ] Plasma Mobile
* [ ] Reliable one-screen mode
* [ ] Reliable two-screen mode
* [ ] Reliable app spanning

**Fingerprint and cameras are explicitly not required to reach this milestone.**

