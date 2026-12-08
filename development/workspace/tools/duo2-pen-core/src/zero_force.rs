//! Zero-force postprocessing, histories and caller-owned calibration updates.
use crate::{
    entry::History,
    pressure::{self, Curve},
    snapshot::*,
    z_distance::Distance,
};
fn putf(d: &mut [u8], o: usize, v: f32) {
    put32(d, o, v.to_bits());
}
pub fn prepare(s: &[u8; 0x14c], enabled: u8) -> [u8; 0x28] {
    let mut r = [0; 0x28];
    r[..24].copy_from_slice(&s[0x134..0x14c]);
    if enabled != 0 {
        r[0x18..0x1c].copy_from_slice(&s[0xd8..0xdc]);
        r[0x1c..0x1e].copy_from_slice(&s[0x74..0x76]);
    }
    r[0x1e] = s[0xb0];
    r[0x20..0x22].copy_from_slice(&s[0xa0..0xa2]);
    r[0x24..0x28].copy_from_slice(&s[0x18..0x1c]);
    r
}
pub struct Post {
    pub data: [u8; 0x2f8],
    pub config: [u8; 0x30],
    pub curve: Curve,
    pub coefficients: [[f32; 5]; 2],
    pub histories: [Vec<u16>; 3],
    pub distance: Distance,
    pub entries: History,
    pub exit_factor: f64,
    pub voltage_update: Option<f32>,
    pub stats: [u8; 0x46],
}
impl Post {
    fn adjusted(&self, v: u16) -> Result<u16, String> {
        pressure::adjust(v, self.curve, self.coefficients)
    }
    fn increment(&mut self, o: usize) {
        let v = u32at(&self.stats, o).wrapping_add(1);
        put32(&mut self.stats, o, v);
    }
    fn histories_update(&mut self, p: u16, mode: u8, tilt: u16, cycle: u32) {
        self.histories[0].push(tilt);
        let n = self.histories[0].len();
        if n > 4 {
            self.histories[0].drain(..n - 4);
        }
        if mode != 5 {
            return;
        }
        self.histories[1].insert(0, p);
        self.histories[1].truncate(5);
        if p == 65535 {
            return;
        }
        self.histories[2].insert(0, p);
        self.histories[2].truncate(3);
        let h = &self.histories[2];
        if h.len() == 3 && h[2] == 0 && h[0] != 0 && h[1] != 0 {
            let average = ((u32::from(h[0]) + u32::from(h[1]) + u32::from(h[2])) >> 1) as u16;
            self.entries.add(average, cycle);
            put16(&mut self.stats, 0x2f, average);
        }
        if p != 0 {
            put16(&mut self.data, 0x90, p);
        }
    }
    fn inking_method(
        &mut self,
        contact: u32,
        p: u16,
        tilt: u16,
        physical: bool,
    ) -> Result<(bool, u8), String> {
        let old = u32at(&self.data, 0x78);
        let mut override_flag = self.distance.data[0x10];
        self.increment(8);
        if physical {
            put32(&mut self.data, 0x78, 1);
            put32(&mut self.data, 0x7c, 8);
            self.stats[0x20] = override_flag ^ 1;
            put32(&mut self.data, 0x58, 0);
            let v = u32at(&self.data, 0x84).wrapping_add(1);
            put32(&mut self.data, 0x84, v);
        } else if override_flag != 0 {
            put32(&mut self.data, 0x78, 2);
            self.stats[0xc] = 1;
            put16(&mut self.stats, 0xd, tilt);
            if ![0, 65535].contains(&p) && contact == 2 {
                put32(&mut self.data, 0x78, 3);
                self.increment(4);
            }
            if old == 0 && u32at(&self.data, 0x7c) < 8 {
                self.stats[0x13] = u8::from(u32at(&self.data, 0x7c) == 0);
                put32(&mut self.data, 0x78, 0);
                let v = u32at(&self.data, 0x7c) + 1;
                put32(&mut self.data, 0x7c, v);
                override_flag = 0;
            } else {
                put32(&mut self.data, 0x7c, 8);
                let v = u32at(&self.data, 0x80).wrapping_add(1);
                put32(&mut self.data, 0x80, v);
            }
            let history = &self.histories[1];
            if contact == 0 && u32at(&self.data, 0x58) == 0 && history.len() == 5 {
                let oldest: Vec<_> = history.iter().rev().take(4).copied().collect();
                if oldest.iter().all(|p| ![0, 65535].contains(p))
                    && u32::from(self.adjusted(225)?)
                        < (oldest.iter().map(|v| u32::from(*v)).sum::<u32>() >> 2)
                {
                    put32(&mut self.data, 0x58, 100);
                }
            }
            let count = u32at(&self.data, 0x58);
            if count != 0 {
                put32(&mut self.data, 0x78, 0);
                override_flag = 0;
                put32(&mut self.data, 0x58, count - 1);
            }
        } else {
            put32(&mut self.data, 0x58, 0);
            put64(&mut self.data, 0x78, 0);
            if [2, 3].contains(&old) {
                self.increment(0x14);
            }
            if old != 0 {
                self.stats[0x21..0x29].copy_from_slice(&self.data[0x80..0x88]);
                if u16at(&self.data, 0x90) != 0 {
                    self.stats[0x31..0x33].copy_from_slice(&self.data[0x90..0x92]);
                    put16(&mut self.data, 0x90, 0);
                }
                put64(&mut self.data, 0x80, 0);
            }
        }
        let new = u32at(&self.data, 0x78);
        Ok((
            new != 0 && old != 0 && old != new && [old, new].contains(&2),
            override_flag,
        ))
    }
    fn pressure_output(
        &mut self,
        pressure: u16,
        cycle: u32,
        transition: bool,
    ) -> Result<(), String> {
        let mut pressure = i64::from(pressure);
        let kind = u32at(&self.data, 0x78);
        if kind == 2 {
            if self.data[0x8c] == 0 {
                let tilt = self.histories[0]
                    .iter()
                    .rev()
                    .find(|v| **v != 65535)
                    .copied()
                    .unwrap_or(4499);
                let high = 8999u32.max(u32::from(tilt));
                let nominal =
                    self.adjusted((((high - u32::from(tilt)) * 322 / 8999 + 79) >> 2) as u16)?;
                let mut multiplier = f32at(&self.data, 0xe8);
                if u16at(&self.data, 0x8a) == 0 {
                    let (valid, average) = self.entries.output(cycle);
                    self.increment(if valid { 0x1c } else { 0x18 });
                    let estimate = if valid { average } else { nominal };
                    let base = ((f64::from(multiplier) * f64::from(nominal)) as f32 as i32) as u32;
                    if f64::from(estimate) > f64::from(base as f32) * 1.25 {
                        multiplier = (f64::from(multiplier) * 1.25) as f32;
                    } else if f64::from(estimate) < f64::from(base as f32) * 0.8 {
                        multiplier = (f64::from(multiplier) * 0.8) as f32;
                    } else {
                        if nominal == 0 {
                            return Err("zero nominal pressure".into());
                        }
                        multiplier = (f64::from(estimate) / f64::from(nominal)) as f32;
                    }
                    let low = f32at(&self.data, 0xec);
                    let high = f32at(&self.data, 0xf0);
                    multiplier = if multiplier < high { multiplier } else { high };
                    multiplier = if multiplier > low { multiplier } else { low };
                    putf(&mut self.data, 0xe8, multiplier);
                }
                put16(
                    &mut self.data,
                    0x8a,
                    ((f64::from(multiplier) * f64::from(nominal)) as f32 as i32) as u16,
                );
            }
            if transition {
                self.data[0x8c] = 1;
                let p = (f64::from(u16at(&self.data, 0x90)) * self.exit_factor) as i32;
                put16(&mut self.data, 0x8a, p as u16);
            }
            pressure = i64::from(
                self.adjusted(37)?
                    .max(u16at(&self.data, 0x8a))
                    .min(self.adjusted(450)?),
            );
            put16(&mut self.data, 0x8a, pressure as u16);
        }
        if kind == 0 {
            put16(&mut self.data, 0x8a, 0);
            self.data[0x8c] = 0;
        }
        if transition {
            let delta = pressure - i64::from(u16at(&self.data, 0x88));
            put32(&mut self.data, 0xfc, delta as u32);
            put32(&mut self.stats, 0x2a, delta as u32);
            self.stats[0x2e] = u8::from(kind == 2);
            let duration = if delta < 0 { 50 } else { 3 };
            put32(&mut self.data, 0xf4, duration);
            put32(&mut self.data, 0xf8, duration);
        }
        if pressure == 65535 || kind == 0 || u16at(&self.data, 0x88) == 65535 {
            put64(&mut self.data, 0xf8, 0);
            put32(&mut self.data, 0xf4, 0);
        } else if u32at(&self.data, 0xf4) != 0 {
            let remaining = i32at(&self.data, 0xf4).wrapping_sub(1);
            put32(&mut self.data, 0xf4, remaining as u32);
            let denominator = i32at(&self.data, 0xf8);
            let delta = if denominator != 0 {
                i32at(&self.data, 0xfc)
                    .wrapping_mul(remaining)
                    .wrapping_div(denominator)
            } else {
                0
            };
            pressure = (pressure - i64::from(delta)).max(1);
        }
        put16(&mut self.data, 0x88, pressure as u16);
        Ok(())
    }
    pub fn update(&mut self, s: &[u8; 0x28]) -> Result<[u8; 0x4d], String> {
        if self
            .histories
            .iter()
            .zip([4, 5, 3])
            .any(|(h, n)| h.len() > n)
        {
            return Err("unbounded zero-force history".into());
        }
        self.stats.fill(0);
        let mut out = [0; 0x4d];
        out[..6].copy_from_slice(&s[0x18..0x1e]);
        let mode = s[0x1e];
        if [0, 1, 2, 5].contains(&mode) {
            let contact = u32at(s, 0x18);
            let pressure = u16at(s, 0x1c);
            let tilt = u16at(s, 0x20);
            let cycle = u32at(s, 0x24);
            self.histories_update(pressure, mode, tilt, cycle);
            let pen = u32at(&self.config, 0x2c);
            if u32at(&self.data, 0x5c) != pen {
                put32(&mut self.data, 0x5c, pen);
                let value = u32at(&self.data, 0x70);
                put32(&mut self.data, 0x64, value);
                put32(&mut self.data, 0x68, 0);
                self.distance.reset_pen();
                put32(&mut self.data, 0x60, cycle);
                self.increment(0x33);
            }
            let physical = ![0, 65535].contains(&pressure) && contact == 1;
            let eligible = physical && self.config[0x28] != 0;
            if s[8] != 0
                && eligible
                && self.adjusted(25)? <= pressure
                && pressure <= self.adjusted(975)?
            {
                let total = f32at(s, 12) + f32at(&self.data, 0x64) * f32at(&self.data, 0x6c);
                putf(&mut self.data, 0x64, total);
                let count = u32at(&self.data, 0x68).wrapping_add(1);
                put32(&mut self.data, 0x68, count);
                if count >= 300 {
                    let v = ((1.0f64 - f64::from(f32at(&self.data, 0x6c))) as f32) * total;
                    self.voltage_update = Some(v);
                    putf(&mut self.data, 0x74, v);
                    if count == 300 && u32at(&self.data, 0x60) != 0 {
                        put32(
                            &mut self.stats,
                            0,
                            cycle.wrapping_sub(u32at(&self.data, 0x60)),
                        );
                    }
                }
            }
            let physical_z =
                eligible && self.adjusted(125)? <= pressure && pressure <= self.adjusted(750)?;
            self.distance.handle(
                s[0] != 0,
                f32at(s, 4),
                u32::from(mode),
                physical_z,
                &mut self.stats,
            )?;
            let (transition, override_flag) =
                self.inking_method(contact, pressure, tilt, physical)?;
            self.pressure_output(pressure, cycle, transition)?;
            out[4..6].copy_from_slice(&self.data[0x88..0x8a]);
            if override_flag != 0 {
                put32(&mut out, 0, 1);
            }
        }
        self.data[0x98..0xe8].copy_from_slice(&self.entries.snapshot());
        self.data[0x100..0x2f0].copy_from_slice(&self.distance.data);
        out[6..0x4c].copy_from_slice(&self.stats);
        out[0x4c] = self.data[0x2e8];
        Ok(out)
    }
}
