//! Persistent native parser, processing and postprocessing over owned data.
//! Transport, clock, random source and durable history storage are explicit.
use crate::{
    analog_zero, blackprint, calibration_bindings,
    calibration_bundle::Bundle,
    calibration_manager,
    calibration_memory::{Overlay, View},
    calibration_position, calibration_post, framing, manager_flow, manager_window, post_flow,
    post_runtime, process_flow, process_runtime, recent, sections,
    snapshot::*,
    Program,
};
use std::collections::HashMap;
pub trait Host: recent::Providers {
    fn persist_history(&mut self, data: &[u8; 241]) -> Result<(), String>;
}
pub struct Pipeline<C> {
    pub bundle: Bundle,
    pub manager: manager_flow::State,
    pub parser: sections::Sections,
    pub post: post_runtime::Runtime<C>,
    pub process_scratch: process_runtime::Scratch,
    pub analog_history: analog_zero::History,
    programs: HashMap<String, Program>,
    masks: [u32; 6],
    manager_address: u64,
    source_address: u64,
    history_address: u64,
    bounds_received: bool,
}
pub struct Window {
    pub kind: u32,
    pub lift: u8,
    pub reports: Vec<[u8; 32]>,
}
struct Providers<'a, C, H> {
    bundle: &'a Bundle,
    programs: &'a HashMap<String, Program>,
    post: &'a mut post_runtime::Runtime<C>,
    scratch: &'a mut process_runtime::Scratch,
    analog: &'a mut analog_zero::History,
    manager_address: u64,
    source_address: u64,
    history_address: u64,
    host: &'a mut H,
}
impl<C, H: Host> recent::Providers for Providers<'_, C, H> {
    fn time(&mut self) -> Result<i64, String> {
        self.host.time()
    }
    fn random_available(&self) -> bool {
        self.host.random_available()
    }
    fn seed(&mut self, v: u32) -> Result<(), String> {
        self.host.seed(v)
    }
    fn random(&mut self) -> Result<i32, String> {
        self.host.random()
    }
}
impl<C: FnMut() -> Result<i64, String>, H: Host> manager_flow::Providers for Providers<'_, C, H> {
    fn process(
        &mut self,
        m: &mut [u8; 0x3510],
        h: &mut [u8; 0x170],
        source: &mut [u8; 0x1352],
    ) -> Result<(), String> {
        let object = self.manager_address + 0x1c40;
        let view = View {
            memory: &self.bundle.memory,
            overlays: vec![
                Overlay {
                    address: self.manager_address,
                    bytes: m,
                },
                Overlay {
                    address: self.source_address,
                    bytes: source,
                },
                Overlay {
                    address: self.history_address,
                    bytes: h,
                },
            ],
        };
        let setup = calibration_bindings::processing(
            &view,
            object,
            self.source_address,
            view.u64(self.bundle.symbol("_ZN13PenProcessing5mpIirE")?)?,
        )?;
        let mut blackprint = blackprint::BlackPrint {
            data: [0; 0x20],
            config: [0; 0x200],
            roi: [0; 4],
            thresholds: [0; 2],
            signals: [Vec::new(), Vec::new()],
            peaks: [0; 2],
            second: [0; 2],
            powers: [0; 2],
            dfts: [0; 0x600],
        };
        let mut runtime = process_runtime::Runtime {
            setup: &setup,
            calibration: Some(process_runtime::NativeCalibration {
                memory: &self.bundle.memory,
                analog_output_token: 0x100010000,
            }),
            position: calibration_position::Binding::Native {
                memory: &self.bundle.memory,
                programs: self.programs,
                object: object + 0xa8,
                roi: [
                    source[7..9].try_into().unwrap(),
                    source[9..11].try_into().unwrap(),
                ],
            },
            magnitude: None,
            pressure: None,
            analog: None,
            beacon: None,
            analog_history: self.analog,
            blackprint: &mut blackprint,
            database: h,
            scratch: self.scratch,
        };
        let mut b = process_flow::Buffers {
            state: m[0x1c40..0x32da].try_into().unwrap(),
            output: m[0x1e0..0x360].try_into().unwrap(),
            source: *source,
            digital: [0; 0x34],
            magnitude_input: [0; 0x68],
        };
        let result = process_flow::run(&mut b, &mut runtime);
        m[0x1c40..0x32da].copy_from_slice(&b.state);
        m[0x1e0..0x360].copy_from_slice(&b.output);
        *source = b.source;
        result
    }
    fn post(&mut self, m: &mut [u8; 0x3510], h: &mut [u8; 0x170]) -> Result<(), String> {
        let object = self.manager_address + 0x530;
        let view = View {
            memory: &self.bundle.memory,
            overlays: vec![
                Overlay {
                    address: self.manager_address,
                    bytes: m,
                },
                Overlay {
                    address: self.history_address,
                    bytes: h,
                },
            ],
        };
        calibration_post::refresh(self.bundle, &view, object, self.post)?;
        let injected = view.u32(self.bundle.symbol("g_dbgInjectedPenId")?)?;
        let mut b = post_flow::Buffers {
            data: m[0x530..0x1c38].try_into().unwrap(),
            output: m[0x35c..0x52c].try_into().unwrap(),
            source: m[0x1e0..0x360].try_into().unwrap(),
            current: [0; 0xc8],
            category: 0,
            head: 0,
        };
        let result = post_flow::run(&mut b, injected, self.post);
        m[0x530..0x1c38].copy_from_slice(&b.data);
        m[0x35c..0x52c].copy_from_slice(&b.output);
        // Zero-force updates target current recent-pen storage, not immutable calibration.
        for (offset, value) in [
            (0x25, self.post.zero.voltage_update.take()),
            (0x2a, self.post.zero.distance.average_update.take()),
        ] {
            if let Some(value) = value {
                let index = usize::from(h[0x47]);
                if index >= 8 {
                    return Err("recent voltage index outside history".into());
                }
                let base = 0x2c + index * 29 + offset;
                h[base] = 1;
                put32(h, base + 1, value.to_bits());
                let count = u32at(h, 0x3c).wrapping_add(1);
                put32(h, 0x3c, count);
            }
        }
        result
    }
    fn telemetry(
        &mut self,
        kind: manager_flow::Telemetry,
        m: &mut [u8; 0x3510],
        h: &[u8; 0x170],
        s: &mut [u8; 0x1352],
    ) -> Result<(), String> {
        // Preserve algorithm-facing telemetry effects. Android histogram sinks
        // are not available on Linux; no external telemetry memory is accessed.
        match kind {
            manager_flow::Telemetry::General => {
                if u64at(m, 0x3490) != 0 && u32at(h, 0x38) > u32at(m, 0x34f0) {
                    put32(m, 0x34f0, u32at(h, 0x38));
                }
            }
            manager_flow::Telemetry::Window => s[0x1351] = m[0x4e8],
            manager_flow::Telemetry::Smoothing => {
                if u64at(m, 0x34a0) != 0 {
                    for off in [0x4fd, 0x519, 0x50d] {
                        m[off] = 0;
                    }
                }
            }
        }
        Ok(())
    }
    fn end_clock(&mut self) -> Result<(), String> {
        Ok(())
    }
    fn persist_history(&mut self, data: &[u8; 241]) -> Result<(), String> {
        self.host.persist_history(data)
    }
}
impl<C: FnMut() -> Result<i64, String>> Pipeline<C> {
    pub fn new(bundle: Bundle, clock: C) -> Result<Self, String> {
        let number = |key: &str| {
            bundle.manifest[key]
                .as_u64()
                .ok_or_else(|| format!("missing startup {key}"))
        };
        let manager_address = number("manager")?;
        let parser_address = number("parser")?;
        let info_address = number("info")?;
        // This loader only accepts the fixed pre-input initializer layout.
        for (p, n) in [
            (manager_address, 0x3510),
            (parser_address, sections::PARSER_SIZE as u64),
            (info_address, sections::INFO_SIZE as u64),
        ] {
            p.checked_add(n).ok_or("startup address overflow")?;
        }
        let v = View {
            memory: &bundle.memory,
            overlays: Vec::new(),
        };
        let history_address = v.u64(manager_address + 0x34f8)?;
        let feedback_address = v.u64(0xc2e080)?;
        let feedback_initialized = v.byte(v.u64(0xc2e078)?)? & 1 != 0;
        let manager = manager_flow::State {
            window: manager_window::WindowState {
                manager: v.array(manager_address)?,
                feedback: v.array(feedback_address)?,
                feedback_address,
                feedback_initialized,
            },
            history: v.array(history_address)?,
            previous_timestamp: v.u32(0xd2a140)?,
            random_initialized: v.byte(v.u64(0xc2e988)?)? != 0,
            previous_debug_identity: v.u32(0xd1d620)?,
        };
        let counts = v.u64(parser_address + 0x2c)?;
        let mut parser = sections::Sections::new(
            v.memory.read(parser_address, sections::PARSER_SIZE)?,
            v.memory.read(info_address, sections::INFO_SIZE)?,
            [
                v.u16(counts)?,
                v.u16(counts.checked_add(2).ok_or("antenna pointer overflow")?)?,
            ],
        )?;
        put64(&mut parser.parser[..], 0x14, info_address);
        let mut masks = [0; 6];
        for (i, m) in masks.iter_mut().enumerate() {
            *m = v.u32(0x2a3574 + i as u64 * 4)?;
        }
        let post = calibration_post::initialize(&bundle, &v, manager_address + 0x530, clock)?;
        let mut programs = HashMap::new();
        for (id, p) in bundle.programs.as_object().ok_or("invalid model object")? {
            programs.insert(id.clone(), Program::from_json(p)?);
        }
        let history = v.u64(0xc2e980)?;
        let mut values = [0.; 4];
        for (i, x) in values.iter_mut().enumerate() {
            *x = v.f32(
                history
                    .checked_add(i as u64 * 4)
                    .ok_or("analog history overflow")?,
            )?;
        }
        let analog_history = analog_zero::History {
            last: v.u32(v.u64(0xc2e978)?)?,
            values,
        };
        Ok(Self {
            bundle,
            manager,
            parser,
            post,
            process_scratch: Default::default(),
            analog_history,
            programs,
            masks,
            manager_address,
            source_address: info_address + 0xd94c,
            history_address,
            bounds_received: false,
        })
    }
    fn protocol(&mut self) -> Result<(), String> {
        if let Some(value) = self.parser.protocol_update.take() {
            if !self.manager.window.feedback_initialized {
                return Err("parser protocol before feedback initialization".into());
            }
            self.manager.window.feedback[0x348] = u8::from(value);
        }
        Ok(())
    }
    pub fn frame(
        &mut self,
        frame: &[u8],
        host: &mut impl Host,
    ) -> Result<Option<Vec<Window>>, String> {
        let id = *frame.first().ok_or("empty frame")?;
        let accepted = matches!(id, 0x0b | 0x0d | 0x1a)
            || (id == 7 && self.bundle.manifest["include_pen_control"] == true)
            || (id == 0x39 && self.bundle.manifest["include_pen_recontact_control"] == true);
        if !accepted || framing::is_heat_touch(frame) {
            return Ok(None);
        }
        let payload = framing::pen_payload(frame)?;
        put32(&mut self.parser.info[..], 0x215c, u16at(frame, 1) as u32);
        self.parser.process(payload, 0)?;
        self.protocol()?;
        let error = u32at(&self.parser.parser[..], 12);
        if error != 0 {
            return Err(format!("pen parser error {error:#x}"));
        }
        // A hidraw reader can attach halfway through the controller cycle.
        // Section 93 supplies the physical ROI retained by later windows.
        // Do not run position processing with the initializer's zero bounds.
        self.bounds_received |= framing::section_headers(payload)?
            .iter()
            .any(|&(kind, size)| kind == 93 && size == 12);
        let mut windows = Vec::new();
        for n in 0..9 {
            let ready = self.parser.ready(self.masks)?;
            self.protocol()?;
            if !ready {
                break;
            }
            if n == 8 {
                return Err("pen ready-window bound exceeded".into());
            }
            if !self.bounds_received {
                continue;
            }
            let mut source: [u8; 0x1352] = self.parser.info[0xd94c..0xec9e].try_into().unwrap();
            let kind = u32at(&source, 0x30);
            let lift = source[0x1350];
            let manager_copy = self.manager.window.manager;
            let feedback_copy = self.manager.window.feedback;
            let initial_source = source;
            let v = View {
                memory: &self.bundle.memory,
                overlays: vec![
                    Overlay {
                        address: self.manager_address,
                        bytes: &manager_copy,
                    },
                    Overlay {
                        address: self.manager.window.feedback_address,
                        bytes: &feedback_copy,
                    },
                    Overlay {
                        address: self.source_address,
                        bytes: &initial_source,
                    },
                ],
            };
            let mut providers = Providers {
                bundle: &self.bundle,
                programs: &self.programs,
                post: &mut self.post,
                scratch: &mut self.process_scratch,
                analog: &mut self.analog_history,
                manager_address: self.manager_address,
                source_address: self.source_address,
                history_address: self.history_address,
                host,
            };
            let result = calibration_manager::with_config(
                &v,
                self.manager_address,
                self.source_address,
                self.manager.window.feedback_address,
                |cfg| self.manager.run(&mut source, true, cfg, &mut providers),
            );
            self.parser.info[0xd94c..0xec9e].copy_from_slice(&source);
            result?;
            let count = usize::from(self.manager.window.manager[0]);
            if count > 9 {
                return Err("pen output report bound exceeded".into());
            }
            let reports: Vec<[u8; 32]> = (0..count)
                .map(|i| {
                    self.manager.window.manager[4 + i * 32..36 + i * 32]
                        .try_into()
                        .unwrap()
                })
                .collect();
            if self.bundle.manifest["tracking_feedback"] == true {
                if let Some(last) = reports.last() {
                    manager_window::retain_tracking(&mut self.manager.window.manager, last, true);
                }
            }
            windows.push(Window {
                kind,
                lift,
                reports,
            });
        }
        Ok(Some(windows))
    }
}
