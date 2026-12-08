//! Persistent matching of ordinary and separated contacts.
use crate::{
    assignment,
    detection::{float, put16, putf, u16at},
    tracker_motion,
    tracker_store::{Admission, Record, Report, Store},
    tracker_update as update,
};
pub struct Policy {
    pub base_limit: f32,
    pub status_allowance: f32,
    pub extra_limit: f32,
    pub secondary_limit: f32,
    pub frame_mode: u8,
    pub interval: f32,
    pub full_allowance: u8,
    pub half_allowance: u8,
}
pub struct Groups {
    pub fast_speed: f32,
    pub fast_age: u16,
    pub fast_bounds: [u16; 2],
    pub age_limit: f32,
    pub missed_limit: u8,
    pub radius_step: f32,
    pub delta: f32,
    pub previous_source: u8,
    pub assignment_limit: f32,
}
pub struct Context<'a> {
    pub admission: &'a Admission,
    pub closure: &'a update::Closure,
    pub close_frame: &'a update::CloseFrame,
    pub previous_source: u8,
    pub updates: &'a [update::Profile; 20],
    pub frame: &'a update::Frame<'a>,
    pub policy: &'a Policy,
    pub noise: u8,
    pub size_weight: f32,
    pub size_smoothing: u8,
}
fn needs(store: &Store, i: usize) -> bool {
    store.records[i][0x108] == 0 && !matches!(store.status(i), 0 | 4 | 5)
}
fn squared(t: &Record, r: &Report) -> f32 {
    let x = float(r, 0) - float(t, 0x20);
    let y = float(r, 4) - float(t, 0x24);
    x * x + y * y
}
fn nearest(store: &Store, r: &Report) -> (Option<usize>, f32) {
    let (mut best, mut minimum) = (None, f32::MAX);
    for &i in &store.order {
        if needs(store, i) {
            let d = squared(&store.records[i], r);
            if d < minimum {
                best = Some(i);
                minimum = d;
            }
        }
    }
    (best, minimum)
}
fn close(store: &mut Store, i: usize, c: &Context<'_>) {
    update::close_one(store, i, c.closure, c.close_frame, c.previous_source);
}
pub fn match_single(
    store: &mut Store,
    i: usize,
    r: &Report,
    source: u8,
    d: f32,
    c: &Context<'_>,
    groups: &mut [u8; 48],
) -> Result<(Report, String), &'static str> {
    let t = &store.records[i];
    let p = c.policy;
    let status = store.status(i);
    let mut limit = if source == 1 {
        p.base_limit + if status == 3 { p.status_allowance } else { 0. }
    } else {
        float(t, 0xf8)
    };
    if source != 1 && p.frame_mode == 0 {
        let age = (i32::from(r[0x2a]) - i32::from(t[0x143])) as f32 * 0.01;
        if age > 0. {
            limit += (age * (float(t, 0x4c) * p.interval)).abs();
        }
    }
    if source == 1 || p.frame_mode == 0 {
        if p.full_allowance == 1 {
            limit += p.extra_limit;
        } else if p.half_allowance == 1 {
            limit += p.extra_limit * 0.5;
        }
    }
    let dx = float(r, 0) - float(t, 0x18);
    let dy = float(r, 4) - float(t, 0x1c);
    let rejected = d.sqrt() > limit
        || (status == 3
            && tracker_motion::root(dx * dx + dy * dy)
                > p.secondary_limit * f32::from(t[0xdb].max(1)));
    let action = if rejected {
        match source {
            2..=4 => "close-open",
            1 => "close",
            0 => "open",
            _ => "none",
        }
    } else if source == 1 {
        "account"
    } else if matches!(source, 0 | 2 | 3 | 4) {
        if t[0x155] != 0 || r[0x29] != 0 {
            "add"
        } else {
            "close-open"
        }
    } else {
        "none"
    };
    let mut incoming = *r;
    match action {
        "account" => {
            let slot = r[0x2b] as usize;
            if slot >= 15 {
                return Err("Invalid tracker group slot");
            }
            groups[3 * slot + 2] = groups[3 * slot + 2].wrapping_add(1);
            store.records[i][0x105] = slot as u8;
        }
        "add" => {
            store.records[i][0x155] = 1;
            let mut cfg = c.updates[i].clone();
            cfg.motion.size_weight = if r[0x30] == 1 { c.size_weight } else { 0. };
            cfg.motion.size_smoothing = if r[0x30] == 1 { c.size_smoothing } else { 0 };
            cfg.motion.reported.noise = c.noise;
            cfg.motion.reported.previous_source = c.previous_source;
            cfg.match_limits.noise = c.noise;
            incoming = update::update(store, i, r, &cfg, c.frame)?.0;
            store.opened = store.opened.wrapping_add(1);
        }
        "close" | "close-open" => close(store, i, c),
        _ => {}
    }
    if matches!(action, "open" | "close-open") {
        incoming = store.open(&incoming, c.admission).0;
    }
    Ok((incoming, action.into()))
}
fn insert(mut r: Report, g: &mut [u8; 48]) -> Report {
    let count = g[45] as usize;
    for i in 0..count {
        if g[i * 3] == r[0x27] {
            if g[i * 3 + 1] > 14 {
                r[0x2c] = 1;
            } else {
                r[0x2b] = i as u8;
                g[i * 3 + 1] += 1;
            }
            return r;
        }
    }
    if count < 15 {
        r[0x2b] = count as u8;
        g[count * 3..count * 3 + 3].copy_from_slice(&[r[0x27], 1, 0]);
        g[45] += 1;
    }
    r
}
fn merged(reports: &[Report], bounds: [u16; 2]) -> Report {
    let mut r = [0; 52];
    let (mut x, mut y, mut age) = (0., 0., 0.);
    let (mut xmin, mut ymin) = (bounds[0], bounds[1]);
    let (mut xmax, mut ymax, mut enabled, mut smooth) = (0, 0, 0, 1);
    for v in reports {
        x += float(v, 0);
        y += float(v, 4);
        age += v[0x2a] as f32;
        xmin = xmin.min(u16at(v, 0x18));
        ymin = ymin.min(u16at(v, 0x1a));
        xmax = xmax.max(u16at(v, 0x1c));
        ymax = ymax.max(u16at(v, 0x1e));
        enabled |= v[0x29];
        smooth &= v[0x30];
    }
    let factor = 1. / reports.len() as f32;
    putf(&mut r, 0, x * factor);
    putf(&mut r, 4, y * factor);
    for (o, v) in [
        (0x18, xmin.wrapping_add(1)),
        (0x1a, ymin.wrapping_add(1)),
        (0x1c, xmax),
        (0x1e, ymax),
    ] {
        put16(&mut r, o, v);
    }
    r[0x22..0x24].copy_from_slice(&reports[0][0x22..0x24]);
    r[0x26] = 1;
    r[0x29] = enabled;
    r[0x2a] = (age * factor) as u8;
    r[0x30] = smooth;
    r
}
fn false_split(store: &mut Store, indices: &[usize], nd: usize, sequence: u16, p: &Groups) -> bool {
    if nd == indices.len() {
        return false;
    }
    let first = indices.first().copied().unwrap_or(0);
    let age =
        (i32::from(sequence) - i32::from(u16at(&store.records[first], 0xfc))).unsigned_abs() as u8;
    if age as f32 >= p.age_limit || indices.iter().any(|&i| store.status(i) == 1) {
        return false;
    }
    let held = indices
        .iter()
        .map(|&i| store.records[i][0x104])
        .max()
        .unwrap_or(0)
        < p.missed_limit;
    for &i in indices {
        if held {
            store.set_status(i, 3, p.previous_source);
        }
        let t = &mut store.records[i];
        if held {
            let elapsed = p.delta + float(t, 0x144);
            putf(t, 0x144, elapsed);
            t[0x104] = t[0x104].wrapping_add(1);
        }
        let radius = p.radius_step + float(t, 0xf8);
        putf(t, 0xf8, radius);
    }
    held
}
pub fn run(
    store: &mut Store,
    reports: &[Report],
    g: &mut [u8; 48],
    p: &Groups,
    c: &Context<'_>,
) -> Result<(Vec<Report>, Vec<String>), &'static str> {
    let mut incoming = reports.to_vec();
    let mut actions = Vec::new();
    for r in &mut incoming {
        if r[0x2d] != 1 {
            continue;
        }
        if r[0x2e] != 0 || r[0x26] == 7 {
            *r = insert(*r, g);
            actions.push("group".into());
            continue;
        }
        let (i, d) = nearest(store, r);
        if let Some(i) = i {
            let (v, a) = match_single(store, i, r, 0, d, c, g)?;
            *r = v;
            actions.push(a);
        } else {
            *r = store.open(r, c.admission).0;
            actions.push("open".into());
        }
    }
    if store.opened < store.active {
        for i in store.order.clone() {
            if !needs(store, i) {
                continue;
            }
            let (mut selected, mut minimum) = (None, f32::MAX);
            if g[45] != 0 {
                for (slot, r) in incoming.iter().enumerate() {
                    if r[0x2c] != 0 || r[0x2d] != 1 {
                        continue;
                    }
                    let d = squared(&store.records[i], r);
                    if d < minimum {
                        selected = Some(slot);
                        minimum = d;
                    }
                }
            }
            if let Some(slot) = selected {
                let (v, a) = match_single(store, i, &incoming[slot], 1, minimum, c, g)?;
                incoming[slot] = v;
                actions.push(a);
            } else {
                close(store, i, c);
                actions.push("close".into());
            }
        }
    }
    for group in 0..g[45] as usize {
        let mut detected: Vec<_> = incoming
            .iter()
            .enumerate()
            .filter(|(_, r)| r[0x2c] == 0 && r[0x2d] == 1 && r[0x2b] as usize == group)
            .map(|(i, _)| i)
            .collect();
        detected.resize(20, 0);
        let mut tracked: Vec<_> = (0..20)
            .filter(|&i| needs(store, i) && store.records[i][0x105] as usize == group)
            .collect();
        tracked.resize(20, 0);
        let (nd, nt) = (g[group * 3 + 1] as usize, g[group * 3 + 2] as usize);
        if nd > 20 || nt > 20 {
            return Err("Tracker group capacity");
        }
        if nt == 1 && nd == 1 {
            let (i, slot) = (tracked[0], detected[0]);
            let d = squared(&store.records[i], &incoming[slot]);
            let (v, a) = match_single(store, i, &incoming[slot], 2, d, c, g)?;
            incoming[slot] = v;
            actions.push(a);
            continue;
        }
        if nt == 0 {
            for &slot in &detected[..nd] {
                incoming[slot] = store.open(&incoming[slot], c.admission).0;
                actions.push("open".into());
            }
            continue;
        }
        let record = &store.records[tracked[0]];
        if matches!(nd, 2 | 3)
            && nt == 1
            && float(record, 0x70) > p.fast_speed
            && record[0x107] != 3
            && u16at(&incoming[detected[0]], 0x22) <= p.fast_age
        {
            let r = merged(
                &detected[..nd]
                    .iter()
                    .map(|&i| incoming[i])
                    .collect::<Vec<_>>(),
                p.fast_bounds,
            );
            let d = squared(record, &r);
            let (_, a) = match_single(store, tracked[0], &r, 3, d, c, g)?;
            actions.push(format!("merged-{a}"));
            continue;
        }
        let sequence = u16at(&incoming[detected[0]], 0x22);
        if false_split(store, &tracked[..nt], nd, sequence, p) {
            actions.push("false-split-held".into());
            continue;
        }
        let quant = |v: f32| ((v + 0.5) as i32) as u16;
        let size = nt.max(nd);
        let mut costs = vec![vec![1000; size]; size];
        for row in 0..nt {
            for col in 0..nd {
                let t = &store.records[tracked[row]];
                let r = &incoming[detected[col]];
                let x = (i32::from(quant(float(r, 0))) - i32::from(quant(float(t, 0x20)))) as f32;
                let y = (i32::from(quant(float(r, 4))) - i32::from(quant(float(t, 0x24)))) as f32;
                let d = x * x + y * y;
                costs[row][col] = if d > p.assignment_limit {
                    100
                } else {
                    d.sqrt() as i32
                };
            }
        }
        for (row, col) in assignment::solve(&costs)?.matched.into_iter().enumerate() {
            if col == 255 {
                continue;
            }
            if row < nt {
                if col < nd {
                    let (i, slot) = (tracked[row], detected[col]);
                    let d = squared(&store.records[i], &incoming[slot]);
                    let (v, a) = match_single(store, i, &incoming[slot], 4, d, c, g)?;
                    incoming[slot] = v;
                    actions.push(a);
                } else {
                    close(store, tracked[row], c);
                    actions.push("close".into());
                }
            } else {
                let slot = detected[col];
                incoming[slot] = store.open(&incoming[slot], c.admission).0;
                actions.push("open".into());
            }
        }
    }
    Ok((incoming, actions))
}
