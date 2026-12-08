//! Window-to-report manager orchestration with explicit processing, telemetry,
//! clock and persistence providers. Report/identity algorithms are native.
use crate::{
    feedback, identity, manager_report, manager_window, process_state, recent, snapshot::*,
};
pub struct State {
    pub window: manager_window::WindowState,
    pub history: [u8; 0x170],
    pub previous_timestamp: u32,
    pub random_initialized: bool,
    pub previous_debug_identity: u32,
}
pub struct Config<'a> {
    pub unsigned_time: u8,
    pub relative_time: u16,
    pub vendors: &'a [[u8; 8]; 49],
    pub border_defaults: [u8; 8],
    pub report: &'a manager_report::ReportConfig,
    pub routing: &'a manager_report::Routing,
    pub feedback: &'a feedback::Config,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Telemetry {
    General,
    Window,
    Smoothing,
}
pub trait Providers: recent::Providers {
    fn process(
        &mut self,
        manager: &mut [u8; 0x3510],
        history: &mut [u8; 0x170],
        source: &mut [u8; 0x1352],
    ) -> Result<(), String>;
    fn post(&mut self, manager: &mut [u8; 0x3510], history: &mut [u8; 0x170])
        -> Result<(), String>;
    fn telemetry(
        &mut self,
        kind: Telemetry,
        manager: &mut [u8; 0x3510],
        history: &[u8; 0x170],
        source: &mut [u8; 0x1352],
    ) -> Result<(), String>;
    fn end_clock(&mut self) -> Result<(), String>;
    fn persist_history(&mut self, data: &[u8; 241]) -> Result<(), String>;
}
impl State {
    pub fn run(
        &mut self,
        source: &mut [u8; 0x1352],
        enabled: bool,
        cfg: &Config<'_>,
        p: &mut impl Providers,
    ) -> Result<bool, String> {
        if !enabled && source[0x1350] == 0 {
            return Ok(false);
        }
        let vendor = self.history[0x144];
        self.window.prepare(
            source,
            cfg.unsigned_time,
            cfg.relative_time,
            vendor,
            manager_window::vendor_calculation(vendor, cfg.vendors),
        )?;
        if source[0x1350] == 0 {
            let cycle = u32at(&self.window.manager, 0x1f8);
            let previous = u32at(&self.history, 0x164);
            put32(&mut self.history, 0x164, cycle);
            self.history[0x168] = u8::from(cycle.wrapping_sub(previous) > 45);
            if self.window.manager[0x350e] != 0 && self.history[0x168] != 0 {
                // Reset the recent cache protocol and pending local identifier.
                self.history[0x142] = 0;
                self.history[0x134] = 255;
                self.window.manager[0x350e] = 0;
            }
            p.process(&mut self.window.manager, &mut self.history, source)?;
        } else {
            let m = &mut self.window.manager;
            m[0x350e] = 1;
            source[0x1350] = 0;
            let mut data = m[0x1c40..0x32da].try_into().unwrap();
            let mut out = m[0x1e0..0x360].try_into().unwrap();
            let result = process_state::reset(&mut data, &mut out, cfg.border_defaults);
            m[0x1c40..0x32da].copy_from_slice(&data);
            m[0x1e0..0x360].copy_from_slice(&out);
            result?;
            let mode = m[0x1c98] as usize;
            if mode > 8 {
                return Err("detection mode outside bounded processing state".into());
            }
            m[0x290] = mode as u8;
            m.copy_within(0x1c9c + mode * 4..0x1ca0 + mode * 4, 0x2b0);
            m.copy_within(0x1cc0 + mode * 4..0x1cc4 + mode * 4, 0x2b4);
            self.window.feedback[0x25b] = 0;
            if !enabled {
                return Ok(false);
            }
        }
        p.post(&mut self.window.manager, &mut self.history)?;
        let m = &mut self.window.manager;
        let (pen, protocol) = if m[0x482] != 0 {
            (u32at(m, 0x474), u32at(m, 0x478))
        } else {
            (0, 0)
        };
        self.history[0x28] = u8::from(pen != 0);
        if pen != 0 {
            let mut recent = recent::Recent {
                data: self.history[0x2c..0x148].try_into().unwrap(),
                table: *cfg.vendors,
                random_initialized: self.random_initialized,
            };
            let result = recent.update(pen, protocol, p);
            self.history[0x2c..0x148].copy_from_slice(&recent.data);
            self.random_initialized = recent.random_initialized;
            result?;
        }
        manager_report::update(
            m,
            &mut self.previous_timestamp,
            cfg.report,
            cfg.routing,
            u32at(&self.history, 0x30),
        )?;
        if u32at(m, 0x483) == 4 {
            self.history[0x142] = 1;
        }
        let local = m[0x47c];
        if local != 255 {
            put32(m, 0x3508, 1);
            self.history[0x134] = local;
        }
        let mut identity = identity::Identity {
            manager: *m,
            history: self.history,
        };
        let result = identity.finalize();
        *m = identity.manager;
        self.history = identity.history;
        result?;
        for kind in [Telemetry::General, Telemetry::Window, Telemetry::Smoothing] {
            p.telemetry(kind, m, &self.history, source)?;
        }
        self.history[0x168] = 0;
        p.end_clock()?;
        if feedback::eligible(m, &self.window.feedback, u32at(source, 0x30)) {
            let (payload, extra) = feedback::payload(m, source, &self.history);
            let id = u32at(m, 0x474);
            if id != 0 {
                feedback::debug_identity(
                    &mut self.window.feedback,
                    &mut self.previous_debug_identity,
                    id,
                )?;
            }
            feedback::store(&mut self.window.feedback, &payload, &extra, cfg.feedback)?;
        }
        let count = u32at(&self.history, 0x3c);
        let cycle = u32at(source, 0x14);
        if u32at(m, 0x3500) < count && cycle.wrapping_sub(u32at(m, 0x3504)) > 1000 {
            p.persist_history((&self.history[0x40..0x131]).try_into().unwrap())?;
            put32(m, 0x3500, count);
            put32(m, 0x3504, cycle);
        }
        Ok(true)
    }
}
