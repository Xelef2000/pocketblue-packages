//! Detector class evidence and uncertain-contact cleanup.
use crate::detection::{float, putf, u16at, u32at, EncodedBlob, Record, Store};
#[derive(Clone, Debug)]
pub struct Transition {
    pub direct_margins: [f32; 4],
    pub history_margins: [f32; 4],
    pub minimum: i32,
    pub local_offset: i32,
    pub depth: u8,
    pub direct_age: u16,
    pub permitted: u8,
    pub extra_depth: u8,
}
#[derive(Clone, Debug)]
pub struct Relief {
    pub offsets: [i32; 4],
    pub enabled: u8,
    pub age_limit: u16,
    pub double_age: u16,
    pub padding: i32,
}
#[derive(Clone, Debug)]
pub struct Cleaner {
    pub posture_extra: u8,
    pub min_age: u8,
    pub max_age: u8,
    pub evidence_threshold: f32,
    pub pen_evidence_threshold: f32,
    pub distance_limit: f32,
    pub contrast_blob: i32,
    pub contrast_normal: i32,
    pub contrast_posture: i32,
    pub contrast_pen: i32,
    pub minimum_area: u16,
    pub low_threshold: i32,
    pub streak_limit: u16,
    pub age_limit: u16,
}
pub struct Policy {
    pub transitions: [[Transition; 4]; 6],
    pub relief: [Relief; 6],
    pub cleaner: Cleaner,
    pub delay: u16,
    pub initial_area: u16,
    pub initial_strength: f32,
    pub pen_offsets: [i32; 4],
    pub history_offsets: [i32; 4],
    pub area_ranges: [[u16; 2]; 6],
    pub single_mode: u8,
    pub strength_limit: f32,
    pub age_limit: u16,
    pub posture_offset: i32,
    pub pen_distance: u32,
    pub pen_override: u8,
    pub pen_age: u16,
    pub posture_gate: u8,
}
pub struct Context {
    pub posture: u8,
    pub high_noise: u8,
    pub frame_flag: u8,
    pub frame_position: [f32; 2],
    pub detection_count: usize,
    pub virtual_region: Option<[f32; 5]>,
}
pub fn inside(position: [f32; 2], region: Option<[f32; 5]>) -> bool {
    region.is_some_and(|[enabled, xmin, xmax, ymin, ymax]| {
        enabled == 1.
            && xmin <= position[0]
            && position[0] <= xmax
            && ymin <= position[1]
            && position[1] <= ymax
    })
}
fn values(t: &Record, o: usize) -> [f32; 4] {
    std::array::from_fn(|i| float(t, o + i * 4))
}
fn kind(t: &Record) -> usize {
    u32at(t, 0x78 + t[0x259] as usize * 0x30) as usize
}
fn sufficient(
    target: usize,
    v: [f32; 4],
    m: [f32; 4],
    minimum: i32,
    offset: f32,
    virtual_offset: f32,
) -> bool {
    for other in 0..4 {
        if other != target && v[target] - v[other] < virtual_offset + (offset + m[other]) {
            return false;
        }
    }
    v[target] >= offset + minimum as f32
}
#[allow(clippy::too_many_arguments)]
fn evidence(
    t: &Record,
    b: &EncodedBlob,
    target: usize,
    p: &Transition,
    posture: u8,
    posture_offset: i32,
    region: Option<[f32; 5]>,
    history: bool,
) -> bool {
    let ring = t[0x259] as usize;
    let current = kind(t);
    let special = inside([float(t, 0), float(t, 4)], region) && target == 0 && current == 4;
    if !history {
        if posture == 1 && p.permitted == 0 {
            return false;
        }
        let mut offset = if b[0x48] == 1 {
            p.local_offset as f32
        } else {
            0.
        };
        if b[0x48] == 1 && posture == 1 {
            offset += posture_offset as f32;
        }
        return sufficient(
            target,
            values(t, 8),
            p.direct_margins,
            if special { 20 } else { p.minimum },
            offset,
            if special { 5. } else { 0. },
        );
    }
    if target == current {
        return true;
    }
    let count = u16at(t, 0x2c).min(10) as usize;
    let depth = p
        .depth
        .wrapping_add(if posture == 1 { p.extra_depth } else { 0 }) as usize;
    if depth > count {
        return false;
    }
    let offset = if b[0x48] == 1 {
        if posture == 1 {
            posture_offset as f32
        } else {
            p.local_offset as f32
        }
    } else {
        0.
    };
    (0..depth).all(|i| {
        sufficient(
            target,
            values(t, 0x68 + ((ring + 10 - i) % 10) * 0x30),
            p.history_margins,
            p.minimum,
            offset,
            if special { 5. } else { 0. },
        )
    })
}
fn refresh(store: &mut Store, index: usize, b: &EncodedBlob, profiles: &[Relief; 6]) {
    let t = &mut store.records[index];
    let pad = profiles[kind(t)].padding as f32;
    let x = float(t, 0x1c);
    let y = float(t, 0x20);
    let rect = [
        x + (u16at(b, 0x30) as f32 - pad),
        y + (u16at(b, 0x32) as f32 - pad),
        x + (pad + u16at(b, 0x34) as f32),
        y + (pad + u16at(b, 0x36) as f32),
    ];
    let slot = 0x80 + t[0x259] as usize * 0x30;
    for (i, v) in rect.into_iter().enumerate() {
        putf(t, slot + i * 4, v);
    }
}
fn relief(store: &mut Store, index: usize, b: &EncodedBlob, profiles: &[Relief; 6]) {
    let t = &store.records[index];
    let mut v = values(t, 0x68 + t[0x259] as usize * 0x30);
    if store.allocated != 0 && u16at(t, 0x2c) <= profiles[kind(t)].age_limit {
        for slot in 0..48 {
            let other = &store.records[slot];
            let status = store.status(slot);
            let age = u16at(other, 0x2c);
            if status == 0 || (status != 3 && age <= 1) {
                continue;
            }
            let ring = if status == 3 {
                other[0x259] as usize
            } else {
                (other[0x259] as usize + 9) % 10
            };
            let k = u32at(other, 0x78 + ring * 0x30) as usize;
            let p = &profiles[k];
            let rect = values(other, 0x80 + ring * 0x30);
            if p.enabled == 1
                && rect[0] < (u16at(b, 0x30) as f32)
                && (u16at(b, 0x34) as f32) < rect[2]
                && rect[1] < (u16at(b, 0x32) as f32)
                && (u16at(b, 0x36) as f32) < rect[3]
            {
                let factor = if age > p.double_age { 2 } else { 1 };
                for (i, a) in v.iter_mut().enumerate() {
                    *a -= (factor * p.offsets[i]) as f32;
                }
                break;
            }
        }
    }
    for (i, v) in v.into_iter().enumerate() {
        putf(&mut store.records[index], 8 + i * 4, v);
    }
}
fn strongest(v: [f32; 4]) -> usize {
    let mut best = 0;
    for i in 1..4 {
        if v[i] > v[best] {
            best = i;
        }
    }
    best
}
fn nearby(a: [f32; 2], b: [f32; 2], limit: f32) -> bool {
    let x = a[0] - b[0];
    let y = a[1] - b[1];
    x * x + y * y <= limit
}
fn clean(
    store: &mut Store,
    index: usize,
    b: &EncodedBlob,
    p: &Cleaner,
    c: &Context,
    signals: &[f32; 256],
    lookup: &impl Fn(&Record) -> bool,
) {
    let t = &store.records[index];
    let original = kind(t);
    let age = u16at(t, 0x2c);
    let ring = t[0x259] as usize;
    let history: Vec<_> = (0..10)
        .map(|i| values(t, 0x68 + ((ring + 10 - i) % 10) * 0x30))
        .collect();
    let extra = if c.posture == 1 { p.posture_extra } else { 0 };
    let mut accepted = false;
    if original == 4
        && age >= p.min_age.wrapping_add(extra) as u16
        && age <= p.max_age.wrapping_add(extra) as u16
    {
        let mut sums = [0f32; 3];
        let mut missing = 0usize;
        for sample in history.iter().take(age.min(10) as usize).skip(1) {
            if sample[1..] == [-9999.; 3] {
                missing += 1;
            } else {
                for i in 0..3 {
                    sums[i] += sample[i + 1];
                }
            }
        }
        let denominator = age.min(10) as i32 - 1 - missing as i32;
        let [background, evidence, other] = sums.map(|v| v / denominator as f32);
        let threshold = if c.frame_flag != 0 {
            p.pen_evidence_threshold
        } else {
            p.evidence_threshold
        };
        let near = c.frame_flag != 0
            && nearby(
                c.frame_position,
                [float(t, 0), float(t, 4)],
                p.distance_limit,
            );
        let mut contrast = if b[0x49] == 1 {
            p.contrast_blob
        } else if c.frame_flag != 0 {
            p.contrast_pen
        } else if c.posture == 1 {
            p.contrast_posture
        } else {
            p.contrast_normal
        };
        if float(t, 0x50) / age as f32 > 2.4 {
            contrast += 3;
        }
        let contrast = contrast as i8;
        accepted = evidence >= threshold
            && other < evidence
            && !near
            && evidence - background > contrast as f32
            && u16at(t, 0x254) >= p.minimum_area;
    }
    let selected =
        accepted && !lookup(t) && float(t, 0x54) <= 4. && signals[t[0x36] as usize] >= 0.12;
    let low = |v: [f32; 4]| v[..3].iter().all(|x| *x <= -100.) && v[3] <= p.low_threshold as f32;
    let force = (u16at(t, 0x250) >= p.streak_limit && age > p.age_limit)
        || (original == 4 && age > 2 && low(history[0]) && low(history[1]));
    if selected {
        store.set_kind(index, 2);
    }
    if force {
        store.set_kind(index, 1);
    }
}
#[allow(clippy::too_many_arguments)]
pub fn classify(
    store: &mut Store,
    blobs: &[EncodedBlob],
    p: &Policy,
    signals: &[f32; 256],
    c: &Context,
    lookup: impl Fn(&Record) -> bool,
    mut write: impl FnMut(&EncodedBlob, u8),
) -> Result<(), &'static str> {
    // Validate record selectors before mutating this pass.
    for t in store.records.iter() {
        if u32at(t, 0x3c) != 0
            && (t[0x259] >= 10 || kind(t) >= 6 || u16at(t, 0x30) as usize >= blobs.len())
        {
            return Err("Invalid detection selector");
        }
    }
    let mut target = 4usize;
    for index in 0..48 {
        if store.status(index) == 0 {
            continue;
        }
        let t = store.records[index];
        let b = &blobs[u16at(&t, 0x30) as usize];
        let current = kind(&t);
        let age = u16at(&t, 0x2c);
        refresh(store, index, b, &p.relief);
        let t = store.records[index];
        let strength = signals[t[0x36] as usize];
        if store.status(index) != 1 || !(t[0x44] != 1 || (age >= 6 && strength >= 0.15)) {
            continue;
        }
        relief(store, index, b, &p.relief);
        let t = store.records[index];
        if !(t[0x43] != 1 || age > p.delay || float(&t, 8) >= 10.) {
            continue;
        }
        let slot = 0x68 + t[0x259] as usize * 0x30;
        let mut v = values(&t, slot);
        let near = c.frame_flag != 0
            && nearby(
                c.frame_position,
                [float(&t, 0), float(&t, 4)],
                p.pen_distance as f32,
            );
        if near {
            for (i, x) in v.iter_mut().enumerate() {
                *x -= p.pen_offsets[i] as f32;
            }
        }
        if age > 1 && t[0x40] == 1 && current < 4 && current != 1 {
            for (i, x) in v.iter_mut().enumerate() {
                *x -= p.history_offsets[i] as f32;
            }
        }
        for (i, x) in v.iter().enumerate() {
            putf(&mut store.records[index], slot + i * 4, *x);
        }
        let mut accepted = false;
        if age == 1 {
            if u16at(&t, 0x2e) > p.initial_area && strength > p.initial_strength {
                target = strongest(values(&t, 8));
                accepted = evidence(
                    &store.records[index],
                    b,
                    target,
                    &p.transitions[current][target],
                    c.posture,
                    p.posture_offset,
                    c.virtual_region,
                    false,
                );
            }
        } else {
            target = strongest(v);
            let selected = &p.transitions[current][target];
            if age <= selected.direct_age {
                accepted = evidence(
                    &store.records[index],
                    b,
                    target,
                    selected,
                    c.posture,
                    p.posture_offset,
                    c.virtual_region,
                    false,
                );
            }
            if !accepted {
                accepted = evidence(
                    &store.records[index],
                    b,
                    target,
                    selected,
                    c.posture,
                    p.posture_offset,
                    c.virtual_region,
                    true,
                );
            }
        }
        let mode = usize::from(
            !(p.single_mode != 0 && store.active <= 1 && t[0x42] != 0 && c.detection_count == 0),
        );
        let area = u16at(&t, 0x2e);
        let range = p.area_ranges[target];
        accepted = accepted
            && range[0] <= area
            && area <= range[1]
            && !(target == 1 && current == 4 && age > 1 && area <= [10, 4][mode])
            && !(target == 1 && current == 0 && age > 1 && area <= 13)
            && !(current == 4 && target == 3 && strength < p.strength_limit && age < p.age_limit)
            && !(c.posture == 1 && target == 0 && current == 4 && u16at(&t, 0x254) < 3);
        if accepted {
            store.set_kind(index, target as u32);
        } else {
            if age > 1 {
                store.set_kind(index, current as u32);
            }
            clean(store, index, b, &p.cleaner, c, signals, &lookup);
        }
        if (p.pen_override == 1 && near && age < p.pen_age) || b[0x43] == 1 {
            store.set_kind(index, 1);
        }
        if target != current {
            refresh(store, index, b, &p.relief);
        }
        let mut kind = kind(&store.records[index]);
        if kind == 3 && (c.high_noise == 1 || (p.posture_gate != 0 && c.posture == 1)) {
            store.set_kind(index, 4);
            kind = 4;
        }
        if kind == 1 {
            write(b, store.records[index][0x25a]);
        }
    }
    Ok(())
}
