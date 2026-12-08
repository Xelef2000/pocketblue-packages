# Phase 18 — Audio

## Status

The internal Qualcomm audio path is operational. The ADSP boots, the ALSA
card registers, all three WSA883x SoundWire amplifiers enumerate, stereo
speaker playback completes, and the internal digital microphones produce
real samples through both ALSA and PipeWire. Audio remains functional after a
real deep suspend/resume cycle.

Bluetooth A2DP was physically validated in Phase 14 with a WH-1000XM4. Generic
USB Audio Class support is built into the Phase 18 kernel, but USB-C playback
and capture still require a physical adapter or headset test. Internal speaker
output is physically audible; exact left/right channel mapping remains a UI
integration check.

## Production topology

Microsoft's Android kernel and production DTBO describe this audio hardware:

| Function | Linux path |
| --- | --- |
| DSP | SM8350 ADSP/QDSP6 with the matching Microsoft `adsp.mbn` |
| Playback macro | LPASS WSA macro |
| Speaker bus | Qualcomm SoundWire controller 0 |
| Output devices | Three WSA883x amplifiers: left speaker, right speaker, and receiver |
| Capture macro | LPASS VA macro |
| Microphones | Three direct PDM pairs, exposed as VA DMIC0 through DMIC5 |

The production topology does not use WCD938x for the built-in speakers or
microphones. The upstream implementation deliberately follows the DTBO
topology rather than importing Microsoft's Android ASoC machine driver.

The reference sources used during recovery were the matching
`surfaceduo2/11/2023.501.541` branches of Microsoft's Surface Duo kernel and
audio-kernel repositories, plus the extracted production overlay at
`artifacts/phase0-20260814-0718/extracted/dtbo_a/overlay-9.dts`.

## Kernel and device-tree implementation

The SM8350 DTSI now contains the WSA macro, VA macro, WSA SoundWire controller,
LPASS pin states, and the normal upstream QDSP6 DAI plumbing. The Duo 2 board
DTS adds:

- `MultiMedia1` playback and `MultiMedia2` capture front ends;
- WSA and VA back ends;
- the three WSA883x endpoints, shutdown GPIOs, supplies, port maps, prefixes,
  and DAPM routes;
- the six VA microphone routes, three PDM pin pairs, and microphone bias
  supply;
- a 2.4 MHz normal-recording PDM clock.

The VA macro driver and binding now recognize
`qcom,sm8350-lpass-va-macro`. The SM8350 description uses three clocks and
reads the real hardware revision rather than impersonating an older SoC.

The WSA SoundWire controller reports hardware revision 1.6, but was initially
described as `qcom,soundwire-v1.5.1`. That omitted the clock-gate reset required
by v1.6 hardware and caused command read underflows while all WSA883x slaves
initialized. The controller now uses `qcom,soundwire-v1.6.0` and references an
LPASS audio CSR reset controller at `0x032a9000`; its WSA reset bit is at offset
`0xb0`, matching Microsoft's downstream address `0x032a90b0`. The reset driver
is built in because the development image has no matching external modules.

`CONFIG_SND_USB_AUDIO=y` is asserted in both the arm64 defconfig and
`config/duo2-debug.config`. This is necessary because the development Image is
built separately from the rootfs, so a modular USB audio driver had no matching
module installed on the device.

## Microphone clock diagnosis

At the downstream VA low-power rate of 600 kHz, capture completed but every
sample was digital zero. All physical DMIC data pins also sampled continuously
high. This ruled out PipeWire, UCM, and WAV formatting.

A reversible diagnostic module tested the VA clock mux at physical register
`0x033a0000`. Selecting the other mux source caused a capture I/O error;
restoring the original value restored the zero-filled behavior. Enabling the
TX core clock while retaining 600 kHz also remained silent.

With the normal TX master-clock path and a 2.4 MHz PDM rate, the same capture
immediately produced real microphone data:

- 6 seconds, stereo, 48 kHz, signed 16-bit PCM;
- 1,152,000 payload bytes;
- 844,255 nonzero bytes;
- dynamic waveform with approximately -38 dB RMS and -66 dB noise floor;
- similar but non-identical channels.

The validated recording is
`artifacts/phase18-audio/phase18-2400khz.wav`, SHA-256
`df82b1a9bcd4323bff3004d624fded3a7d4719f0dbab323c39594760023f517f`.
The temporary mux probe and 600 kHz/2.4 MHz comparison payloads are retained
under `artifacts/phase18-audio/`.

This establishes 2.4 MHz as the working normal-recording mode. Reproducing
Android's 600 kHz always-listening/low-power path is future optimization work,
not a normal capture blocker.

## Userspace policy

The device package installs a Duo 2 UCM2 profile under
`Microsoft/SurfaceDuo2`. It creates conservative `Speaker` and `Mic` devices,
routes the QDSP6 mixers, includes the upstream WSA macro/WSA883x and VA macro
enable sequences, and provides a symlink for the exact ALSA card long name.

PipeWire and WirePlumber expose these routes as `Internal speakers` and
`Internal microphones`. Card discovery can lag user-service startup by about
one second after boot or resume; an immediate request can therefore report no
target node even though a retry succeeds.

## Validation

The following tests passed on kernel build `#157`:

1. ADSP firmware booted and the remote processor reached `now up`.
2. The `Microsoft Surface Duo 2` ALSA card registered.
3. Three WSA883x SoundWire slaves bound to the left, right, and receiver
   endpoints.
4. A 10-second 1 kHz stereo speaker test was physically audible at
   conservative gain on build `#160`.
5. Direct ALSA microphone capture produced nonzero PCM at 2.4 MHz.
6. PipeWire microphone capture produced nonzero PCM.
7. A real 12-second deep suspend resumed on boot ID
   `145b4f35-022b-4fce-9c38-7d288a45dd1e` without changing it.
8. The internal microphone produced another 275,164 nonzero bytes in a
   two-second post-resume capture. Speaker playback had already passed the
   same test on the preceding, audio-identical build.
9. Phase 14 physically validated AAC A2DP playback on Bluetooth headphones.

The post-resume PipeWire capture contained 576,000 bytes, of which 400,146
were nonzero.

## Known limitations

- A physical USB-C audio device has not yet been tested.
- Exact left/right channel mapping has not yet been separately identified by
  ear. Keep amplifier gain conservative during bring-up.
- The receiver amplifier enumerates but has no separate UCM route yet.
- SoundWire still logs `din-ports (2) mismatch with controller (3)`. The DT
  follows the production two-input/six-output port description, while the
  hardware capability register reports three inputs; resolve the discrepancy
  before upstream submission. The former command read-underflow and WSA883x
  initialization failures are fixed.
- One playback run logged a WSA SoundWire write-FIFO overflow. Treat repeated
  occurrences as a driver/timing defect even if audio remains audible.
- Bluetooth factory-address provisioning and fresh-boot proprietary firmware
  packaging remain wider porting tasks documented in Phase 14.

## Deployment

The current test loader entry is `pmos-phase18-swr-v16.conf`; older Phase 18
entries remain available as rollback choices. Its speaker-validated build
`#160` payload is:

- Image SHA-256:
  `4f1f17d8c3dc0198c9d53e23be3f13fe5ac9ccc8df3102eedfc718f6beaeb1fe`;
- DTB SHA-256:
  `75d88c748b2d05a33432a8c14599e013a4011071a98a1318b21e24e749923803`;
- initramfs: `/initramfs.phase15-adsp-autoboot`.

The previously validated build `#157` remains at `/vmlinuz.phase18-audio` for
rollback. Build `#160` booted normally, initialized all three WSA883x devices
without SoundWire command errors, and produced physically audible speaker
output.

The accompanying `device-microsoft-surface-duo2-0.1-r4.apk` rebuilt
successfully after correcting the positional order of the Bluetooth and Wi-Fi
initfs checksums. Its SHA-256 is
`d512377135cb9dcdb6cb3493a59b21e62690b93716871bd393e1c834f202a0f9`.
The archive contains the Duo 2 UCM2 configuration and touch-output udev rule.
