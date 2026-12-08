//! Analog zero-force signal preparation, calibrated voltage/proximity models,
//! and their complete processing flow. Time history is explicit owned state.
//! A profile view includes the trailing coefficient at stride 0x1658, so its
//! bounded read span is 0x165c bytes, matching the recovered regression layout.
use crate::{features, snapshot::*};
fn divide(a: f32, b: f32) -> f32 {
    if b == 0.0 && (a == 0.0 || a.is_nan()) {
        f32::NAN
    } else {
        a / b
    }
}
fn dot(values: &[f32], weights: impl Iterator<Item = f32>, mut bias: f32) -> f32 {
    for (a, b) in values.iter().zip(weights) {
        bias += *a * b;
    }
    bias
}
fn regression(values: &[f32], weights: impl Iterator<Item = f32>) -> f32 {
    let value = dot(values, weights, 0.0);
    if value.is_nan() || value <= 0.0 {
        0.0
    } else {
        value
    }
}
pub fn vendor_index(vendor: u8, table: &[u16; 62], count: u32) -> Option<u16> {
    let index = *table.get(vendor as usize)?;
    if index == 65535 || u32::from(index) >= count {
        None
    } else {
        Some(index)
    }
}
pub fn borders(
    state: &mut [u8; 0xb8],
    source: &[u8; 0xb8],
    profile: &[u8; 0x165c],
    enabled: &mut u8,
) {
    for axis in 0..2 {
        let count = i32::from(u16at(state, 0x10 + axis * 2));
        let center = i32::from(source[0x92 + axis]);
        if center.min(count - center - 1) < 2 {
            *enabled = 0;
        }
        for ring in 0..2 {
            if ring != 0 && *enabled == 0 {
                break;
            }
            let center = i32::from(source[0x90 + axis + ring * 2]);
            if center >= 4 && count >= center + 4 {
                continue;
            }
            let pointer = 0x14 + axis * 0x24 + ring * 0x48;
            let mut values: [f32; 9] = std::array::from_fn(|i| f32at(state, pointer + i * 4));
            if center >= 4 {
                values.reverse();
            }
            let other = 0x14 + (1 - axis) * 0x24 + ring * 0x48;
            let mut vector = [0.0; 12];
            for (i, v) in vector[..3].iter_mut().enumerate() {
                *v = f32at(state, other + 12 + i * 4);
            }
            for i in 0..5 {
                vector[3 + i] = values[8 - i];
            }
            let mut length = 8;
            for index in (0..4).rev() {
                let distance = 4 - index as i32;
                if center < distance || count <= center + distance {
                    let cfg =
                        axis * 0xb0 + if ring != 0 { 0x14fc } else { 0x1390 } + (3 - index) * 0x2c;
                    values[index] = regression(
                        &vector[..length],
                        (0..length).map(|i| f32at(profile, cfg + i * 4)),
                    );
                }
                vector[length] = values[index];
                length += 1;
            }
            if center >= 4 {
                values.reverse();
            }
            for (i, v) in values.iter().enumerate() {
                put32(state, pointer + i * 4, v.to_bits());
            }
        }
    }
}
pub fn prepare(
    state: &mut [u8; 0xb8],
    source: &[u8; 0xb8],
    profile: &[u8; 0x165c],
    gain: f32,
    enabled: &mut u8,
) -> bool {
    if source[0x94] >= 3 {
        return false;
    }
    let gain = gain * gain;
    for axis in 0..2 {
        put32(
            state,
            0xa4 + axis * 4,
            u32::from(source[0x92 + axis]).wrapping_sub(u32::from(source[0x90 + axis])),
        );
        for ring in 0..2 {
            let offset = axis * 0x24 + ring * 0x48;
            for i in 0..9 {
                put32(
                    state,
                    0x14 + offset + i * 4,
                    (gain * (u32at(source, offset + i * 4) as f32)).to_bits(),
                );
            }
        }
    }
    borders(state, source, profile, enabled);
    true
}
fn sigmoid(value: f32) -> f32 {
    let argument = value * (-2.0);
    let exponential = if f64::from(argument) > 88.72283 {
        f32::INFINITY
    } else {
        f64::from(argument).exp() as f32
    };
    divide(2.0, exponential + 1.0) - 1.0
}
pub fn proximity(values: [f32; 14], cfg: &[u8; 0x109c]) -> f32 {
    let lower = f32at(cfg, 0x78);
    let mapped: [f32; 14] = std::array::from_fn(|i| {
        lower + ((values[i] - f32at(cfg, 4 + i * 4)) * f32at(cfg, 0x40 + i * 4))
    });
    let first: [f32; 28] = std::array::from_fn(|i| {
        sigmoid(dot(
            &mapped,
            (0..14).map(|j| f32at(cfg, 0xf4 + i * 56 + j * 4)),
            f32at(cfg, 0x80 + i * 4),
        ))
    });
    let second: [f32; 20] = std::array::from_fn(|i| {
        sigmoid(dot(
            &first,
            (0..28).map(|j| f32at(cfg, 0x76c + i * 112 + j * 4)),
            f32at(cfg, 0x718 + i * 4),
        ))
    });
    let result = dot(
        &second,
        (0..20).map(|i| f32at(cfg, 0x1038 + i * 4)),
        f32at(cfg, 0x1030),
    );
    f32at(cfg, 0x108c) + divide(result - f32at(cfg, 0x1098), f32at(cfg, 0x1094))
}
pub fn voltage(signals: [f32; 36], offsets: [i32; 2], weights: [f32; 182]) -> f32 {
    let values = signals.map(|v| {
        if v >= 0.0 {
            f64::from(v).sqrt() as f32
        } else {
            f32::NAN
        }
    });
    let vector =
        features::analog_features(features::moments(values, [0.0; 20]), offsets.map(f64::from));
    dot(&features::quadratic(vector), weights.into_iter(), 0.0)
}
pub struct History {
    pub last: u32,
    pub values: [f32; 4],
}
pub fn distance(
    signals: [f32; 36],
    offsets: [i32; 2],
    cfg: &[u8; 0x10a4],
    voltage: f32,
    valid: bool,
    cycle: u32,
    history: &mut History,
) -> Option<f32> {
    let scale = voltage * voltage;
    let values = signals.map(|v| divide(v, scale));
    let m = features::moments(values, [0.0; 20]);
    if f32at(cfg, 0) <= m[0] + m[5] {
        let mut vector = features::analog_features(m, offsets.map(f64::from));
        if valid {
            history.last = cycle;
            history.values.copy_from_slice(&vector[10..14]);
        } else {
            if cycle.wrapping_sub(history.last) >= 10 {
                return None;
            }
            vector[10..14].copy_from_slice(&history.values);
        }
        Some(proximity(vector, cfg[8..].try_into().unwrap()))
    } else {
        Some(f32at(cfg, 4))
    }
}
pub struct FlowConfig<'a> {
    pub profile: &'a [u8; 0x165c],
    pub gain: f32,
    pub vendor: Option<u16>,
    pub output_token: u64,
}
pub fn run(
    state: &mut [u8; 0xb8],
    source: &[u8; 0xb8],
    out: &mut [u8; 24],
    history: &mut History,
    cfg: &FlowConfig<'_>,
) -> Result<(), String> {
    let pointer = cfg
        .output_token
        .checked_add(16)
        .ok_or("analog zero output token overflow")?;
    out[8] = 0;
    out[0] = 0;
    put64(out, 16, 0);
    put64(state, 0xb0, pointer);
    if source[0x95] == 0 {
        return Ok(());
    }
    let control = state[0xac];
    if cfg.vendor.is_none() {
        return Ok(());
    }
    let mut enabled = 1;
    if !prepare(state, source, cfg.profile, cfg.gain, &mut enabled) {
        return Ok(());
    }
    let samples = u32at(out, 16).wrapping_add(1);
    put32(out, 16, samples);
    let signals = std::array::from_fn(|i| f32at(state, 0x14 + i * 4));
    let offsets = [i32at(state, 0xa4), i32at(state, 0xa8)];
    if source[0x9e] == 0 {
        let value = voltage(
            signals,
            offsets,
            std::array::from_fn(|i| f32at(cfg.profile, 8 + i * 4)),
        );
        put32(out, 12, value.to_bits());
        out[8] = 1;
        let samples = u32at(out, 20).wrapping_add(1);
        put32(out, 20, samples);
    }
    if control == 1 && source[0x9c] != 0 {
        if let Some(value) = distance(
            signals,
            offsets,
            cfg.profile[0x2e0..0x1384].try_into().unwrap(),
            f32at(source, 0x98),
            enabled & 1 != 0,
            u32at(source, 0xb4),
            history,
        ) {
            out[0] = 1;
            put32(out, 4, value.to_bits());
        }
    }
    Ok(())
}
