//! Full matched-track update from ingestion through history, filters and eligibility.
use crate::detection::{float, put32, putf, u16at, u32at};
use crate::{
    tracker_filters as filters, tracker_motion as motion,
    tracker_store::{Report, Store},
    transition::inside,
};
#[derive(Clone)]
pub struct MatchLimits {
    pub table: [[f32; 2]; 4],
    pub fallback: f32,
    pub separation_extra: f32,
    pub new_extra: f32,
    pub stationary_noise: f32,
    pub stationary: f32,
    pub noise: u8,
    pub error_threshold: f32,
    pub speed_threshold: f32,
    pub speed_extra: f32,
    pub noise_extra: f32,
    pub width: f32,
    pub height: f32,
    pub edge_duration: u8,
    pub edge_extra: f32,
    pub maximum: f32,
    pub minimum_duration: u8,
    pub minimum: f32,
}
#[derive(Clone)]
pub struct Profile {
    pub motion: motion::Profile,
    pub history: filters::History,
    pub jitter: filters::Jitter,
    pub kalman: motion::Kalman,
    pub match_limits: MatchLimits,
    pub source_delays: [u32; 2],
    pub noise_delay: u32,
    pub virtual_region: Option<[f32; 5]>,
}
pub struct Frame<'a> {
    pub interval: f32,
    pub source: u8,
    pub special: u8,
    pub region: u8,
    pub gate: u8,
    pub irregular: u8,
    pub thresholds: &'a [f32],
    pub snrs: &'a [u16],
    pub count: usize,
}
fn radius(t: &[u8], c: &MatchLimits, delta: f32, error: f32, source: u8) -> (f32, u8) {
    let bucket = c.table.iter().position(|v| float(t, 0x7c) <= v[0]);
    let mut radius = bucket.map(|i| c.table[i][1]).unwrap_or(c.fallback) + error;
    let status = u32at(t, 0xd4);
    if t[0x107] == 3 {
        radius += c.separation_extra;
    }
    if status == 1 {
        radius += c.new_extra;
        if float(t, 0x58) == 0. && float(t, 0x5c) == 0. {
            radius += if c.noise == 1 {
                c.stationary_noise
            } else {
                c.stationary
            };
        }
    }
    if delta.abs() >= c.error_threshold {
        radius += delta.abs() * 3.;
    }
    if source == 0 {
        if float(t, 0x4c) > c.speed_threshold {
            radius += c.speed_extra;
        }
        if c.noise == 1 {
            radius += c.noise_extra;
        }
    }
    let x = float(t, 0x28);
    let y = float(t, 0x2c);
    let edge = x == 0. || y == 0. || x == c.width || y == c.height;
    let mut counter = t[0x140];
    if t[0x10d] != 3 || (status == 1 && edge) {
        counter = c.edge_duration;
    }
    if counter != 0 {
        radius += c.edge_extra;
        if status == 1 || !edge {
            counter = counter.wrapping_sub(1);
        }
    }
    if radius > c.maximum {
        radius = c.maximum;
    }
    let duration = c
        .minimum_duration
        .wrapping_add(if float(t, 0x100) > 9. { 15 } else { 0 });
    if radius < c.minimum && u32at(t, 0x150) < duration as u32 {
        radius = c.minimum;
    }
    (radius, counter)
}
pub fn update(
    store: &mut Store,
    index: usize,
    report: &Report,
    p: &Profile,
    f: &Frame<'_>,
) -> Result<(Report, &'static str), &'static str> {
    let (incoming, delta, error) = motion::prefix(store, index, report, &p.motion, f.interval)?;
    if store.status(index) == 1 && store.records[index][0x10d] != 3 {
        filters::history(store, index, &p.history, f.source, f.special, f.irregular)?;
    }
    {
        let t = &mut store.records[index];
        let (r, c) = radius(t, &p.match_limits, delta, error, f.source);
        putf(t, 0xf8, r);
        t[0x140] = c;
        let position = motion::coordinate_iir(
            [float(t, 0x18), float(t, 0x1c)],
            [float(t, 0x168), float(t, 0x16c)],
            float(t, 0x15c),
            t[0x15a],
        );
        for (offset, v) in [
            (0x160, position[0]),
            (0x164, position[1]),
            (0x168, position[0]),
            (0x16c, position[1]),
        ] {
            putf(t, offset, v);
        }
    }
    if p.jitter.enabled == 1 && store.status(index) != 1 {
        filters::jitter(store, index, &p.jitter, f.source)?;
    } else {
        let t = &mut store.records[index];
        t.copy_within(0x160..0x168, 0);
    }
    motion::kalman(
        store,
        index,
        &p.kalman,
        f.interval,
        f.source,
        f.thresholds,
        f.snrs,
        f.count,
    )?;
    let t = &mut store.records[index];
    if t[0x10d] != 2 {
        put32(t, 0xd4, 2);
        t[0xdb] = 0;
    }
    let age = u32at(t, 0x150);
    let mut reason = if p.motion.reported.noise == 1 && age < p.noise_delay {
        "noise-delay"
    } else if f.gate == 1 && age < p.source_delays[usize::from(f.region == 1)] {
        "source-delay"
    } else if t[0x156] == 0 && u32at(t, 0x14c) == 0 {
        "invalid"
    } else {
        "accepted"
    };
    let enabled = u8::from(reason == "accepted");
    let mut pending = t[0x154];
    if pending != 0 && enabled != 0 && !(u32at(t, 0xd4) == 1 && t[0x10d] == 2) {
        if incoming[0x26] == 8 && age < 2 {
            reason = "kind-delay";
        } else if inside([float(t, 0x40), float(t, 0x44)], p.virtual_region)
            && (f.source == 1 || f.special == 1)
            && age < 3
        {
            reason = "virtual-delay";
        } else {
            pending = 0;
        }
    }
    t[0x155] = enabled;
    t[0x154] = pending;
    put32(t, 0x150, age.wrapping_add(1));
    Ok((incoming, reason))
}
#[derive(Clone)]
pub struct Closure {
    pub width: f32,
    pub height: f32,
    pub high_noise: u8,
    pub small_limit: u8,
    pub noise_limit: u8,
    pub fast_threshold: f32,
    pub fast_limit: u8,
    pub radius_step: f32,
}
pub struct CloseFrame {
    pub source: u8,
    pub noise: u8,
    pub delta: f32,
}
pub fn close_one(
    store: &mut Store,
    index: usize,
    c: &Closure,
    f: &CloseFrame,
    previous_source: u8,
) -> (bool, &'static str) {
    let t = store.records[index];
    let status = u32at(&t, 0xd4);
    if status == 1 {
        store.set_status(index, 5, previous_source);
        store.active = store.active.wrapping_sub(1);
        return (true, "state-one");
    }
    let x = float(&t, 0x20);
    let y = float(&t, 0x24);
    let inside = !(x <= 0. || c.width <= x || y <= 0.) && y < c.height;
    let missed = t[0x104];
    let high = c.high_noise == 1;
    store.records[index][0x108] = 1;
    let reason = if t[0x188] != 0 && inside && missed < 10 {
        Some("special")
    } else if f.source != 0 && missed <= if high { 6 } else { 2 } {
        Some("source-grace")
    } else if t[0x109] != 0
        && missed < c.small_limit
        && inside
        && (store.active > 1 || u16at(&t, 0xf2) > 5)
    {
        Some("small")
    } else if high && inside && missed < c.noise_limit {
        Some("noise")
    } else if store.active == 1
        && f.source == 0
        && (high || f.noise == 1)
        && float(&t, 0x70).partial_cmp(&c.fast_threshold) != Some(std::cmp::Ordering::Less)
        && inside
        && missed < c.fast_limit
    {
        Some("fast")
    } else if missed == 0 && t[0x106] != 255 {
        Some("matched")
    } else if t[0x10d] == 1 && !store.histories[index].is_empty() {
        Some("history")
    } else {
        None
    };
    if let Some(reason) = reason {
        let t = &mut store.records[index];
        put32(t, 0xd4, 3);
        t[0x104] = missed.wrapping_add(1);
        t[0xdb] = t[0xdb].wrapping_add(1);
        let elapsed = f.delta + float(t, 0x144);
        let radius = c.radius_step + float(t, 0xf8);
        putf(t, 0x144, elapsed);
        putf(t, 0xf8, radius);
        return (false, reason);
    }
    store.records[index][0x104] = 0;
    store.set_status(index, if status == 3 { 4 } else { 5 }, previous_source);
    store.active = store.active.wrapping_sub(1);
    (true, "close")
}
#[allow(clippy::too_many_arguments)]
pub fn close_all(
    store: &mut Store,
    c: &Closure,
    f: &CloseFrame,
    carried: u8,
    irregular_count: u8,
    previous_source: u8,
    array_delta: f32,
    array_radius_step: f32,
) -> Vec<&'static str> {
    let mut reasons = Vec::new();
    for index in store.order.clone() {
        let status = store.status(index);
        if carried == 1 && irregular_count < 10 {
            if matches!(status, 0 | 1 | 4 | 5) {
                continue;
            }
            store.set_status(index, 3, previous_source);
            let t = &mut store.records[index];
            let elapsed = array_delta + float(t, 0x144);
            let radius = array_radius_step + float(t, 0xf8);
            putf(t, 0x144, elapsed);
            putf(t, 0xf8, radius);
            reasons.push("irregular");
        } else {
            if matches!(status, 0 | 4 | 5) {
                continue;
            }
            reasons.push(close_one(store, index, c, f, previous_source).1);
        }
    }
    reasons
}
