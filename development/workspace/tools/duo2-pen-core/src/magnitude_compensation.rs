//! Magnitude thresholds and retained-noise compensation with explicit calibration.
use crate::snapshot::*;
pub fn threshold(
    raw: &[u8; 0x600],
    window: u8,
    axis: u8,
    regions: &[[u8; 4]],
    selected: u32,
    gain: f32,
    base: u32,
) -> Result<u32, String> {
    if regions.len() > 3 || axis > 1 || window >= 16 {
        return Err("unbounded magnitude threshold topology".into());
    }
    let x = raw[window as usize * 0x30 + 0x32e] as i8 as i32;
    let y = raw[window as usize * 0x30 + 0x2e] as i8 as i32;
    let mut edge = false;
    if let Some(bounds) = regions.first() {
        edge = bounds[..2].iter().any(|v| i32::from(*v) == x)
            || bounds[2..].iter().any(|v| i32::from(*v) == y);
    }
    if selected < 2 {
        for bounds in regions.iter().skip(1) {
            edge |= bounds[selected as usize * 2..selected as usize * 2 + 2]
                .iter()
                .any(|v| i32::from(*v) == if selected == 0 { x } else { y });
        }
    }
    Ok(((if edge { gain } else { 1.0 }) * (base as f32)) as u32)
}
#[derive(Clone)]
pub struct Input {
    pub mode: u8,
    pub axis: u8,
    pub antenna: u8,
    pub which: u8,
    pub local: bool,
    pub shift: u8,
    pub selections: [Vec<[u8; 2]>; 2],
    pub jnr: [u8; 48],
    pub raw: [u8; 0x600],
    pub sigma: u16,
    pub free: bool,
    pub powers: [u32; 2],
    pub jnr_threshold: u32,
    pub local_multiplier: u8,
}
fn power(data: &[u8], offset: usize) -> u32 {
    let real = i16::from_le_bytes(data[offset..offset + 2].try_into().unwrap()) as i64;
    let imag = i16::from_le_bytes(data[offset + 0x12..offset + 0x14].try_into().unwrap()) as i64;
    (real * real + imag * imag) as u32
}
fn divide(a: f32, b: f32) -> f32 {
    if a == 0.0 && b == 0.0 {
        f32::NAN
    } else {
        a / b
    }
}
fn pair_power(data: &[u8], offset: usize) -> u32 {
    let real = i16::from_le_bytes(data[offset..offset + 2].try_into().unwrap()) as i64;
    let imag = i16::from_le_bytes(data[offset + 2..offset + 4].try_into().unwrap()) as i64;
    (real * real + imag * imag) as u32
}
pub fn compensate(data: &mut [u8; 0x5b7], out: &mut u32, input: &Input) -> Result<u8, String> {
    let a = input.axis as usize;
    if a >= 2 || input.which >= 2 {
        return Err("invalid magnitude compensation axis/bin".into());
    }
    if input.mode < 3 && data[0xe0] != input.mode {
        let mut indices = [[0_u8; 2]; 2];
        for axis in 0..2 {
            let jnr = &input.jnr[axis * 24..axis * 24 + 24];
            if (jnr[20] as i8) < 0 || (jnr[8] as i8) < 0 {
                return Ok(8);
            }
            data[0xe4 + axis * 24..0xfc + axis * 24].copy_from_slice(jnr);
            let targets = [
                jnr[8].wrapping_add(input.shift),
                jnr[20].wrapping_add(input.shift),
            ];
            let mut found = [false; 2];
            for table in &input.selections {
                if found.iter().all(|v| *v) {
                    break;
                }
                if table.len() > 255 {
                    return Err("nonterminating native data-selection loop".into());
                }
                for [key, value] in table {
                    for j in 0..2 {
                        if *key == targets[j] {
                            indices[j][axis] = *value;
                            found[j] = true;
                        }
                    }
                }
            }
            if !found.iter().all(|v| *v) {
                return Ok(9);
            }
        }
        data[0xe0] = input.mode;
        for (local, values) in indices.iter().enumerate() {
            for (axis, index) in values.iter().enumerate() {
                if *index >= 16 {
                    return Err("compensation DFT outside recorded window".into());
                }
                let src = *index as usize * 0x30 + if axis == 0 { 0x300 } else { 0 };
                let dst = 0x20 + local * 0x60 + axis * 0x30;
                data[dst..dst + 0x30].copy_from_slice(&input.raw[src..src + 0x30]);
            }
        }
        data[0x5ac] = 1;
    }
    if data[0x5ac] == 0 {
        return Ok(10);
    }
    let base = a * 0x30 + if input.local { 0x60 } else { 0 };
    let low = data[base + 0x4c] as i8 as i32;
    let high = data[base + 0x4d] as i8 as i32;
    let antenna = i32::from(input.antenna);
    if !(low..=high).contains(&antenna) {
        return Ok(5);
    }
    if antenna - low >= 9 {
        return Err("compensation antenna outside nine-bin window".into());
    }
    let sigma = u32::from(input.sigma);
    let signal = power(data, base + 0x28 + (antenna - low) as usize * 2);
    if !input.local {
        let multiplier = u32::from(data[0x5b1]);
        if multiplier * sigma < signal {
            let ratio = divide(signal as f32, pair_power(data, a * 24 + 0xe8) as f32);
            put32(data, a * 4 + 0x114, ratio.to_bits());
            *out = (ratio * (*out as f32)) as u32;
            return Ok(0);
        }
        *out = sigma * if input.free { 1 } else { multiplier } * 2;
        return Ok(if input.free { 1 } else { 7 });
    }
    let [x, y] = input.powers;
    if input.jnr_threshold < x.max(y) {
        let ratio = divide(signal as f32, pair_power(data, a * 24 + 0xf4) as f32);
        put32(data, a * 4 + 0x11c, ratio.to_bits());
        let value = (ratio + 1.0) * f32::from(input.local_multiplier);
        let value = (value + value) * (sigma as f32);
        *out = (value as i32) as u32;
        return Ok(2);
    }
    let multiplier = u32::from(data[0x5b0]);
    if multiplier * sigma <= x {
        return Ok(4);
    }
    *out = sigma * if input.free { 1 } else { multiplier } * 2;
    Ok(if input.free { 3 } else { 6 })
}
