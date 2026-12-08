//! Ring centroids and centroid-derived tilt with explicit device geometry.
use crate::{snapshot::*, tip};
pub fn ring_centroid(data: &mut [u8; 0xd70], axis: usize, peak: u8) -> Result<(), String> {
    if axis > 1 {
        return Err("ring centroid axis outside bounded object".into());
    }
    let delta = data[0x26c + axis] as i8 as i32;
    let antenna = (delta + i32::from(peak)) as u8;
    let low = data[0xd4 + axis * 2];
    let high = data[0xd5 + axis * 2];
    let mut result = -1.0;
    let window = if antenna == high {
        Some(((delta + 2) as u8, antenna.wrapping_sub(1)))
    } else if antenna == low {
        Some(((delta + 4) as u8, antenna.wrapping_add(1)))
    } else if i32::from(antenna) == i32::from(high) - 1 || i32::from(antenna) == i32::from(low) + 1
    {
        Some(((delta + 3) as u8, antenna))
    } else {
        None
    };
    if let Some((start, center)) = window {
        if start <= 6 {
            let off = 0x120 + axis * 0x24 + usize::from(start) * 4;
            let [left, middle, right] = [0, 4, 8].map(|i| f64::from(u32at(data, off + i)));
            let baseline = left.min(right).min(middle);
            let (left, middle, right) = (left - baseline, middle - baseline, right - baseline);
            let denominator = (right + left) + middle;
            if denominator != 0.0 {
                let c = f64::from(center as i8);
                result = ((right * (c + 1.0) + left * (c - 1.0)) + middle * c) / denominator;
            }
        }
    } else if ((delta + 2) as u8) < 5 {
        let powers: [f64; 9] = std::array::from_fn(|i| {
            let v = f64at(data, 0xa10 + axis * 0x48 + i * 8);
            v * v
        });
        let first = powers[(delta + 2) as usize];
        let last = powers[(delta + 6) as usize];
        let baseline = if last <= first { last } else { first };
        let (mut numerator, mut denominator) = (0.0, 0.0);
        for offset in -2..=2 {
            let value = powers[(delta + offset + 4) as usize] - baseline;
            numerator += value * f64::from(offset);
            denominator += value;
        }
        if denominator != 0.0 {
            result = numerator / denominator + f64::from(antenna);
        }
    }
    put64(data, 0x9e0 + axis * 8, result.to_bits());
    Ok(())
}
pub struct Geometry {
    pub ring_margin: f32,
    pub tip_margin: f32,
    pub scales: [f32; 2],
    pub epsilon: f64,
    pub degrees: f64,
}
pub fn centroid(
    data: &mut [u8; 0xd70],
    out: &mut [u8; 0x64],
    peaks: [u8; 2],
    position: [f64; 2],
    cfg: &Geometry,
) -> Result<(), String> {
    if data[0x26c..0x26e]
        .iter()
        .any(|v| i16::from(*v as i8).abs() >= 3)
    {
        put64(data, 0x9e0, (-1.0f64).to_bits());
        put64(data, 0x9e8, (-1.0f64).to_bits());
        return Ok(());
    }
    for (axis, peak) in peaks.into_iter().enumerate() {
        ring_centroid(data, axis, peak)?;
    }
    let ring = [f64at(data, 0x9e0), f64at(data, 0x9e8)];
    if ring.contains(&-1.0) {
        return Ok(());
    }
    let outside_ring = (0..2).any(|a| {
        ring[a] <= f64::from(f32::from(data[0xd4 + a * 2]) + cfg.ring_margin)
            || ring[a].partial_cmp(&f64::from(f32::from(data[0xd5 + a * 2]) - cfg.ring_margin))
                != Some(std::cmp::Ordering::Less)
    });
    if outside_ring
        && (0..2).any(|a| {
            f64::from(f32::from(data[0xd4 + a * 2]) + cfg.tip_margin).partial_cmp(&position[a])
                != Some(std::cmp::Ordering::Less)
                || f64::from(f32::from(data[0xd5 + a * 2]) - cfg.tip_margin) <= position[a]
        })
    {
        return Ok(());
    }
    let mut dx = (ring[0] - position[0]) * f64::from(cfg.scales[0]);
    let mut dy = (ring[1] - position[1]) * f64::from(cfg.scales[1]);
    let mut distance = (dx * dx + dy * dy).sqrt();
    if distance.is_nan() || distance < cfg.epsilon {
        distance = cfg.epsilon;
    }
    let argument = distance * f64::from(f32at(data, 0x18));
    let tilt = if argument <= 1.0 {
        if argument < -1.0 {
            return Err("math domain error".into());
        }
        let angle = argument.asin() * cfg.degrees;
        if angle >= 0.0 {
            (angle.min(80.0) * 100.0) as u16
        } else {
            0
        }
    } else {
        8000
    };
    put16(out, 0x60, tilt);
    if data[0xb6e] != 0 {
        dx = -dx;
    }
    if data[0xb6f] == 0 {
        dy = -dy;
    }
    let azimuth = (tip::bearing(f64::from(dx as f32), f64::from(dy as f32))? * 100.0) as u16;
    put16(out, 0x62, azimuth);
    Ok(())
}

pub struct Models<'a> {
    pub outer_present: bool,
    pub vendor_present: bool,
    pub programs: [Option<&'a crate::Program>; 2],
}
pub fn ring_distance(
    data: &mut [u8; 0xd70],
    source: &[u8; 0x2c9],
    aux: &mut [u8; 0xe78],
    output: &mut [u64; 2],
    models: &Models<'_>,
) -> Result<bool, String> {
    if ![1, 2].contains(&source[0x2b0])
        || f64at(aux, 0xbb8) == -1.0
        || [u32at(aux, 0xe44), u32at(aux, 0xe48)] != [2, 2]
    {
        return Ok(false);
    }
    let values = if (source[0x2ba] != 0 || source[0x2bb] != 0) && aux[0xe6b] != 0 {
        [-f64at(aux, 0xbb8), -f64at(aux, 0xc28)]
    } else {
        let mut predictions = [0.0; 2];
        for (axis, prediction) in predictions.iter_mut().enumerate() {
            let base = 0xb90 + axis * 0xc8;
            for i in 0..25 {
                put32(data, base + i * 8, u32::MAX);
            }
            let offsets = [
                0xb58 + axis * 0x70,
                0xb60 + axis * 0x70,
                0xb70 + axis * 0x70,
                0xb78 + axis * 0x70,
                0xb90 + axis * 0x70,
                0xb98 + axis * 0x70,
                0xba8 + axis * 0x70,
                0xbb0 + axis * 0x70,
                0xc30,
                0xc38,
            ];
            for (i, off) in offsets.into_iter().enumerate() {
                put64(data, base + i * 8, u64at(aux, off));
            }
            if !models.outer_present {
                return Err("ring distance model map is not initialized".into());
            }
            if !models.vendor_present {
                return Err("ring distance vendor map is not initialized".into());
            }
            let program =
                models.programs[axis].ok_or("ring distance predictor not reconstructed")?;
            let vector = std::array::from_fn(|i| u64at(data, base + i * 8));
            let bits = program.evaluate(&vector)?;
            put64(aux, 0xe30 + axis * 8, bits);
            *prediction = f64::from_bits(bits);
        }
        [
            predictions[0] - f64at(aux, 0xbb8),
            predictions[1] - f64at(aux, 0xc28),
        ]
    };
    *output = values.map(f64::to_bits);
    Ok(true)
}
pub struct ModelGeometry {
    pub geometry: Geometry,
    pub negative_epsilon: f64,
    pub enabled: bool,
}
#[allow(clippy::too_many_arguments)]
pub fn run(
    data: &mut [u8; 0xd70],
    source: &[u8; 0x2c9],
    aux: &mut [u8; 0xe78],
    out: &mut [u8; 0x64],
    scratch: &mut [u64; 2],
    peaks: [u8; 2],
    position: [f64; 2],
    cfg: &ModelGeometry,
    models: &Models<'_>,
) -> Result<(), String> {
    let states = [u32at(data, 0xe8), u32at(data, 0xec)];
    let valid = data[0xd2f] != 0 && data[0xd30] == 0;
    if states.iter().any(|s| [1, 4].contains(s)) && [1, 2].contains(&source[0x2b0]) && valid {
        return centroid(data, out, peaks, position, &cfg.geometry);
    }
    if states != [2, 2] || !valid {
        put64(data, 0x9e0, (-1.0f64).to_bits());
        put64(data, 0x9e8, (-1.0f64).to_bits());
        return Ok(());
    }
    if !cfg.enabled || !models.outer_present || !models.vendor_present {
        return centroid(data, out, peaks, position, &cfg.geometry);
    }
    *scratch = [0; 2];
    if !ring_distance(data, source, aux, scratch, models)? {
        return Ok(());
    }
    let [mut dx, mut dy] = scratch.map(f64::from_bits);
    let [sx, sy] = cfg.geometry.scales.map(f64::from);
    let epsilon = cfg.geometry.epsilon;
    let (a, b) = (dx * sx, dy * sy);
    let mut distance = (a * a + b * b).sqrt();
    if distance.is_nan() || distance < epsilon {
        distance = epsilon;
    }
    let argument = distance * f64::from(f32at(data, 0x18));
    let tilt = if argument <= 1.0 {
        if argument < -1.0 {
            return Err("math domain error".into());
        }
        let angle = argument.asin() * cfg.geometry.degrees;
        if angle >= 0.0 {
            angle.min(80.0)
        } else {
            0.0
        }
    } else {
        80.0
    };
    put16(out, 0x60, (tilt * 100.0 + 0.5) as u16);
    if dx < 0.0 {
        dx = dx.min(cfg.negative_epsilon);
    } else if dx >= 0.0 && dx < epsilon {
        dx = epsilon;
    }
    if data[0xb6e] != 0 {
        dx = -dx;
    }
    if data[0xb6f] == 0 {
        dy = -dy;
    }
    let mut angle = (dy * sy).atan2(dx * sx) * cfg.geometry.degrees;
    if angle.partial_cmp(&0.0) != Some(std::cmp::Ordering::Greater) && angle != 0.0 {
        angle += 360.0;
    }
    if !angle.is_finite() {
        return Err("cannot convert float NaN to integer".into());
    }
    put16(out, 0x62, (angle * 100.0 + 0.5) as u16);
    Ok(())
}
