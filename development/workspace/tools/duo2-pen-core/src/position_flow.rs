//! Complete position coordinator, including hover/ink selection and tip correction.
use crate::{centroid, ink_flow, ink_support, snapshot::*, stage_io, support_state, tip};
pub struct Config<'a> {
    pub ink: ink_flow::Config<'a>,
    pub seam: ink_support::SeamConfig,
    pub vendor_shift: [u8; 4],
    pub vendor_gain: [f32; 4],
    pub vendor_tolerance: [f32; 4],
    pub active_thresholds: [u32; 2],
    pub region_enabled: [bool; 2],
    pub region_width: [u32; 2],
    pub boundary_enabled: bool,
    pub boundary_offsets: [[f32; 4]; 2],
    pub seam_enabled: bool,
    pub tip_coefficients: [f32; 5],
}
pub fn vendor_index(vendor: u8) -> usize {
    match vendor {
        8 | 9 | 0x29 => 1,
        0x10 => 2,
        0x13 => 3,
        _ => 0,
    }
}
fn states(data: &[u8]) -> [u32; 2] {
    [u32at(data, 0xe8), u32at(data, 0xec)]
}
fn set_states(data: &mut [u8], v: u32) {
    put32(data, 0xe8, v);
    put32(data, 0xec, v);
}
fn reset_border(data: &mut [u8; 0xd70], defaults: [u8; 8]) {
    let mut h = support_state::BorderHistory {
        data: data[0xd38..0xd68].try_into().unwrap(),
    };
    h.reset(defaults);
    data[0xd38..0xd68].copy_from_slice(&h.data);
}
fn convert(
    data: &[u8; 0xd70],
    axis: usize,
    peak: u8,
    value: f64,
    flag: &mut u8,
    cfg: &Config<'_>,
) -> Result<u32, String> {
    let topology = &cfg.ink.prediction.topology;
    let count = topology.regions.len();
    let mut starts = [0; 3];
    for (i, r) in topology.regions.iter().take(3).enumerate() {
        starts[i] = r[axis * 2];
    }
    let (result, updated) = centroid::convert(
        value,
        f64::from(cfg.ink.report_scales[axis]),
        count as u32,
        cfg.region_enabled[axis],
        0,
        peak,
        cfg.region_width[axis],
        u16at(data, 0x250),
        &starts[..count.min(3)],
        &data[0xb74..0xb76],
        &[u16at(data, 0xb76), u16at(data, 0xb78)],
        *flag,
    )?;
    *flag = updated;
    Ok(result as u32)
}
#[allow(clippy::too_many_arguments)]
pub fn run(
    data: &mut [u8; 0xd70],
    source: &mut [u8; 0x408],
    raw: &mut [u8; 0x600],
    out: &mut [u8; 0x128],
    scratch: &mut [u8; 40],
    ink_scratch: &mut [u8; 0x1000],
    database: &mut [u8],
    cfg: &Config<'_>,
) -> Result<(), String> {
    scratch.fill(0);
    set_states(data, 5);
    put64(data, 0x9e0, (-1.0f64).to_bits());
    put64(data, 0x9e8, (-1.0f64).to_bits());
    data[0xd30] = 0;
    data[0xd2f] = source[0x2b5];
    let model = &cfg.ink.prediction.models[0];
    if !model.outer_present {
        return Err("mid-screen model map must be initialized before lookup".into());
    }
    if model.vendor_present {
        source[0x3f9] = 1;
    }
    let index = vendor_index(source[0x2c8]);
    put32(data, 8, index as u32);
    data[0x1c] = cfg.vendor_shift[index];
    put32(data, 0x18, cfg.vendor_gain[index].to_bits());
    put32(data, 0x20, cfg.vendor_tolerance[index].to_bits());
    let token = u64at(data, 0)
        .checked_add(index as u64 * 300 + 4)
        .ok_or("position profile token overflow")?;
    put64(data, 0x10, token);
    out[0x50..0x60].fill(255);
    put32(out, 0x60, u32::MAX);
    put64(out, 0x64, 0);
    put16(out, 0x80, 0);
    out[0x85] = 0;
    out[0x87] = 0;
    put32(out, 0x6c, 10);
    put32(out, 0x70, 10);
    for (target, start) in [
        (0x168, 0x2cc),
        (0x120, 0x314),
        (0x1f8, 0x35c),
        (0x1b0, 0x3a4),
    ] {
        data[target..target + 0x48].copy_from_slice(&source[start..start + 0x48]);
    }
    let mode = source[0x2b0];
    let phase = source[0x2b8];
    if mode == 0 {
        let [first, second] = cfg.active_thresholds;
        let active =
            u32::from(phase == 2 || first < u32at(source, 0x2c0) && second < u32at(source, 0x2c4));
        put32(data, 0xd8, active);
        put32(data, 0xdc, active);
    }
    if phase != 2 {
        data[0x93c] = 50;
    }
    let mut recontact = false;
    if [1, 2].contains(&mode) {
        if [2, 3].contains(&phase) {
            recontact = data[0xd20] != 0;
            data[0xd20] = 0;
        } else if phase == 1 {
            data[0xd20] = 1;
        }
        if phase == 0 && data[0xb73] != 0 || data[0xd20] != 0 {
            reset_border(data, cfg.ink.border_defaults);
        }
        if recontact {
            put16(data, 0x938, 0);
            data[0x93c] = 50;
            reset_border(data, cfg.ink.border_defaults);
        }
    }
    for a in 0..2 {
        data[0xd4 + a * 2..0xd6 + a * 2].copy_from_slice(&cfg.ink.roi[a]);
    }
    stage_io::puc(
        (&mut data[..0xd68]).try_into().unwrap(),
        source,
        cfg.ink.settings[0x4e1] != 0,
    );
    let (scenario, process) = if [1, 2].contains(&mode) {
        let clean = !(0..2).any(|a| source[0x41 + a] != 0 && source[0x45 + a] == 0);
        (
            if data[0xd2f] != 0 && (cfg.ink.settings[0x4e1] != 0 || clean) {
                2
            } else {
                1
            },
            1,
        )
    } else if [0, 5].contains(&mode) {
        (4, 0)
    } else {
        (5, 3)
    };
    set_states(data, scenario);
    put32(data, 0xf0, process);
    if source[0x3f0] == 0 {
        set_states(data, 5);
        put32(out, 0x74, 6);
        put32(out, 0x78, 6);
        return Ok(());
    }
    if scenario == 5 {
        put32(out, 0x74, 6);
        put32(out, 0x78, 6);
        return Ok(());
    }
    let powers: [[u32; 5]; 2] =
        std::array::from_fn(|a| std::array::from_fn(|i| u32at(data, 0x170 + a * 0x24 + i * 4)));
    let mut hover = [0.0_f32; 2];
    if centroid::hover(powers, [0, 0]).is_none() {
        set_states(data, 6);
    } else {
        let selectors = [source[0x2b1], source[0x2b2]];
        if selectors.iter().any(|s| *s >= 16) {
            return Err("hover DFT selector outside bounded 16-window bank".into());
        }
        let starts = std::array::from_fn(|a| {
            i32::from(raw[usize::from(selectors[a]) * 0x30 + if a == 0 { 0x300 } else { 0 } + 0x2c])
        });
        hover = centroid::hover(powers, starts).unwrap();
        for (a, v) in hover.into_iter().enumerate() {
            put32(scratch, 16 + a * 4, v.to_bits());
        }
    }
    for (a, v) in hover.into_iter().enumerate() {
        put64(data, 0x9f0 + a * 8, f64::from(v).to_bits());
    }
    if u32at(data, 0xe8) == 6 {
        put32(out, 0x74, 6);
        put32(out, 0x78, 6);
        return Ok(());
    }
    let mut flag = 0;
    for (a, v) in hover.into_iter().enumerate() {
        let result = convert(data, a, source[0x3ec + a], f64::from(v), &mut flag, cfg);
        scratch[24] = flag;
        put32(out, 0x58 + a * 4, result?);
    }
    out[0x83] = flag;
    let mut position = [f64at(scratch, 0), f64at(scratch, 8)];
    let center_raw = *raw;
    let ink_result = ink_flow::run(
        data,
        source,
        raw,
        &center_raw,
        out,
        &mut position,
        ink_scratch,
        database,
        [source[0x3ee], source[0x3ef]],
        &cfg.ink,
    );
    for (a, v) in position.into_iter().enumerate() {
        put64(scratch, a * 8, v.to_bits());
    }
    ink_result?;
    let contact = u32at(data, 0xe0);
    if u32at(data, 0xe4) != 1 && contact == 1 && data[0xd20] != 0
        || recontact && (contact != 1 || u32at(data, 0xe4) != 1)
    {
        out[0x84] = 1;
        for i in 0..5 {
            put64(data, 0xb30 + i * 8, 65535.0f64.to_bits());
        }
    }
    put32(data, 0xe4, contact);
    data[0xb73] = phase;
    if u32at(data, 0xd8) == 1 && ![1, 2].contains(&mode)
        || contact == 1 && [1, 2].contains(&mode)
        || [2, 3].contains(&phase)
    {
        for (a, v) in position.into_iter().enumerate() {
            put64(data, 0x9f0 + a * 8, v.to_bits());
        }
    }
    if [5, 6].contains(&u32at(data, 0xe8)) {
        put64(out, 0x50, u64::MAX);
        if u32at(data, 0xe8) == 6 {
            put64(out, 0x58, u64::MAX);
        }
    } else {
        put32(
            out,
            0x7c,
            if u32at(data, 0xf0) == 1 {
                contact
            } else {
                u32at(data, 0xd8)
            },
        );
        if cfg.boundary_enabled {
            let ink_boundary = ([2, 3].contains(&phase) || contact == 1) && u32at(data, 0xe8) != 5;
            if ink_boundary {
                out[0x80] = 0;
            }
            let border = cfg.ink.border_enabled
                && cfg.ink.prediction.models[4].outer_present
                && cfg.ink.prediction.models[4].vendor_present;
            if !ink_boundary || !border {
                let offsets = cfg.boundary_offsets[usize::from(ink_boundary)];
                out[0x80] = u8::from((0..2).any(|a| {
                    hover[a] < f32::from(data[0xd4 + a * 2]) - offsets[a * 2]
                        || f32::from(data[0xd5 + a * 2]) + offsets[a * 2 + 1] < hover[a]
                }));
            }
        }
        if u32at(data, 0xe8) == 5 {
            put64(out, 0x50, u64::MAX);
        } else {
            let mut flag = data[0xd31];
            scratch[24] = flag;
            for (a, v) in position.into_iter().enumerate() {
                let result = convert(data, a, source[0x3ec + a], v, &mut flag, cfg);
                scratch[24] = flag;
                put32(out, 0x50 + a * 4, result?);
            }
            out[0x82] = flag;
            if cfg.seam_enabled {
                ink_support::seam(
                    data,
                    out,
                    (&source[..0x2bd]).try_into().unwrap(),
                    raw,
                    &cfg.seam,
                )?;
            }
            if out[0x81] != 0 && u32at(out, 0x7c) == 1 {
                data[0xb71] = 1;
                data[0x93a] = 0;
                data[0x93c] = data[0x93c].saturating_add(1).min(50);
            }
            let counter = data[0x93a];
            let correction = counter >= 100
                || data[0xb71] == 0
                || cfg.ink.settings[0x4e0] != 0
                || data[0x93c] < 50
                || out[0x81] == 0 && (recontact || phase == 1);
            if correction {
                let ring = [f64at(data, 0x9e0), f64at(data, 0x9e8)];
                let tip = [f64at(data, 0x9f0), f64at(data, 0x9f8)];
                if [1, 2].contains(&mode)
                    && data[0xd2f] != 0
                    && !ring.contains(&-1.0)
                    && !tip.contains(&-1.0)
                    && (out[0x81] == 0 || cfg.ink.settings[0x4e0] != 0)
                    && u16at(out, 0x60) != 65535
                    && out[0x82] == 0
                {
                    let mut stage = tip::Tip {
                        history: std::array::from_fn(|i| f64at(data, 0xb30 + i * 8)),
                        previous_counter: u32at(data, 0xb58),
                        entry_field: u32::from(data[0x93c]),
                    };
                    let (result, valid) = stage.update(tip::Input {
                        previous: ring,
                        current: tip,
                        tilt: u16at(out, 0x60),
                        azimuth: u16at(out, 0x62),
                        counter: u32at(source, 0),
                        valid: out[0x81] != 0,
                        coefficients: cfg.tip_coefficients.map(f64::from),
                        tilt_threshold: f64::from(f32at(cfg.ink.settings, 0x4d4)),
                        angle_alpha: f64::from(f32at(cfg.ink.settings, 0x4d8)),
                        tilt_alpha: f64::from(f32at(cfg.ink.settings, 0x4dc)),
                        scale: cfg.ink.report_scales.map(f64::from),
                    })?;
                    for (i, v) in stage.history.into_iter().enumerate() {
                        put64(data, 0xb30 + i * 8, v.to_bits());
                    }
                    put32(data, 0xb58, stage.previous_counter);
                    data[0x93c] = stage.entry_field as u8;
                    put32(out, 0x64, result[0] as u32);
                    put32(out, 0x68, result[1] as u32);
                    out[0x81] = u8::from(valid);
                }
            } else if [1, 2].contains(&mode) && data[0xd2f] != 0 {
                data[0x93a] = counter.wrapping_add(1);
            }
        }
    }
    let states = states(data);
    put32(out, 0x74, states[0]);
    put32(out, 0x78, states[1]);
    for (a, state) in states.into_iter().enumerate() {
        if state > 6 {
            return Err("position scenario outside diagnostic counters".into());
        }
        let off = if a == 0 { 0x68 } else { 0x84 } + state as usize * 4;
        let count = u32at(data, off).wrapping_add(1);
        put32(data, off, count);
    }
    Ok(())
}

/// Borrowed state used by beacon and pressure orchestration without copying history.
pub struct Runtime<'a, 'c> {
    pub data: &'a mut [u8; 0xd70],
    pub raw: &'a mut [u8; 0x600],
    pub scratch: &'a mut [u8; 40],
    pub ink_scratch: &'a mut [u8; 0x1000],
    pub database: &'a mut [u8],
    pub config: &'a Config<'c>,
}
impl crate::beacon_flow::Position for Runtime<'_, '_> {
    fn state(&self) -> Option<&[u8; 0xd70]> {
        Some(self.data)
    }
    fn raw(&self) -> &[u8; 0x600] {
        self.raw
    }
    fn run(&mut self, source: &mut [u8; 0x408], out: &mut [u8; 0x128]) -> Result<(), String> {
        run(
            self.data,
            source,
            self.raw,
            out,
            self.scratch,
            self.ink_scratch,
            self.database,
            self.config,
        )
    }
}
