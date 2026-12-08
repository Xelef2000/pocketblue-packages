//! Physical-edge centroids and stitched-region power cropping.
use crate::{signal_clean::Topology, snapshot::*};
pub struct BorderConfig {
    pub bounds: [[u8; 2]; 2],
    pub mapping: [[u8; 12]; 2],
    pub coefficients: [[f32; 2]; 6],
    pub limit: f64,
    pub high_negative: f64,
    pub low_clip: [f64; 2],
    pub thresholds: [f32; 2],
}
pub fn border_centroid(
    data: &mut [u8; 0xd70],
    source: &[u8; 0x2bd],
    peak: u8,
    other: u8,
    axis: usize,
    cfg: &BorderConfig,
) -> Result<f64, String> {
    if axis > 1 {
        return Err("border centroid axis outside object".into());
    }
    let peak = peak as i8;
    let other = other as i8;
    if peak < 0 {
        return Ok(-1.0);
    }
    let stitched = source[0x2bc] != 0 && u32at(data, 0x254) == axis as u32;
    let seams = [data[0xb74], data[0xb75]];
    let seam = stitched && seams.contains(&(peak as u8));
    let low = data[0xd4 + axis * 2];
    let high = data[0xd5 + axis * 2];
    let bounds = cfg.bounds[axis];
    let high_edge = peak as u8 == high || stitched && peak as u8 == seams[0];
    let (neighbor, slot) = if high_edge {
        (0x174, if peak as u8 == bounds[1] { 3 } else { 9 })
    } else if peak as u8 == low || stitched && peak as u8 == seams[1] {
        (0x17c, if peak as u8 == bounds[0] { 0 } else { 6 })
    } else {
        return Ok(-1.0);
    };
    let mapping = &cfg.mapping[axis];
    let slot = slot + usize::from(i16::from(mapping[slot + 2]) < i16::from(other));
    let index = usize::from(mapping[slot]);
    if index >= 6 || u32at(data, 8) >= 4 {
        return Err("border centroid coefficient outside verified table".into());
    }
    let [slope, intercept] = cfg.coefficients[index].map(f64::from);
    let generic = source[0x2b9] != 0;
    let center = f64::from(u32at(data, axis * 0x24 + 0x178)).sqrt();
    let neighbor = f64::from(u32at(data, axis * 0x24 + neighbor)).sqrt();
    let inverse = if neighbor != 0.0 {
        1.0 / neighbor
    } else {
        f64::INFINITY
    };
    let mut delta = (center * inverse).sqrt() * slope + intercept;
    let mut clipped = false;
    if delta.is_nan() {
        delta = f64::NAN;
    } else if delta.abs() > cfg.limit || cfg.limit.is_nan() {
        if high_edge {
            clipped = delta > 0.0;
            delta = if clipped {
                cfg.limit
            } else {
                cfg.high_negative
            };
        } else {
            delta = cfg.low_clip[usize::from(delta > 0.0)];
            clipped = delta < 0.0 || delta.is_nan();
        }
    }
    // Keep the explicitly canonical reference NaN through high-edge subtraction.
    let result = if delta.is_nan() {
        f64::NAN
    } else if high_edge {
        f64::from(peak) - delta
    } else {
        f64::from(peak) + delta
    };
    if generic || seam {
        if clipped && seam {
            data[0xd31] = 1;
        }
    } else {
        let opposite = (axis ^ 1) * 0x24;
        let mut total = neighbor + center;
        for offset in [0x178, 0x174, 0x17c] {
            total += f64::from(u32at(data, opposite + offset)).sqrt();
        }
        let mut total = total as u32;
        if ![1, 2].contains(&source[0x2b0]) {
            total = total.wrapping_shl(2);
        }
        let threshold = cfg.thresholds[axis] * f32at(data, 0x100);
        if (total as f32) < threshold {
            data[0xd2e] = 1;
            return Ok(-1.0);
        }
    }
    Ok(result)
}
pub struct Crop<'a> {
    pub topology: Topology<'a>,
    pub axis: u32,
    pub roi: [[u8; 2]; 2],
}
pub fn crop(
    data: &mut [u8; 0xd70],
    source: &[u8; 0x2bd],
    raw: &[u8; 0x600],
    peaks: [u8; 2],
    transmitter: usize,
    cfg: &Crop<'_>,
) -> Result<(), String> {
    if source[0x2bc] == 0 {
        return Ok(());
    }
    if cfg.axis > 1 || transmitter > 1 {
        return Err("invalid stitched axis or transmitter".into());
    }
    let axis = cfg.axis as usize;
    let Some([low, high]) = cfg
        .topology
        .bounds_at(axis, peaks[axis])
        .map_err(|_| "stitched lookup outside region table".to_string())?
    else {
        return Ok(());
    };
    let selector = source[0x2b1 + transmitter * 2 + axis];
    if selector >= 16 {
        return Err("stitched DFT selector outside bounded bank".into());
    }
    let window = usize::from(selector) * 0x30 + if axis == 0 { 0x300 } else { 0 };
    let start = i32::from(raw[window + 0x2c] as i8);
    let end = i32::from(raw[window + 0x2d] as i8);
    if i32::from(cfg.roi[axis][0]) > start || end > i32::from(cfg.roi[axis][1]) {
        return Ok(());
    }
    let (low, high) = (i32::from(low), i32::from(high));
    let (mut begin, mut count) = (0, 0);
    if start <= high && high <= end {
        begin = (high - start + 1) as i8 as i32;
        if begin < 9 {
            count = i32::from((start - high + 7) as u8) + 1;
        }
    } else if low <= end && end <= high {
        count = (low - end + 8).max(0);
    }
    if begin < 0 || count > 9 || begin + count > 9 {
        return Err("stitched crop outside nine-power window".into());
    }
    if count != 0 {
        let base = axis * 0x24 + if transmitter == 0 { 0x1f8 } else { 0x1b0 };
        data[base + begin as usize * 4..base + (begin + count) as usize * 4].fill(0);
    }
    Ok(())
}

pub struct RingFlow {
    pub primary: [[f64; 9]; 2],
    pub alternate: [[f64; 9]; 2],
    pub out: [f64; 2],
    pub tip_delta: [u8; 2],
    pub peak_delta: [u8; 2],
    pub peaks: [u8; 2],
    pub shifts: [i8; 2],
}
pub struct RingInput {
    pub raw: [[u32; 9]; 2],
    pub cleaned: [[u32; 9]; 2],
    pub tip_centers: [i8; 2],
    pub ring_centers: [i8; 2],
    pub near: bool,
    pub border: bool,
    /// Initial ink pass stores both signal vectors in the position object;
    /// the cleaned pass owns separate auxiliary vectors but reads the original object.
    pub object_storage: bool,
}
pub fn ring_centroids(data: &mut [u8; 0xd70], state: &mut RingFlow, input: &RingInput) {
    state.primary = input.raw.map(|a| a.map(|v| f64::from(v).sqrt()));
    state.alternate = input.cleaned.map(|a| a.map(|v| f64::from(v).sqrt()));
    if input.object_storage {
        for axis in 0..2 {
            for i in 0..9 {
                put64(
                    data,
                    0xa10 + axis * 0x48 + i * 8,
                    state.primary[axis][i].to_bits(),
                );
                put64(
                    data,
                    0xaa0 + axis * 0x48 + i * 8,
                    state.alternate[axis][i].to_bits(),
                );
            }
        }
    }
    for axis in 0..2 {
        let signals = state.primary[axis];
        let mut total = (signals[0] + signals[1]) + signals[2];
        let mut maximum = total;
        let mut shift = -3_i32;
        for index in 1..7 {
            total = (signals[index + 2] + total) - signals[index - 1];
            if total > maximum {
                maximum = total;
                shift = index as i32 - 3;
            }
        }
        let ring = i32::from(input.ring_centers[axis]);
        let tip = i32::from(input.tip_centers[axis]);
        let peak = (shift + ring) as u8;
        state.shifts[axis] = shift as i8;
        state.peaks[axis] = peak;
        state.tip_delta[axis] = (tip - ring) as u8;
        state.peak_delta[axis] = (tip - i32::from(peak)) as u8;
        let signed_peak = i32::from(peak as i8);
        let low = i32::from(data[0xd4 + axis * 2]);
        let high = i32::from(data[0xd5 + axis * 2]);
        let outside = signed_peak < low + 2 || signed_peak > high - 2;
        if outside && !input.near && !input.border {
            continue;
        }
        let offset = if outside {
            data[0xd30] = 1;
            0xaa0
        } else {
            0xa10
        };
        let mut value = -1.0;
        if shift.abs() < 3 {
            let powers: [f64; 9] = std::array::from_fn(|i| {
                let v = f64at(data, offset + axis * 0x48 + i * 8);
                v * v
            });
            let first = powers[(shift + 2) as usize];
            let last = powers[(shift + 6) as usize];
            let baseline = if last < first { last } else { first };
            let (mut numerator, mut denominator) = (0.0, 0.0);
            for index in -2..=2 {
                let power = powers[(shift + index + 4) as usize] - baseline;
                numerator += power * f64::from(index);
                denominator += power;
            }
            if denominator != 0.0 {
                value = numerator / denominator + f64::from(peak);
            }
        }
        state.out[axis] = value;
    }
    if input.object_storage {
        for axis in 0..2 {
            put64(data, 0x9e0 + axis * 8, state.out[axis].to_bits());
            data[0x26e + axis] = state.tip_delta[axis];
            data[0x26a + axis] = state.peak_delta[axis];
            data[0x268 + axis] = state.peaks[axis];
            data[0x26c + axis] = state.shifts[axis] as u8;
        }
    }
}

pub struct SeamConfig {
    pub mapping: [[u8; 12]; 2],
    pub limits: [f32; 4],
    pub curves: [[f32; 2]; 2],
    pub exponent: f32,
    pub scales: [f32; 2],
    pub powers: [f32; 2],
}
fn pow(base: f64, exponent: f64) -> Result<f64, String> {
    if base == 0.0 && exponent < 0.0 || base < 0.0 && exponent.fract() != 0.0 {
        return Err("math domain error".into());
    }
    let value = base.powf(exponent);
    if value.is_infinite() && base.is_finite() && exponent.is_finite() {
        return Err("math range error".into());
    }
    Ok(value)
}
pub fn seam(
    data: &mut [u8; 0xd70],
    out: &mut [u8; 0x128],
    source: &[u8; 0x2bd],
    raw: &[u8; 0x600],
    cfg: &SeamConfig,
) -> Result<(), String> {
    if source[0x2bc] == 0 || source[0x2b9] != 0 {
        return Ok(());
    }
    let axis = u32at(data, 0x254) as usize;
    if axis > 1 {
        return Err("invalid seam axis".into());
    }
    let selectors = [source[0x2b1], source[0x2b2]];
    if selectors.iter().any(|v| *v >= 16) {
        return Err("seam DFT selector outside bounded bank".into());
    }
    let windows = std::array::from_fn::<_, 2, _>(|a| {
        usize::from(selectors[a]) * 0x30 + if a == 0 { 0x300 } else { 0 }
    });
    let peaks = windows.map(|w| raw[w + 0x2e] as i8);
    if axis == 0 {
        let value = u32at(out, 0x50);
        put32(out, 0x54, value);
    }
    let peak = peaks[axis];
    let other = peaks[axis ^ 1];
    let edges = [data[0xb74], data[0xb75]];
    if peak < 0 || !edges.contains(&(peak as u8)) {
        data[0xb72] = 0;
        return Ok(());
    }
    let magnitude = |off| {
        let x = i64::from(u16at(raw, windows[axis] + off) as i16);
        let y = i64::from(u16at(raw, windows[axis] + off + 0x12) as i16);
        let power = (x * x + y * y) as i32;
        if power >= 0 {
            f64::from(power as f32).sqrt() as f32
        } else {
            f32::NAN
        }
    };
    let center = magnitude(0x10);
    let (region, first, second) = if peak as u8 == edges[0] {
        (1, center, magnitude(0x12))
    } else {
        (2, magnitude(0xe), center)
    };
    let upper = i16::from(cfg.mapping[axis][region * 3 + 2]) < i16::from(other);
    let previous = data[0xb72] != 0;
    let limit = cfg.limits[usize::from(upper) + usize::from(previous) * 2];
    let inverse = 1.0 / (second + first);
    let maximum = if first <= second { second } else { first };
    if (maximum * inverse).partial_cmp(&limit) != Some(std::cmp::Ordering::Less) && out[0x82] == 0 {
        data[0xb72] = 0;
        return Ok(());
    }
    out[0x82] = 1;
    let first_ratio = first * inverse;
    let choose_first = first_ratio.partial_cmp(&0.5) != Some(std::cmp::Ordering::Less);
    let ratio = if choose_first {
        first_ratio
    } else {
        second * inverse
    };
    let [coefficient, intercept] = cfg.curves[usize::from(!choose_first)];
    let exponent = cfg.exponent;
    if !ratio.is_finite() || !exponent.is_finite() {
        return Err("non-finite seam pow input outside replay math contract".into());
    }
    let power = pow(f64::from(ratio), f64::from(exponent))? as f32;
    let value = (intercept + coefficient * ((ratio * ratio) * power)) as i32;
    let low = i32::from(u16at(data, 0xb76));
    let high = i32::from(u16at(data, 0xb78));
    let value = if value < low {
        low
    } else if high < value {
        high
    } else {
        value
    };
    put32(out, 0x54, value as u32);
    let opposite = axis ^ 1;
    let scale = cfg.scales[opposite];
    if other >= 0 && data[0xd4 + opposite * 2..0xd6 + opposite * 2].contains(&(other as u8)) {
        put32(out, 0x50, ((scale * f32::from(other)) as i32) as u32);
    } else if i32at(data, 0xe8 + opposite * 4) != 4 {
        if u32at(data, 0xf0) > 255 {
            return Err("unbounded seam centroid mode".into());
        }
        let exponent = f64::from(cfg.powers[opposite] * 0.5);
        let mut values = [0.0; 3];
        for (i, v) in values.iter_mut().enumerate() {
            *v = pow(
                f64::from(u32at(data, 0x174 + opposite * 0x24 + i * 4)),
                exponent,
            )?;
        }
        let [left, middle, right] = values;
        let mut floor = if right <= left { right } else { left };
        if middle <= floor {
            floor = middle;
        }
        let denominator = (right - floor) + ((left - floor) + (middle - floor));
        let other = f64::from(other);
        let center = if denominator == 0.0 {
            -1.0
        } else {
            ((right - floor) * (other + 1.0)
                + ((left - floor) * (other - 1.0) + (middle - floor) * other))
                / denominator
        };
        put32(out, 0x50, ((center * f64::from(scale)) as i32) as u32);
    }
    data[0xb72] = 1;
    Ok(())
}
