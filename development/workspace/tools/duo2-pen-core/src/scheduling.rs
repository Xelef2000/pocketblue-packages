//! Native retained interpolation scheduling over indexed, caller-owned reports.
use crate::{
    angles, interpolation as pressure, report_interpolation as position, snapshot::*,
    transition_correction as correction,
};
pub type Report = [u8; 0xc0];
fn pair(d: &[u8], o: usize) -> [i32; 2] {
    [i32at(d, o), i32at(d, o + 4)]
}
fn put_pair(d: &mut [u8], o: usize, p: [i32; 2]) {
    put32(d, o, p[0] as u32);
    put32(d, o + 4, p[1] as u32);
}
#[derive(Clone, Copy)]
pub struct Profile {
    pub weight: f64,
    pub pressure_threshold: u16,
    pub triangle_enabled: u8,
}
pub struct Flow {
    pub data: [u8; 0x118],
    pub pending: Vec<usize>,
    pub profile: Profile,
    pub statistics: [u32; 4],
    pub freed: Vec<usize>,
}
impl Flow {
    pub fn clear_angles(&mut self) {
        for offset in [0xb2, 0xba] {
            self.data[offset..offset + 6].fill(255);
        }
    }
    pub fn reset_buffers(&mut self) {
        self.freed = std::mem::take(&mut self.pending);
        self.data[0x20..0x48].fill(0);
        put16(&mut self.data, 0x9a, 0);
        self.data[0xa5..0xa7].fill(0);
        put32(&mut self.data, 0xa0, 1);
    }
    pub fn reset_mode(&mut self) {
        self.data[0x114] = 1;
        self.data[0xb0..0xc0].fill(255);
        put32(&mut self.data, 0x100, 2);
        put32(&mut self.data, 0x104, 2);
        put_pair(&mut self.data, 0xa8, [0, 0]);
        put_pair(&mut self.data, 0xe0, [10, 10]);
        put_pair(&mut self.data, 0xc0, [0, 0]);
    }
    pub fn reset_angles(&mut self, full: bool) {
        self.clear_angles();
        if full {
            put16(&mut self.data, 0xb0, 65535);
            put16(&mut self.data, 0xb8, 65535);
        }
    }
    fn pressure_state(&self) -> pressure::State {
        pressure::State {
            current: u16at(&self.data, 0x98),
            target: u16at(&self.data, 0x9a),
            step: u16at(&self.data, 0x9c) as i16,
            awaiting: self.data[0xa4],
            recovery: self.data[0xa5],
        }
    }
    fn save_pressure(&mut self, s: pressure::State) {
        put16(&mut self.data, 0x98, s.current);
        put16(&mut self.data, 0x9a, s.target);
        put16(&mut self.data, 0x9c, s.step as u16);
        self.data[0xa4] = s.awaiting;
        self.data[0xa5] = s.recovery;
    }
    fn pressure_reports(reports: &[Report]) -> Vec<pressure::Report> {
        reports
            .iter()
            .map(|r| pressure::Report {
                pressure: u16at(r, 0x88),
                flags: r[0xad],
                category: u32at(r, 0xa8),
                xy: pair(r, 0),
                window: u32at(r, 0x98),
            })
            .collect()
    }
    fn save_reports(reports: &mut [Report], v: &[pressure::Report]) {
        for (r, p) in reports.iter_mut().zip(v) {
            put16(r, 0x88, p.pressure);
            r[0xad] = p.flags;
        }
    }
    fn exit(
        &mut self,
        reports: &mut [Report],
        output: &mut Vec<usize>,
        bounds: [i32; 4],
    ) -> Result<(), String> {
        let mut state = self.pressure_state();
        let mut v = Self::pressure_reports(reports);
        let r = state.exit(&mut v, &self.pending, self.data[0xa6], bounds)?;
        Self::save_reports(reports, &v);
        self.pending = r.pending;
        self.data[0xa6] = r.missing;
        self.save_pressure(state);
        for (emit, id) in r.actions {
            if emit {
                output.push(id);
            } else {
                self.freed.push(id);
            }
        }
        Ok(())
    }
    fn mode(
        &mut self,
        r: &Report,
        noisy_mode: u32,
        clock: &mut impl FnMut() -> Result<i64, String>,
    ) -> Result<(), String> {
        let mut state = position::Mode {
            mode: u32at(&self.data, 0x104),
            previous_mode: u32at(&self.data, 0x100),
            timestamp_ns: u64at(&self.data, 0x108) as i64,
        };
        let clear = state.update(
            position::Input {
                valid: r[0xb6] != 0,
                pair: [u16at(r, 0x84) as i16, u16at(r, 0x86) as i16],
                category: u32at(r, 0xa8),
                report_state: u32at(r, 0xa0),
                prior_category: u32at(&self.data, 0xa0),
                noisy_mode,
                report_mode: u32at(r, 0x94),
                hold: r[0xbc] != 0,
            },
            clock,
        )?;
        put32(&mut self.data, 0x100, state.previous_mode);
        put32(&mut self.data, 0x104, state.mode);
        put64(&mut self.data, 0x108, state.timestamp_ns as u64);
        if clear {
            self.clear_angles();
        }
        Ok(())
    }
    fn correction(&mut self, r: &mut Report) -> Result<(), String> {
        let mut state = correction::Retained {
            retained: pair(&self.data, 0xc0),
            previous: pair(&self.data, 0xa8),
            previous_xy: pair(&self.data, 0xd8),
            methods: [u32at(&self.data, 0xe0), u32at(&self.data, 0xe4)],
        };
        let mode = u32at(&self.data, 0x104);
        let previous = u32at(&self.data, 0x100);
        if mode > 2 || previous > 2 {
            return Err("unsupported correction mode".into());
        }
        let (p, valid, hold) = state.update(correction::RetainedInput {
            category: u32at(r, 0xa8),
            report_state: u32at(r, 0xa0),
            valid: r[0xb6],
            hold: r[0xb7],
            xy: pair(r, 0),
            correction: pair(r, 0x24),
            methods: [u32at(r, 0x8c), u32at(r, 0x90)],
            mode: mode as u8,
            previous_mode: previous as u8,
            prior_category: u32at(&self.data, 0xa0),
            weight: self.profile.weight,
        })?;
        put_pair(&mut self.data, 0xc0, state.retained);
        put_pair(&mut self.data, 0xa8, state.previous);
        put_pair(&mut self.data, 0xd8, state.previous_xy);
        put32(&mut self.data, 0xe0, state.methods[0]);
        put32(&mut self.data, 0xe4, state.methods[1]);
        put_pair(r, 0x24, p);
        r[0xb6] = valid;
        r[0xb7] = hold;
        Ok(())
    }
    fn triangle(&mut self, r: &mut Report) -> Result<(), String> {
        let report_state = u32at(r, 0xa0);
        if ![7, 8].contains(&report_state) {
            return Ok(());
        }
        let old = [u32at(&self.data, 0xe8), u32at(&self.data, 0xec)];
        let methods = [u32at(r, 0x8c), u32at(r, 0x90)];
        if old.into_iter().chain(methods).any(|v| v > 10) {
            return Err("unsupported triangle method".into());
        }
        let mut state = correction::Triangle {
            methods: old.map(|v| v as u8),
            candidates: std::array::from_fn(|i| pair(&self.data, 0x48 + i * 8)),
            delta: pair(&self.data, 0xf4),
            active: self.data[0xf0],
        };
        let (p, stats) = state.update(correction::TriangleInput {
            xy: pair(r, 0),
            report_state,
            enabled: self.profile.triangle_enabled != 0,
            methods: methods.map(|v| v as u8),
            candidates: std::array::from_fn(|i| pair(r, 0x34 + i * 8)),
            previous_xy: pair(&self.data, 0xd0),
            current_xy: pair(&self.data, 0xc8),
            weight: self.profile.weight,
            statistics: self.statistics,
        })?;
        put_pair(r, 0, p);
        self.statistics = stats;
        put32(&mut self.data, 0xe8, u32::from(state.methods[0]));
        put32(&mut self.data, 0xec, u32::from(state.methods[1]));
        put_pair(&mut self.data, 0xf4, state.delta);
        self.data[0xf0] = state.active;
        for (i, p) in state.candidates.into_iter().enumerate() {
            put_pair(&mut self.data, 0x48 + i * 8, p);
        }
        Ok(())
    }
    fn position(&self, target: &mut Report, current: &Report) -> Result<(), String> {
        let p = position::interpolate(
            position::Point {
                xy: pair(&self.data, 0x20),
                pressure: f64::from(f32at(&self.data, 0x2c)),
            },
            position::Point {
                xy: pair(&self.data, 0x34),
                pressure: f64::from(f32at(&self.data, 0x40)),
            },
            position::Point {
                xy: pair(current, 0),
                pressure: f64::from(f32at(current, 0xc)),
            },
            [self.data[0x3c], self.data[0x28], current[8], target[8]],
        )?;
        put_pair(target, 0, p.xy);
        put32(target, 0xc, (p.pressure as f32).to_bits());
        target[0x10] = 1;
        target[0xad] |= 1;
        for (offset, len) in [(0x8c, 8), (0xb4, 2), (0xac, 1)] {
            target[offset..offset + len].copy_from_slice(&current[offset..offset + len]);
        }
        Ok(())
    }
    pub fn push(
        &mut self,
        reports: &mut [Report],
        incoming: &[usize],
        noisy_mode: u32,
        bounds: [i32; 4],
        mut clock: impl FnMut() -> Result<i64, String>,
    ) -> Result<Vec<usize>, String> {
        if reports.len() > 4096
            || incoming.len() > 4096
            || self.pending.len() > 4096
            || incoming
                .iter()
                .chain(&self.pending)
                .any(|i| *i >= reports.len())
        {
            return Err("invalid interpolation report graph".into());
        }
        let mut output = Vec::new();
        self.freed.clear();
        for &id in incoming {
            let original = [u16at(&reports[id], 0x84), u16at(&reports[id], 0x86)];
            if [7, 8].contains(&u32at(&reports[id], 0xa0)) {
                self.mode(&reports[id], noisy_mode, &mut clock)?;
            }
            let category = u32at(&reports[id], 0xa8);
            let prior = u32at(&self.data, 0xa0);
            if category == 0 {
                self.data[0x114] = 1;
                self.exit(reports, &mut output, bounds)?;
                output.push(id);
                continue;
            }
            if category == 1 {
                if prior != 1 {
                    self.data[0x114] = 1;
                    self.exit(reports, &mut output, bounds)?;
                    self.data[0x31] = 0;
                    self.data[0x45] = 0;
                    self.clear_angles();
                    self.freed.append(&mut self.pending);
                    self.data[0xa6] = 0;
                }
                put16(&mut reports[id], 0x84, 65535);
                put16(&mut reports[id], 0x86, 65535);
            } else {
                if prior == 1 {
                    self.data[0x31] = 0;
                    self.data[0x45] = 0;
                }
                let mut state = self.pressure_state();
                let mut v = Self::pressure_reports(reports);
                state.update(
                    &mut v,
                    id,
                    &self.pending,
                    prior,
                    self.data[0xa6],
                    self.profile.pressure_threshold,
                )?;
                Self::save_reports(reports, &v);
                self.save_pressure(state);
                let a = [u16at(&reports[id], 0x84), u16at(&reports[id], 0x86)];
                let mode = u32at(&self.data, 0x104);
                if mode == 0 && self.data[0x114] != 0 && a[0] != 65535 {
                    self.data[0x114] = 0;
                    for (offset, value) in [(0xb0, a[0]), (0xb8, a[1])] {
                        for n in 0..4 {
                            put16(&mut self.data, offset + n * 2, value);
                        }
                    }
                }
                for (i, (offset, value)) in [(0xb0, a[0]), (0xb8, a[1])].into_iter().enumerate() {
                    let history = std::array::from_fn(|n| u16at(&self.data, offset + n * 2));
                    let (result, h) = angles::interpolate(history, value, mode);
                    for (n, v) in h.into_iter().enumerate() {
                        put16(&mut self.data, offset + n * 2, v);
                    }
                    put16(&mut reports[id], 0x84 + i * 2, result);
                    put16(&mut self.data, 0x110 + i * 2, result);
                }
            }
            let mode = u32at(&self.data, 0x104);
            for (i, value) in original.into_iter().enumerate() {
                if value != 65535 || mode == 2 {
                    put16(
                        &mut self.data,
                        0x110 + i * 2,
                        if value != 65535 { value } else { 0 },
                    );
                }
            }
            if reports[id][0xad] & 4 != 0 {
                for &i in &self.pending {
                    if reports[i][0xad] & 4 != 0 {
                        break;
                    }
                    reports[i][0xad] |= 4;
                    let tool = u32at(&reports[id], 0x94);
                    put32(&mut reports[i], 0x94, tool);
                }
            }
            if reports[id][0xad] & 1 == 0 {
                if self.data[0x45] == 0 {
                    self.freed.push(id);
                } else {
                    self.pending.push(id);
                    self.data[0xa6] = self.data[0xa6].wrapping_add(1);
                }
            } else {
                if [7, 8].contains(&u32at(&reports[id], 0xa0)) {
                    put_pair(&mut self.data, 0xc8, pair(&reports[id], 0));
                }
                self.triangle(&mut reports[id])?;
                for i in self.pending.clone() {
                    if reports[i][0xad] & 1 == 0 {
                        let current = reports[id];
                        self.position(&mut reports[i], &current)?;
                        self.correction(&mut reports[i])?;
                    }
                }
                self.correction(&mut reports[id])?;
                if [7, 8].contains(&u32at(&reports[id], 0xa0)) {
                    self.data.copy_within(0xc8..0xd0, 0xd0);
                }
                self.pending.push(id);
                self.data[0xa6] = self.data[0xa6].wrapping_add(1);
                if self.data[0x31] != 0 {
                    self.data.copy_within(0x20..0x34, 0x34);
                }
                self.data[0x20..0x28].copy_from_slice(&reports[id][..8]);
                self.data[0x28] = reports[id][8];
                self.data[0x2c..0x30].copy_from_slice(&reports[id][0xc..0x10]);
                self.data[0x30] = reports[id][0x10];
                self.data[0x31] = 1;
            }
            while let Some(&i) = self.pending.first() {
                if reports[i][0xad] & 1 == 0
                    || !(reports[i][0xad] & 6 == 6 || u32at(&reports[i], 0xa8) == 1)
                {
                    break;
                }
                output.push(self.pending.remove(0));
                self.data[0xa6] = self.data[0xa6].wrapping_sub(1);
            }
            while self.data[0xa6] > 4 {
                if self.pending.is_empty() {
                    return Err("missing-count exceeds pending queue".into());
                }
                self.freed.push(self.pending.remove(0));
                self.data[0xa6] -= 1;
                let count = u32at(&self.data, 0xfc).wrapping_add(1);
                put32(&mut self.data, 0xfc, count);
            }
            put32(&mut self.data, 0xa0, category);
        }
        Ok(output)
    }
}
