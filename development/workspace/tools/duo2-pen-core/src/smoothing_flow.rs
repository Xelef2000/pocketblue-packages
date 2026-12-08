//! Full report smoothing over owned filter and angle histories.
use crate::{angles, correction, filter_flow, kalman::Kalman, pressure, snapshot::*};
pub struct State {
    pub data: [u8; 0x258],
    pub kalman: Option<Kalman>,
    pub angles: [angles::Smoother; 2],
}
pub struct Config<'a> {
    pub filter: &'a filter_flow::Config,
    pub settings: &'a [u8; 0x2e8],
    pub jitter_limit: u32,
    pub position_offset: [i32; 2],
}
fn pair(data: &[u8], offset: usize) -> [i32; 2] {
    [i32at(data, offset), i32at(data, offset + 4)]
}
fn pair_put(data: &mut [u8], offset: usize, v: [i32; 2]) {
    put32(data, offset, v[0] as u32);
    put32(data, offset + 4, v[1] as u32);
}
fn divide(a: f64, b: f64) -> f64 {
    if b != 0. {
        a / b
    } else if a == 0. || a.is_nan() {
        f64::NAN
    } else {
        f64::INFINITY.copysign(a * b.signum())
    }
}
pub fn run(
    state: &mut State,
    reports: &mut [[u8; 0xc8]],
    incoming: &[usize],
    aux: &mut [u8; 0x2e],
    cfg: &Config<'_>,
) -> Result<(), String> {
    if reports.len() > 4096 || incoming.len() > 4096 {
        return Err("Invalid smoothing report chain".into());
    }
    let mut seen = std::collections::HashSet::new();
    let first = incoming
        .first()
        .map(|id| reports.get(*id).map(|r| u32at(r, 0xa8)))
        .unwrap_or(Some(0))
        .ok_or("Invalid smoothing report chain")?;
    for &id in incoming {
        if !seen.insert(id) {
            return Err("Invalid smoothing report chain".into());
        }
        let report = reports
            .get_mut(id)
            .ok_or("Invalid smoothing report chain")?;
        let mut count = i32at(&state.data, 0x200);
        if first < 2 {
            if count != 0 {
                put32(aux, 0x29, count as u32);
                aux[0x2d] = 1;
            }
            count = 0;
        } else {
            count = count.wrapping_add(1);
        }
        put32(&mut state.data, 0x200, count as u32);
        let category = u32at(report, 0xa8);
        if category != 0 {
            let original: [u8; 8] = report[..8].try_into().unwrap();
            let filtered =
                filter_flow::run(&mut state.data, report, aux, &mut state.kalman, cfg.filter)?;
            let xy = filtered.map(|v| (v + 0.5) as u64 as u32 as i32);
            pair_put(report, 0, xy);
            state.data[0xa8..0xb0].copy_from_slice(&report[0x8c..0x94]);
            let counter = report[8];
            let dt = counter.wrapping_sub(state.data[0xb1]);
            let history = u64at(&state.data, 0x230);
            let previous = [f64at(&state.data, 0x220), f64at(&state.data, 0x228)];
            if history >= 2 {
                let a = previous[0] - f64at(&state.data, 0x210);
                let b = previous[1] - f64at(&state.data, 0x218);
                let c = filtered[0] - previous[0];
                let d = filtered[1] - previous[1];
                let cosine = divide(c * a + d * b, ((c * c + d * d) * (a * a + b * b)).sqrt());
                put64(aux, 9, cosine.to_bits());
                aux[17] = 1;
            }
            for a in 0..2 {
                put64(&mut state.data, 0x210 + a * 8, previous[a].to_bits());
                put64(&mut state.data, 0x220 + a * 8, filtered[a].to_bits());
            }
            put64(&mut state.data, 0x230, history.wrapping_add(1));
            let prior = pair(&state.data, 0x18);
            for a in 0..2 {
                let velocity = divide(
                    f64::from(xy[a].wrapping_sub(prior[a]) as f32),
                    f64::from(dt),
                ) as f32;
                put32(&mut state.data, 0x30 + a * 4, velocity.to_bits());
            }
            pair_put(&mut state.data, 0x18, xy);
            if category > 5 {
                return Err("invalid smoothing track category".into());
            }
            let mut offset = correction::Offset {
                offset: [f32at(&state.data, 0x24), f32at(&state.data, 0x28)],
                valid: state.data[0x2c] != 0,
                pending_reset: state.data[0xb8] != 0,
            };
            let corrected = offset.update(
                f32at(cfg.settings, 0x2cc),
                pair(report, 0),
                pair(report, 0x24),
                category as u8,
                report[0xb6] != 0,
                report[0xb7] != 0,
                report[0xb8] != 0,
                u32at(report, 0xb0),
            )?;
            for a in 0..2 {
                put32(&mut state.data, 0x24 + a * 4, offset.offset[a].to_bits());
            }
            state.data[0x2c] = u8::from(offset.valid);
            state.data[0xb8] = u8::from(offset.pending_reset);
            pair_put(report, 0, corrected);
            let mut jitter = correction::Jitter {
                anchor: pair(&state.data, 0x238),
                candidate: pair(&state.data, 0x240),
                count: u32at(&state.data, 0x248),
                active: state.data[0x24c] != 0,
            };
            let prior_category = u32at(&state.data, 0xa4);
            if prior_category > 5 {
                return Err("invalid smoothing prior category".into());
            }
            let thresholds: [u32; 4] = std::array::from_fn(|i| u32at(cfg.settings, 0x294 + i * 12));
            let (corrected, remaining) = jitter.update(
                &thresholds,
                cfg.jitter_limit,
                pair(report, 0),
                prior_category as u8,
                category as u8,
                report[0xac] as usize,
                state.data[0xb0],
            )?;
            pair_put(&mut state.data, 0x238, jitter.anchor);
            pair_put(&mut state.data, 0x240, jitter.candidate);
            put32(&mut state.data, 0x248, jitter.count);
            state.data[0x24c] = u8::from(jitter.active);
            state.data[0xb0] = remaining;
            report[0xbd] = u8::from(jitter.active);
            pair_put(report, 0, corrected);
            state.data[0xb1] = counter;
            report[0x2c..0x34].copy_from_slice(&original);
            for (a, angle) in state.angles.iter_mut().enumerate() {
                let base = 0x38 + a * 0x30;
                angle.remaining = u16at(&state.data, base);
                angle.previous_unwrapped = f64at(&state.data, base + 8);
                angle.previous_output = u16at(&state.data, base + 0x28);
                let value = angle.update(
                    u16at(report, 0x84 + a * 2),
                    category as u8,
                    u16at(cfg.settings, 0x2de + a * 2),
                )?;
                put16(&mut state.data, base, angle.remaining);
                put64(
                    &mut state.data,
                    base + 8,
                    angle.previous_unwrapped.to_bits(),
                );
                put16(&mut state.data, base + 0x28, angle.previous_output);
                put16(report, 0x84 + a * 2, value);
            }
            if u16at(report, 0x84) == 65535 {
                put16(report, 0x86, 65535);
            }
            let mut pressure =
                pressure::Smoother::new(f32at(cfg.settings, 0x2d0), u16at(cfg.settings, 0x2dc))?;
            pressure.previous = u16at(&state.data, 0x20);
            let value = pressure.update(u16at(report, 0x88), category);
            put16(&mut state.data, 0x20, pressure.previous);
            put16(report, 0x88, value);
            let xy = pair(report, 0);
            pair_put(
                report,
                0,
                std::array::from_fn(|a| xy[a].wrapping_add(cfg.position_offset[a])),
            );
        }
        put32(&mut state.data, 0xa4, category);
    }
    pair_put(
        aux,
        1,
        [
            f32at(&state.data, 0x24) as i32,
            f32at(&state.data, 0x28) as i32,
        ],
    );
    aux[0] = state.data[0x2c];
    Ok(())
}
