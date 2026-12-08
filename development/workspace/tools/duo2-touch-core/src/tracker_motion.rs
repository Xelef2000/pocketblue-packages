//! Matched report ingestion, velocity prediction and covariance update.
use crate::detection::{float, put16, putf, u16at, u32at};
use crate::tracker_store::{Record, Report, Store};
pub fn root(value: f32) -> f32 {
    let bits = value.to_bits() as i32;
    let estimate = f32::from_bits(0x5f3759dfu32.wrapping_sub((bits >> 1) as u32));
    let correction = ((value * (-0.5)) * estimate) * estimate;
    (estimate * value) * (correction + 1.5)
}
fn distance(a: [f32; 2], b: [f32; 2]) -> f32 {
    let dx = a[0] - b[0];
    let dy = a[1] - b[1];
    root(dx * dx + dy * dy)
}
fn pair(t: &Record, offset: usize) -> [f32; 2] {
    [float(t, offset), float(t, offset + 4)]
}
fn putpair(t: &mut Record, offset: usize, v: [f32; 2]) {
    putf(t, offset, v[0]);
    putf(t, offset + 4, v[1]);
}
pub fn bucket(
    mut counter: u8,
    mut first: f32,
    mut second: f32,
    distance: f32,
    period: u8,
    half: u8,
) -> (u8, f32, f32, f32) {
    counter = counter.wrapping_add(1);
    if counter == half {
        first = 0.;
    }
    if counter == period {
        second = 0.;
        counter = 0;
    }
    if first < distance {
        first = distance;
    }
    if second < distance {
        second = distance;
    }
    (
        counter,
        first,
        second,
        if counter < half { first } else { second },
    )
}
#[derive(Clone)]
pub struct Reported {
    pub initial_threshold: f32,
    pub previous_source: u8,
    pub bounds: [f32; 2],
    pub edge_scale: f32,
    pub noise: u8,
    pub noise_threshold: f32,
    pub direct_threshold: f32,
}
#[derive(Clone)]
pub struct Profile {
    pub size_limit: u16,
    pub streak_limit: u8,
    pub size_weight: f32,
    pub size_smoothing: u8,
    pub velocity_period: u8,
    pub velocity_half_period: u8,
    pub separation_limit: u8,
    pub iir_configured: u8,
    pub iir_velocity_limit: f32,
    pub iir_initial_alpha: f32,
    pub iir_decay: f32,
    pub reported: Reported,
}
pub fn prefix(
    store: &mut Store,
    index: usize,
    r: &Report,
    p: &Profile,
    interval: f32,
) -> Result<(Report, f32, f32), &'static str> {
    let previous = store.records[index];
    let t = &mut store.records[index];
    let mut incoming = *r;
    t[0x30..0x38].copy_from_slice(&previous[0x28..0x30]);
    t[0x28..0x30].copy_from_slice(&previous[0x38..0x40]);
    t[0x38..0x48].copy_from_slice(&r[..16]);
    t[0x156] = r[0x30];
    t[0x109] = 0;
    let size = u16at(r, 0x22);
    if size > p.size_limit {
        t[0x10a] = 0;
    } else {
        t[0x10a] = previous[0x10a].saturating_add(1);
        t[0x109] = u8::from(previous[0x10a] == 255 || t[0x10a] >= p.streak_limit);
    }
    incoming[0x2c] = 1;
    t[0x108] = 1;
    t[0x143] = r[0x2a];
    if r[0x30] == 1 {
        let sizes = [
            u16at(r, 0x1c).wrapping_sub(u16at(r, 0x18)).wrapping_add(1),
            u16at(r, 0x1e).wrapping_sub(u16at(r, 0x1a)).wrapping_add(1),
        ];
        for (i, size) in sizes.into_iter().enumerate() {
            let measured = size as f32;
            let value = if p.size_smoothing != 0 {
                measured * p.size_weight + float(&previous, 0x50 + i * 4) * (1. - p.size_weight)
            } else {
                measured
            };
            putf(t, 0x50 + i * 4, value);
        }
    }
    for (offset, axis, minimum) in [
        (0x1d8, 0, true),
        (0x1dc, 1, true),
        (0x1e0, 0, false),
        (0x1e4, 1, false),
    ] {
        let old = float(&previous, offset);
        let new = float(r, axis * 4);
        if !(if minimum { old < new } else { old > new }) {
            t[offset..offset + 4].copy_from_slice(&r[axis * 4..axis * 4 + 4]);
        }
    }
    t[0x8a..0x8c].copy_from_slice(&r[0x24..0x26]);
    let status = u32at(t, 0xd4);
    let current = pair(t, 0x38);
    let predicted = pair(t, 0x20);
    let error = if status == 1 {
        0.
    } else {
        distance(current, predicted)
    };
    let error_delta = error - float(t, 0xf4);
    putf(t, 0xf4, error);
    let denominator = interval + if status == 3 { float(t, 0x144) } else { 0. };
    if denominator <= 0. {
        return Err("Nonpositive motion interval");
    }
    let length = distance(current, pair(t, 0x28));
    let dy = current[1] - float(t, 0x2c);
    let vertical = if dy < 0. { -dy } else { dy };
    putpair(t, 0x48, [length / denominator, vertical / denominator]);
    let (counter, first, second, selected) = bucket(
        t[0xd0],
        float(t, 0x80),
        float(t, 0x84),
        length,
        p.velocity_period,
        p.velocity_half_period,
    );
    t[0xd0] = counter;
    putf(t, 0x7c, selected);
    putf(t, 0x80, first);
    putf(t, 0x84, second);
    t[0x104] = 0;
    putf(t, 0x144, 0.);
    let target = if r[0x26] == 3 && r[0x2e] != 0 { 3 } else { 1 };
    if matches!(t[0x107], 1 | 3) {
        if t[0x107] == target {
            t[0x10b] = 0;
        } else {
            t[0x10b] = t[0x10b].wrapping_add(1);
            if t[0x10b] >= p.separation_limit {
                t[0x107] = target;
                t[0x10b] = 0;
            }
        }
    }
    let age = u32at(t, 0x150) as f32;
    let area = u16at(r, 0x22);
    let average = (float(t, 0x100) * (age + 1.) + area as f32) / (age + 2.);
    putf(t, 0x100, average);
    put16(t, 0xfc, area);
    if p.iir_configured == 0 {
        t[0x15a] = 0;
    } else if float(t, 0x58).abs() <= p.iir_velocity_limit
        && float(t, 0x5c).abs() <= p.iir_velocity_limit
        && (p.reported.noise == 1 || t[0x107] == 3)
    {
        t[0x15a] = 1;
        putf(t, 0x15c, p.iir_initial_alpha);
    } else if t[0x15a] == 1 {
        let alpha = float(t, 0x15c) - p.iir_decay;
        t[0x15a] = u8::from(alpha > 0.);
        putf(t, 0x15c, alpha);
    }
    let c = &p.reported;
    if status == 1 {
        let mut threshold = c.initial_threshold;
        if c.previous_source == 1
            || current
                .iter()
                .zip(c.bounds)
                .any(|(v, limit)| *v == 0. || *v == limit)
        {
            threshold *= c.edge_scale;
        }
        if c.noise != 0 {
            threshold = c.noise_threshold;
        }
        let velocity = if distance(current, pair(t, 0x18)) >= threshold {
            if interval <= 0. {
                return Err("Nonpositive initial interval");
            }
            let inverse = 1. / interval;
            std::array::from_fn(|i| (current[i] - float(t, 0x18 + i * 4)) * inverse)
        } else {
            [0.; 2]
        };
        putpair(t, 0x18, current);
        putpair(t, 0x20, current);
        putpair(t, 0x58, velocity);
        t[0x10c] = t[0x10c].wrapping_add(1);
        t[0xd8] = 1;
    } else {
        let delta = [current[0] - predicted[0], current[1] - predicted[1]];
        let old_velocity = pair(t, 0x58);
        let direct = status == 3 && old_velocity.iter().all(|v| v.abs() >= c.direct_threshold);
        let reported = std::array::from_fn(|i| {
            let mut v = if direct {
                current[i]
            } else {
                predicted[i] + float(t, 0x60 + i * 4) * delta[i]
            };
            if v < 0. {
                v = 0.;
            }
            if v > c.bounds[i] {
                v = c.bounds[i];
            }
            v
        });
        let velocity = std::array::from_fn(|i| old_velocity[i] + float(t, 0x68 + i * 4) * delta[i]);
        putpair(t, 0x18, reported);
        putpair(t, 0x58, velocity);
        if t[0x10c] < 254 {
            t[0x10c] += 1;
        }
        t[0xd8] = 0;
    }
    Ok((incoming, error_delta, error))
}
pub fn coordinate_iir(current: [f32; 2], previous: [f32; 2], alpha: f32, enabled: u8) -> [f32; 2] {
    if enabled != 1 {
        return current;
    }
    std::array::from_fn(|i| {
        ((current[i] as f64) * (1. - alpha as f64) + (previous[i] * alpha) as f64) as f32
    })
}
#[derive(Clone)]
pub struct Kalman {
    pub period: u8,
    pub half_period: u8,
    pub speed_thresholds: [f32; 10],
    pub snr_thresholds: [u16; 10],
    pub process_variances: [f32; 10],
    pub measurements: [[f32; 10]; 2],
    pub single_measurement: f32,
    pub separation_floor: f32,
    pub single_snr: u16,
    pub region_mode: u8,
    pub row_map: Vec<u8>,
}
pub type CovarianceUpdate = ([f32; 4], [f32; 2], [f32; 4]);
pub fn covariance(
    prior: [f32; 4],
    interval: f32,
    q: f32,
    measurement: f32,
) -> Result<CovarianceUpdate, &'static str> {
    let [a, b, c, d] = prior;
    let dt2 = interval * interval;
    let p00 = (dt2 * d + (a + (c + b) * interval)) + ((dt2 * dt2) * 0.25) * q;
    let cross = ((dt2 * interval) * 0.5) * q;
    let p10 = (c + d * interval) + cross;
    let p01 = (b + d * interval) + cross;
    let p11 = d + dt2 * q;
    let denominator = p00 + measurement;
    if denominator == 0. {
        return Err("Zero Kalman innovation variance");
    }
    let kg = p00 / denominator;
    let kv = p10 / (measurement + p00);
    let complement = 1. - kg;
    Ok((
        [p00, p01, p10, p11],
        [kg, kv],
        [
            complement * p00,
            complement * p01,
            p10 - p00 * kv,
            p11 - p01 * kv,
        ],
    ))
}
#[allow(clippy::too_many_arguments)]
pub fn kalman(
    store: &mut Store,
    index: usize,
    p: &Kalman,
    interval: f32,
    source: u8,
    thresholds: &[f32],
    snrs: &[u16],
    count: usize,
) -> Result<(usize, usize), &'static str> {
    let t = &mut store.records[index];
    let (counter, first, second, selected) = bucket(
        t[0xd9],
        float(t, 0x74),
        float(t, 0x78),
        float(t, 0x48),
        p.period,
        p.half_period,
    );
    t[0xd9] = counter;
    putf(t, 0x70, selected);
    putf(t, 0x74, first);
    putf(t, 0x78, second);
    let snr = if source == 1 {
        p.single_snr
    } else {
        let row = if matches!(p.region_mode, 0 | 2) {
            if count > 255 || thresholds.len() < count.saturating_sub(1) {
                return Err("Invalid regional thresholds");
            }
            (0..count.saturating_sub(1))
                .find(|i| float(t, 0x3c) > thresholds[*i])
                .unwrap_or(count.saturating_sub(1))
        } else {
            let rounded = float(t, 0x44) + 0.5;
            if !rounded.is_finite() {
                return Err("Nonfinite SNR coordinate");
            }
            let index = rounded.trunc() as i64;
            if index < 0 {
                return Err("Negative SNR row");
            }
            *p.row_map.get(index as usize).ok_or("SNR row outside map")? as usize
        };
        *snrs.get(row).ok_or("Missing regional SNR")?
    };
    put16(t, 0x88, snr);
    let velocity = p
        .speed_thresholds
        .iter()
        .position(|v| selected <= *v)
        .unwrap_or(9);
    let noise = if source == 0 {
        p.snr_thresholds.iter().position(|v| snr <= *v).unwrap_or(9)
    } else {
        9
    };
    t[0x8c] = velocity as u8;
    t[0x8d] = noise as u8;
    let process = p.process_variances[velocity];
    if t[0xda] != 1 {
        let dt2 = interval * interval;
        let diagonal = (((dt2 * dt2) * 0.25) * 10.) * process;
        let cross = (((interval * dt2) * 0.5) * 10.) * process;
        let vel = (dt2 * 10.) * process;
        for axis in 0..2 {
            for (i, v) in [diagonal, cross, cross, vel].into_iter().enumerate() {
                putf(t, 0xb0 + axis * 16 + i * 4, v);
            }
        }
        t[0xda] = 1;
    }
    for axis in 0..2 {
        let mut measurement = if source == 1 {
            p.single_measurement
        } else {
            p.measurements[axis][noise]
        };
        if source != 1 && t[0x107] == 3 && measurement < p.separation_floor {
            measurement = p.separation_floor;
        }
        let prior = std::array::from_fn(|i| float(t, 0xb0 + axis * 16 + i * 4));
        let (predicted, gains, posterior) = covariance(prior, interval, process, measurement)?;
        for (i, v) in predicted.into_iter().enumerate() {
            putf(t, 0x90 + axis * 16 + i * 4, v);
        }
        putf(t, 0x60 + axis * 4, gains[0]);
        putf(t, 0x68 + axis * 4, gains[1]);
        for (i, v) in posterior.into_iter().enumerate() {
            putf(t, 0xb0 + axis * 16 + i * 4, v);
        }
    }
    Ok((velocity, noise))
}
