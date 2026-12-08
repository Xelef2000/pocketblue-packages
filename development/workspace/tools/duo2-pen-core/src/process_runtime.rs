//! Concrete signal-stage bindings for the processing coordinator. Calibration is
//! selected by the caller for the current vendor/mode; signal inputs are decoded
//! from the owned report snapshot, never from its opaque address tokens.
use crate::{
    analog_zero, beacon_flow, blackprint, legacy, magnitude_flow, power_assembly, pressure_flow,
    process_flow::{self, Buffers, Stage},
    process_state, signal,
    snapshot::*,
    stage_io,
};
pub struct Setup {
    pub config: [u8; 0x70],
    pub enabled: [u8; 2],
    pub tables: [Vec<u8>; 2],
    pub counts: [usize; 2],
    pub regions: [Vec<u8>; 2],
    pub source_token: u64,
    pub object_token: u64,
    pub region: u8,
    pub contact: [u8; 13],
    pub hover_thresholds: [u32; 2],
    pub power_coefficients: [[[f32; 2]; 2]; 3],
    pub magnitude_modes: [u8; 8],
    pub border_defaults: [u8; 8],
    pub legacy_threshold: u32,
    pub legacy_mappings: [u8; 2],
}
pub struct Scratch {
    pub position: [u8; 40],
    pub ink: [u8; 0x1000],
    pub beacon: [u8; 0x850],
    pub pressure: [u8; 0x530],
    pub analog: [u8; 0x560],
}
impl Default for Scratch {
    fn default() -> Self {
        Self {
            position: [0; 40],
            ink: [0; 0x1000],
            beacon: [0; 0x850],
            pressure: [0; 0x530],
            analog: [0; 0x560],
        }
    }
}
pub struct NativeCalibration<'a> {
    pub memory: &'a crate::calibration_memory::Memory,
    pub analog_output_token: u64,
}
pub struct Runtime<'a, 'c> {
    pub calibration: Option<NativeCalibration<'a>>,
    pub setup: &'a Setup,
    pub position: crate::calibration_position::Binding<'a, 'c>,
    pub magnitude: Option<&'a magnitude_flow::Calibration>,
    pub pressure: Option<&'a pressure_flow::Config>,
    pub analog: Option<&'a analog_zero::FlowConfig<'c>>,
    pub analog_history: &'a mut analog_zero::History,
    pub blackprint: &'a mut blackprint::BlackPrint,
    pub beacon: Option<beacon_flow::Input<'a>>,
    pub database: &'a mut [u8],
    pub scratch: &'a mut Scratch,
}
fn source(b: &Buffers) -> &[u8; 0x1348] {
    b.source[..0x1348].try_into().unwrap()
}
impl Runtime<'_, '_> {
    fn legacy(&mut self, b: &mut Buffers) -> Result<(), String> {
        let mut out = [0; 16];
        if !(2..=4).contains(&u32at(&b.state, 0x68)) {
            let mut stage = legacy::Legacy {
                data: b.state[0xe18..0xe4c].try_into().unwrap(),
            };
            let mode = b.source[0xb8];
            let base = if mode == 1 { 0x558 } else { 0x858 };
            let magnitudes = std::array::from_fn(|i| u32at(&b.source, base + 4 + i * 0x30));
            let signals = [
                u16at(&b.state, 0x2c) as i16,
                u16at(&b.state, 0x2e) as i16,
                u16at(&b.source, base + 0x10) as i16,
                u16at(&b.source, base + 0x22) as i16,
            ];
            let result = stage.update(
                &mut out,
                mode,
                magnitudes,
                signals,
                self.setup.legacy_threshold,
                self.setup.legacy_mappings,
            );
            b.state[0xe18..0xe4c].copy_from_slice(&stage.data);
            result?;
        }
        for (dst, src, n) in [(0xb8, 4, 4), (0xdc, 8, 2), (0x1c, 0, 4), (0x174, 12, 4)] {
            b.output[dst..dst + n].copy_from_slice(&out[src..src + n]);
        }
        Ok(())
    }
    fn magnitudes(&mut self, b: &mut Buffers) -> Result<(), String> {
        b.magnitude_input[0x60] = b.state[0xc4];
        process_state::magnitudes(
            (&b.source[..0x12e9]).try_into().unwrap(),
            (&b.output[..0x1c]).try_into().unwrap(),
            &mut b.magnitude_input,
            self.setup.source_token,
            &self.setup.magnitude_modes,
        )?;
        let input = magnitude_flow::Input {
            source: b.magnitude_input,
            raw: b.source[0x558..0xb58].try_into().unwrap(),
            flags: std::array::from_fn(|a| {
                std::array::from_fn(|i| b.source[0x308 + a * 0x128 + i] != 0)
            }),
            bounds: std::array::from_fn(|a| b.source[7 + a * 2..9 + a * 2].try_into().unwrap()),
            noise: std::array::from_fn(|a| {
                std::array::from_fn(|i| u16at(&b.source, 0x3c + a * 0x20 + i * 2))
            }),
            powers: std::array::from_fn(|a| {
                std::array::from_fn(|i| u32at(&b.source, 0xb58 + a * 0x40 + i * 4))
            }),
            jnr: b.source[0x7c..0xbc].try_into().unwrap(),
        };
        let native;
        let calibration = if let Some(c) = &self.calibration {
            let view = crate::calibration_memory::View {
                memory: c.memory,
                overlays: vec![crate::calibration_memory::Overlay {
                    address: self.setup.object_token,
                    bytes: &b.state,
                }],
            };
            native = crate::calibration_bindings::magnitude(
                &view,
                self.setup.object_token + 0xe50,
                &input.source,
            )?;
            &native
        } else {
            self.magnitude.ok_or("missing magnitude calibration")?
        };
        magnitude_flow::run(
            (&mut b.state[0xe50..0x1407]).try_into().unwrap(),
            &mut b.digital,
            &input,
            calibration,
        )?;
        if b.output[0xb0] == 4 {
            b.digital[0x29] = b.source[0x1e];
        }
        b.output[0xf8..0x12c].copy_from_slice(&b.digital);
        Ok(())
    }
    fn beacon(&mut self, b: &mut Buffers) -> Result<(), String> {
        let mut incoming = [0; 0x448];
        let mut out = [0; 0x128];
        stage_io::prepare_beacon(
            &b.state,
            source(b),
            &b.output,
            &mut incoming,
            self.setup.region,
            self.setup.object_token,
            self.setup.source_token,
        )?;
        self.blackprint.roi = b.source[7..11].try_into().unwrap();
        self.blackprint.thresholds = [u32at(&b.state, 0x4c), u32at(&b.state, 0x50)];
        self.blackprint.peaks = b.source[0x12e0..0x12e2].try_into().unwrap();
        self.blackprint.second = b.source[0x12e2..0x12e4].try_into().unwrap();
        self.blackprint.powers = [u32at(&b.state, 0x18), u32at(&b.state, 0x20)];
        self.blackprint.dfts = b.source[0x558..0xb58].try_into().unwrap();
        for a in 0..2 {
            let n = usize::from(
                self.blackprint.roi[a * 2]
                    .max(self.blackprint.roi[a * 2 + 1])
                    .max(self.blackprint.peaks[a]),
            ) + 1;
            let base = if a == 0 { 0xe58 } else { 0xbe8 };
            if base + n * 4 > b.source.len() {
                return Err("blackprint antenna powers outside source".into());
            }
            self.blackprint.signals[a] = (0..n).map(|i| u32at(&b.source, base + i * 4)).collect();
        }
        let mut data = b.state[0xa8..0xe18].try_into().unwrap();
        let mut raw = b.source[0x558..0xb58].try_into().unwrap();
        let mut position = crate::calibration_position::Runtime {
            data: &mut data,
            raw: &mut raw,
            scratch: &mut self.scratch.position,
            ink_scratch: &mut self.scratch.ink,
            database: self.database,
            binding: self.position,
        };
        let native;
        let input;
        let calibration = if let Some(c) = &self.calibration {
            let view = crate::calibration_memory::View {
                memory: c.memory,
                overlays: vec![crate::calibration_memory::Overlay {
                    address: self.setup.object_token,
                    bytes: &b.state,
                }],
            };
            native = crate::calibration_bindings::beacon(
                &view,
                self.setup.object_token + 0x1450,
                &incoming,
                position
                    .database
                    .get(0x2c..)
                    .ok_or("missing voltage history")?,
            )?;
            self.blackprint.config = native.config;
            input = beacon_flow::Input {
                vendor: native.vendor,
                voltage: native.voltage,
                noise_antennas: &native.noise_antennas,
                noise_thresholds: native.noise_thresholds,
            };
            &input
        } else {
            self.beacon.as_ref().ok_or("missing beacon calibration")?
        };
        let result = beacon_flow::run(
            (&mut b.state[0x1450..0x1480]).try_into().unwrap(),
            self.blackprint,
            (&incoming[..0x445]).try_into().unwrap(),
            &mut out,
            &mut self.scratch.beacon,
            calibration,
            &mut position,
        );
        b.state[0xa8..0xe18].copy_from_slice(&data);
        b.source[0x558..0xb58].copy_from_slice(&raw);
        result?;
        stage_io::handle_beacon(&mut b.state, &mut b.output, &out);
        let windows = std::array::from_fn(|a| {
            std::array::from_fn(|i| {
                let base = 0x558 + if a == 0 { 0x300 } else { 0 } + i * 0x30;
                signal::Window {
                    real: std::array::from_fn(|j| u16at(&b.source, base + 8 + j * 2) as i16),
                    imag: std::array::from_fn(|j| u16at(&b.source, base + 26 + j * 2) as i16),
                    center: b.source[base + 46] as i8,
                }
            })
        });
        let result = signal::snr(
            &windows,
            std::array::from_fn(|i| b.source[0x12e4 + i * 2..0x12e6 + i * 2].try_into().unwrap()),
            [b.source[8].wrapping_add(1), b.source[10].wrapping_add(1)],
            b.source[0x18],
            b.state[0x1698] != 0,
            u32at(&b.output, 0xc4),
        )?;
        for (i, v) in result.into_iter().enumerate() {
            put32(&mut b.output, 0x150 + i * 4, v.to_bits());
        }
        Ok(())
    }
    fn analog(&mut self, b: &mut Buffers) -> Result<(), String> {
        let mut input = [0; 0xb8];
        input[..0x90].copy_from_slice(&b.state[0x1570..0x1600]);
        input[0x90..0x94].copy_from_slice(&b.state[0x1690..0x1694]);
        input[0x94] = b.source[0x1a];
        input[0x95] = b.state[0x1698];
        input[0xa0..0xa4].copy_from_slice(&b.output[0xa0..0xa4]);
        input[0xa4..0xa6].copy_from_slice(&b.output[0x74..0x76]);
        input[0xa8..0xac].copy_from_slice(&b.output[0xd8..0xdc]);
        input[0xac..0xb4].copy_from_slice(&b.output[0x78..0x80]);
        input[0xb4..0xb8].copy_from_slice(&b.output[0x18..0x1c]);
        input[0x9d] = *self
            .database
            .get(0x144)
            .ok_or("missing analog history flags")?;
        input[0x9e] = u8::from(b.source[0x12e9] == 1);
        if let Some(v) = crate::beacon_transfer::last_voltage(
            self.database.get(0x2c..).ok_or("missing voltage history")?,
        )? {
            input[0x9c] = 1;
            put32(&mut input, 0x98, v);
        }
        let mut out = [0; 24];
        let native;
        let cfg;
        let calibration = if let Some(c) = &self.calibration {
            let db = u64::from_le_bytes(c.memory.read(0xc2e238, 8)?.try_into().unwrap());
            let view = crate::calibration_memory::View {
                memory: c.memory,
                overlays: vec![
                    crate::calibration_memory::Overlay {
                        address: self.setup.object_token,
                        bytes: &b.state,
                    },
                    crate::calibration_memory::Overlay {
                        address: db,
                        bytes: self.database,
                    },
                ],
            };
            native = crate::calibration_bindings::analog_zero(
                &view,
                self.setup.object_token + 0x1480,
                &input,
            )?;
            cfg = analog_zero::FlowConfig {
                profile: &native.profile,
                gain: native.gain,
                vendor: native.vendor,
                output_token: c.analog_output_token,
            };
            &cfg
        } else {
            self.analog.ok_or("missing analog calibration")?
        };
        analog_zero::run(
            (&mut b.state[0x1480..0x1538]).try_into().unwrap(),
            &input,
            &mut out,
            self.analog_history,
            calibration,
        )?;
        b.output[0x14c] = input[0x9e];
        b.output[0x134..0x14c].copy_from_slice(&out);
        Ok(())
    }
    fn pressure(&mut self, b: &mut Buffers) -> Result<(), String> {
        let native;
        let calibration = if let Some(c) = &self.calibration {
            let view = crate::calibration_memory::View {
                memory: c.memory,
                overlays: vec![crate::calibration_memory::Overlay {
                    address: self.setup.object_token,
                    bytes: &b.state,
                }],
            };
            native = crate::calibration_bindings::pressure(
                &view,
                self.setup.object_token,
                self.setup.source_token,
                self.setup.region,
                b.source[0x35],
                self.database.get(0x2c..).ok_or("missing voltage history")?,
            )?;
            &native
        } else {
            self.pressure.ok_or("missing pressure calibration")?
        };
        if calibration.position_alias != Some(0xa8) {
            return Err("native processing requires embedded position state".into());
        }
        let mut data = b.state[0xa8..0xe18].try_into().unwrap();
        let mut raw = b.source[0x558..0xb58].try_into().unwrap();
        let mut position = crate::calibration_position::Runtime {
            data: &mut data,
            raw: &mut raw,
            scratch: &mut self.scratch.position,
            ink_scratch: &mut self.scratch.ink,
            database: self.database,
            binding: self.position,
        };
        let source = b.source[..0x1348].try_into().unwrap();
        let result = pressure_flow::run(
            &mut b.state,
            &source,
            &mut b.output,
            &b.digital,
            &mut self.scratch.pressure,
            &mut self.scratch.analog,
            calibration,
            &mut position,
        );
        b.source[0x558..0xb58].copy_from_slice(&raw);
        result
    }
}
impl process_flow::Stages for Runtime<'_, '_> {
    fn contact_config(&self) -> [u8; 13] {
        self.setup.contact
    }
    fn execute(&mut self, stage: Stage, b: &mut Buffers) -> Result<(), String> {
        match stage {
            Stage::Initialize => process_state::initialize(
                (&mut b.state[..0x1568]).try_into().unwrap(),
                (&mut b.source[..0x12f0]).try_into().unwrap(),
                &mut b.output,
                &self.setup.config,
                self.setup.enabled,
                &self.setup.tables,
                self.setup.counts,
                &self.setup.regions,
                self.setup.source_token,
            ),
            Stage::BeaconCopy => {
                let mut out = [0; 16];
                stage_io::copy_beacon(source(b), &mut out);
                b.state[0x18..0x28].copy_from_slice(&out);
                Ok(())
            }
            Stage::Hover => {
                let v = process_state::hover_height(
                    u32at(&b.state, 0x18),
                    u32at(&b.state, 0x20),
                    b.source[0x18],
                    self.setup.hover_thresholds[0],
                    self.setup.hover_thresholds[1],
                );
                b.output[0xbc] = v;
                *self.database.first_mut().ok_or("missing hover history")? = v;
                Ok(())
            }
            Stage::CommonPosition => {
                let source = b.source[..0x1348].try_into().unwrap();
                power_assembly::common(
                    &mut b.state,
                    &mut b.output,
                    &source,
                    *self.database.first().ok_or("missing hover history")?,
                    *self
                        .setup
                        .power_coefficients
                        .get(usize::from(
                            *self.database.first().ok_or("missing hover history")?,
                        ))
                        .ok_or("Unverified hover mode")?,
                )
            }
            Stage::Magnitudes => self.magnitudes(b),
            Stage::BeaconSnr => self.beacon(b),
            Stage::AnalogZero => self.analog(b),
            Stage::Legacy => self.legacy(b),
            Stage::Pressure => self.pressure(b),
            Stage::Reset => {
                process_state::reset(&mut b.state, &mut b.output, self.setup.border_defaults)
            }
            Stage::NoDetection => {
                put32(&mut b.output, 0xa0, u32::MAX);
                match b.source[0x18] {
                    3 => self.legacy(b),
                    7 => process_state::reset(
                        &mut b.state,
                        &mut b.output,
                        self.setup.border_defaults,
                    ),
                    mode => {
                        let mut contact = 2;
                        if mode == 5 {
                            put16(&mut b.output, 0xe4, 0x100);
                            put16(&mut b.output, 0x74, 0);
                            if (0..2).any(|a| {
                                (0..7).any(|i| u32at(&b.source, 0xb58 + a * 0x40 + i * 4) != 0)
                            }) {
                                contact = 0;
                            }
                        }
                        put32(&mut b.output, 0xd8, contact);
                        Ok(())
                    }
                }
            }
        }
    }
}
