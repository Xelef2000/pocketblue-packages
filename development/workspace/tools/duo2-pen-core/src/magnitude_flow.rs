//! Native magnitude-to-bit flow. All topology, signal and calibration inputs are
//! owned data; the processing loop performs no external memory lookups.
use crate::{
    magnitude_blocked as blocked, magnitude_compensation as compensation, magnitude_free as free,
    magnitude_helpers as helpers, snapshot::*,
};
pub struct Input {
    pub source: [u8; 0x68],
    pub raw: [u8; 0x600],
    pub flags: [[bool; 262]; 2],
    pub bounds: [[u8; 2]; 2],
    pub noise: [[u16; 16]; 2],
    pub powers: [[u32; 16]; 2],
    pub jnr: [u8; 64],
}
pub struct Calibration {
    pub lookup_present: bool,
    pub indices: [[u8; 2]; 8],
    pub axis_lookup: [u32; 3],
    pub sigma: [[[u16; 2]; 2]; 2],
    pub peak_policy: [u8; 2],
    pub regions: Vec<[u8; 4]>,
    pub selected_region: u32,
    pub edge_gain: f32,
    pub threshold_base: [u32; 2],
    pub minimum_multiplier: u8,
    pub radius: [u8; 2],
    pub compensation: compensation::Input,
    pub power_indices: [[u8; 2]; 2],
    pub compensation_thresholds: [[u32; 2]; 2],
}
struct DecisionMode {
    axis: u8,
    primary: bool,
    ring: bool,
    retain: bool,
}
struct Context<'a> {
    input: &'a Input,
    cfg: &'a Calibration,
}
impl Context<'_> {
    fn windows(
        &self,
        data: &[u8; 0x5b7],
        bit: usize,
        axis: usize,
    ) -> Result<[free::Window; 2], String> {
        let mut windows = std::array::from_fn(|_| free::Window {
            index: 255,
            raw: [0; 48],
            powers: [0; 10],
            blocked: [false; 10],
        });
        for (w, index) in windows.iter_mut().zip(self.cfg.indices[bit]) {
            w.index = index;
            if index == 255 {
                continue;
            }
            if index >= 16 {
                return Err("magnitude DFT outside recorded window".into());
            }
            let off = index as usize * 0x30 + if axis == 0 { 0x300 } else { 0 };
            w.raw.copy_from_slice(&self.input.raw[off..off + 48]);
            let start = w.raw[44] as i8 as i32;
            for i in 0..10 {
                w.powers[i] = u32at(
                    data,
                    index as usize * 0x48 + if axis == 0 { 0x124 } else { 0x148 } + i * 4,
                );
                let flag = start + i as i32 + 6;
                w.blocked[i] = *self.input.flags[axis]
                    .get(
                        usize::try_from(flag)
                            .map_err(|_| "magnitude mask outside bounded input")?,
                    )
                    .ok_or("magnitude mask outside bounded input")?;
            }
        }
        Ok(windows)
    }
    fn minimum(&self, index: u8, axis: u8) -> Result<u32, String> {
        compensation::threshold(
            &self.input.raw,
            index,
            axis,
            &self.cfg.regions,
            self.cfg.selected_region,
            self.cfg.edge_gain,
            self.cfg.threshold_base[axis as usize],
        )
    }
    fn search_free(
        &self,
        data: &[u8; 0x5b7],
        work: &mut [u8; 12],
        state: &mut u32,
        bit: usize,
        axis: u8,
        ring: bool,
    ) -> Result<bool, String> {
        if axis >= 2 {
            return Ok(false);
        }
        free::search(
            data,
            work,
            state,
            axis,
            &free::SearchInput {
                windows: [self.windows(data, bit, 0)?, self.windows(data, bit, 1)?],
                sigma: self.cfg.sigma[usize::from(ring)],
                bounds: self.input.bounds,
            },
        )
    }
    fn decision(
        &self,
        data: &[u8; 0x5b7],
        work: &[u8],
        bit: usize,
        mode: DecisionMode,
    ) -> Result<free::DecisionInput, String> {
        let DecisionMode {
            axis,
            primary,
            ring,
            retain,
        } = mode;
        if axis >= 2 {
            return Err("invalid magnitude decision axis".into());
        }
        Ok(free::DecisionInput {
            windows: self.windows(data, bit, axis as usize)?,
            sigma: self.cfg.sigma[usize::from(ring)][axis as usize],
            axis,
            primary,
            ring,
            retain,
            mode: self.input.source[0x41],
            minimum: self.minimum(work[8], axis)?,
            minimum_multiplier: self.cfg.minimum_multiplier,
            radius: self.cfg.radius[usize::from(ring)],
        })
    }
    fn process_free(
        &self,
        data: &[u8; 0x5b7],
        work: &[u8; 12],
        bit: usize,
        primary: bool,
        ring: bool,
        retain: bool,
    ) -> Result<u32, String> {
        let axis = u32at(work, 4) as u8;
        free::process(
            data,
            work,
            &self.decision(
                data,
                work,
                bit,
                DecisionMode {
                    axis,
                    primary,
                    ring,
                    retain,
                },
            )?,
        )
    }
    fn process_blocked(
        &self,
        data: &[u8; 0x5b7],
        work: &[u8; 24],
        bit: usize,
        ring: bool,
    ) -> Result<u32, String> {
        let axis = u32at(work, 4) as u8;
        blocked::process(
            data,
            work,
            &self.decision(
                data,
                work,
                bit,
                DecisionMode {
                    axis,
                    primary: false,
                    ring,
                    retain: false,
                },
            )?,
        )
    }
    fn compensator(&self, ring: bool) -> Result<blocked::CalibratedCompensator, String> {
        let mut template = self.cfg.compensation.clone();
        template.mode = self.input.source[0x41];
        template.jnr.copy_from_slice(&self.input.jnr[..48]);
        template.raw = self.input.raw;
        let mut powers = [[[0; 2]; 2]; 2];
        for (axis, axis_powers) in powers.iter_mut().enumerate() {
            for (which, pair) in axis_powers.iter_mut().enumerate() {
                for (j, power) in pair.iter_mut().enumerate() {
                    *power = *self.input.powers[axis]
                        .get(self.cfg.power_indices[which][j] as usize)
                        .ok_or("compensation power index outside bounded input")?;
                }
            }
        }
        Ok(blocked::CalibratedCompensator {
            template,
            sigma: self.cfg.sigma[usize::from(ring)],
            blocked: std::array::from_fn(|axis| {
                std::array::from_fn(|antenna| self.input.flags[axis][antenna + 6])
            }),
            powers,
            thresholds: self.cfg.compensation_thresholds[usize::from(ring)],
        })
    }
    fn search_blocked(
        &self,
        data: &mut [u8; 0x5b7],
        work: &mut [u8; 24],
        state: &mut u32,
        scratch: &mut u32,
        bit: usize,
        ring: bool,
    ) -> Result<bool, String> {
        let indices = self.cfg.indices[bit];
        if indices.contains(&255) {
            return Ok(false);
        }
        if indices.iter().any(|i| *i >= 16) {
            return Err("blocked candidate outside DFT window".into());
        }
        let shifted =
            indices.map(|i| i.wrapping_add(helpers::slice_offset(self.input.source[0x41])));
        if shifted.iter().any(|i| *i >= 16) {
            return Err("blocked candidate outside correlation table".into());
        }
        let source = &self.input.source;
        let input = blocked::SearchInput {
            mode: source[0x41],
            indices,
            masks: [u32at(&self.input.jnr, 0x34), u32at(&self.input.jnr, 0x38)],
            noise_enabled: source[0x41] == 0
                && (self.input.jnr[0x35] | self.input.jnr[0x39]) & 6 != 0,
            sigma: self.cfg.sigma[usize::from(ring)],
            powers: std::array::from_fn(|a| shifted.map(|i| self.input.powers[a][i as usize])),
            noise: std::array::from_fn(|a| shifted.map(|i| self.input.noise[a][i as usize])),
            starts: std::array::from_fn(|a| {
                indices.map(|i| {
                    self.input.raw[i as usize * 0x30 + if a == 0 { 0x300 } else { 0 } + 44]
                })
            }),
            peaks: std::array::from_fn(|a| {
                indices.map(|i| {
                    self.input.raw[i as usize * 0x30 + if a == 0 { 0x300 } else { 0 } + 46]
                })
            }),
        };
        blocked::search(
            data,
            work,
            state,
            scratch,
            &input,
            &mut self.compensator(ring)?,
        )
    }
    fn clear_noise(&self, data: &mut [u8; 0x5b7], bit: usize, ring: bool) -> Result<(), String> {
        let indices = self.cfg.indices[bit]
            .map(|i| i.wrapping_add(helpers::slice_offset(self.input.source[0x41])));
        if indices.iter().any(|i| *i >= 16) {
            return Err("magnitude noise index outside bounded input".into());
        }
        helpers::clear_noise(
            data,
            std::array::from_fn(|a| indices.map(|i| self.input.noise[a][i as usize])),
            self.cfg.sigma[usize::from(ring)],
        );
        Ok(())
    }
    fn clear_local(&self, data: &mut [u8; 0x5b7], bit: usize, ring: bool) -> Result<(), String> {
        let indices = self.cfg.indices[bit];
        if indices.iter().any(|i| *i >= 16) {
            return Err("local-of-interest DFT outside recorded window".into());
        }
        let mut clear = [false; 2];
        for (axis, value) in clear.iter_mut().enumerate() {
            let start = self.input.raw
                [indices[0] as usize * 0x30 + if axis == 0 { 0x300 } else { 0 } + 44]
                as i8 as i32;
            *value = !*self.input.flags[axis]
                .get(
                    usize::try_from(start + 10)
                        .map_err(|_| "magnitude mask outside bounded input")?,
                )
                .ok_or("magnitude mask outside bounded input")?;
        }
        let powers = std::array::from_fn(|axis| {
            indices.map(|i| {
                u32at(
                    data,
                    i as usize * 0x48 + if axis == 0 { 0x134 } else { 0x158 },
                )
            })
        });
        helpers::clear_local(data, clear, powers, self.cfg.sigma[usize::from(ring)]);
        Ok(())
    }
}
pub fn run(
    data: &mut [u8; 0x5b7],
    out: &mut [u8; 0x34],
    input: &Input,
    cfg: &Calibration,
) -> Result<(), String> {
    let context = Context { input, cfg };
    let source = &input.source;
    out.fill(0);
    let mode = source[0x41];
    let count = source[0x40] as usize;
    if mode == 0 {
        data[0x5ac] = 0;
    }
    if (u32at(source, 0x5c) == 1 && (mode != 0 || u32at(source, 0x44) == 2)) || source[0x61] != 0 {
        return Ok(());
    }
    out[0x30] = 1;
    let windows = source[0x58] as usize;
    if windows > 16 || count > 8 || mode > 5 {
        return Err("magnitude input outside bounded capture layout".into());
    }
    for window in 0..windows {
        for axis in 0..2 {
            let raw = window * 0x30 + if axis == 0 { 0x300 } else { 0 };
            for i in 0..9 {
                let real = i16::from_le_bytes(
                    input.raw[raw + 8 + i * 2..raw + 10 + i * 2]
                        .try_into()
                        .unwrap(),
                ) as i64;
                let imag = i16::from_le_bytes(
                    input.raw[raw + 26 + i * 2..raw + 28 + i * 2]
                        .try_into()
                        .unwrap(),
                ) as i64;
                put32(
                    data,
                    0x124 + window * 0x48 + axis * 0x24 + i * 4,
                    (real * real + imag * imag) as u32,
                );
            }
        }
    }
    if matches!(mode, 0..=2 | 5) {
        put32(data, 0x5a8, u32::from(input.jnr[0x3c]));
    }
    if count != 0 && !cfg.lookup_present {
        return Err("magnitude lookup missing for captured process mode".into());
    }
    let mut found = false;
    let mut work = [0; 12];
    let mut blocked_work = [0; 24];
    let mut state = 0;
    let mut scratch = 0;
    for bit in 0..count {
        let primary = match mode {
            0..=2 => bit < 2,
            4 => bit & 0xfb == 0,
            5 => bit == 0,
            _ => false,
        };
        let ring = match mode {
            1 | 2 => bit == 0,
            4 => bit < 4,
            _ => false,
        };
        if primary {
            let initial = u32at(data, 0x5a8);
            data[0xe0] = 9;
            data[0x5ad] = 0;
            put32(data, 0x5a4, initial);
            let checks = [
                mode != 5 || u32at(&input.jnr, 0x34) & 0x81 == 0x81,
                mode != 5 || u32at(&input.jnr, 0x38) & 0x81 == 0x81,
            ];
            let [a, b] = cfg.peak_policy;
            if a >= 16 || b >= 16 {
                return Err("magnitude peak policy outside recorded DFT window".into());
            }
            let mismatch = checks.iter().enumerate().any(|(axis, check)| {
                let base = if axis == 0 { 0x300 } else { 0 };
                let diff = input.raw[a as usize * 0x30 + base + 46]
                    .wrapping_sub(input.raw[b as usize * 0x30 + base + 46])
                    as i8 as i16;
                *check && diff.abs() > i16::from(source[0x60])
            });
            if mismatch {
                put32(out, bit * 4, 0);
                out[0x30] = 0;
                continue;
            }
            if out[0x30] == 0 {
                continue;
            }
            let mut use_blocked = initial == 3;
            if u32at(source, 0x5c) != 1 && use_blocked {
                context.clear_noise(data, bit, ring)?;
                if u32at(data, 0x5a4) == 3 {
                    context.clear_local(data, bit, ring)?;
                }
                use_blocked = u32at(data, 0x5a4) == 3;
            }
            if !use_blocked {
                let value = u32at(data, 0x5a4);
                let axis = if value < 3 {
                    cfg.axis_lookup[value as usize]
                } else {
                    0
                } as u8;
                if context.search_free(data, &mut work, &mut state, bit, axis, ring)? {
                    found = true;
                    let result = context.process_free(data, &work, bit, state != 0, ring, true)?;
                    put32(out, bit * 4, result);
                    continue;
                }
                use_blocked = state == 2;
            }
            if use_blocked
                && context.search_blocked(
                    data,
                    &mut blocked_work,
                    &mut state,
                    &mut scratch,
                    bit,
                    ring,
                )?
            {
                found = true;
                let value = context.process_blocked(data, &blocked_work, bit, ring)?;
                put32(out, bit * 4, value);
                continue;
            }
            found = false;
            put32(out, bit * 4, 0);
            out[0x30] = 0;
        } else {
            if !found {
                put32(out, bit * 4, 0);
                out[0x30] = 0;
                continue;
            }
            let value = match state {
                2 => context.process_blocked(data, &blocked_work, bit, ring)?,
                0 | 1 => context.process_free(data, &work, bit, state != 0, ring, false)?,
                _ => 0,
            };
            put32(out, bit * 4, value);
        }
    }
    for bit in 0..count {
        out[0x20 + bit] = u8::from(i32at(out, bit * 4) > 0);
    }
    out[0x28] = count as u8;
    put32(out, 0x2c, u32at(data, 0x5a4));
    Ok(())
}
