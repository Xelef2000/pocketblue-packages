//! Grip, delayed reporting, proximity and padded detector centers.
use crate::detection::{float, put32, putf, u16at, u32at, EncodedBlob, Record, Store};
use crate::transition::inside;
fn kind(t: &Record) -> u32 {
    u32at(t, 0x78 + t[0x259] as usize * 0x30)
}
pub struct Grip {
    pub enabled: bool,
    pub width: i32,
    pub top: i32,
    pub short: i32,
    pub long: i32,
    pub ignored_bottom: i32,
}
fn region(x: f32, y: f32, p: &Grip) -> u8 {
    let bottom = (p.long - p.ignored_bottom - 1) as f32;
    if x < (p.width as f32) && y < bottom {
        1
    } else if x > (p.short - p.width - 1) as f32 && y < bottom {
        0
    } else if y < (p.top as f32) {
        2
    } else {
        3
    }
}
pub fn grip(store: &mut Store, count: usize, p: &Grip) {
    if !p.enabled {
        return;
    }
    for index in 0..48 {
        if store.status(index) == 0 {
            continue;
        }
        let t = store.records[index];
        let which = region(float(&t, 0), float(&t, 4), p);
        let mut opposite = false;
        if matches!(which, 0 | 1) {
            for i in 0..48 {
                if i == index || store.status(i) == 0 {
                    continue;
                }
                let other = &store.records[i];
                let ox = float(other, 0);
                let oy = float(other, 4);
                if oy < (p.long - p.ignored_bottom - 1) as f32
                    && (if which == 0 {
                        ox < (p.width as f32)
                    } else {
                        ox >= p.width as f32 && ox > (p.short - p.width - 1) as f32
                    })
                {
                    opposite = true;
                    break;
                }
            }
        }
        let mut initial = t[0x58];
        let mut counter = u32at(&t, 0x5c);
        let mut k = kind(&t);
        if u16at(&t, 0x2c) == 1 {
            initial = u8::from(k != 0);
        }
        if which == 3 {
            counter = 0;
        } else if !matches!(k, 1 | 4 | 5) && (!matches!(which, 0 | 1) || opposite) {
            let score = initial as usize * 2
                + 2 * usize::from(matches!(k, 2 | 3))
                + usize::from(opposite)
                + 4 * usize::from(u16at(&t, 0x2e) > if which == 2 { 19 } else { 14 })
                + usize::from(count >= 3);
            counter = if score >= 6 {
                counter.wrapping_add(1)
            } else {
                0
            };
            if counter >= 3 {
                k = 1;
            }
        }
        store.records[index][0x58] = initial;
        put32(&mut store.records[index], 0x5c, counter);
        store.set_kind(index, k);
    }
}
pub fn terminal(store: &mut Store) {
    for i in 0..48 {
        if store.status(i) == 0 {
            continue;
        }
        let t = &mut store.records[i];
        let ring = t[0x259] as usize;
        let current = kind(t);
        let previous = u32at(t, 0x78 + ((ring + 9) % 10) * 0x30);
        if u16at(t, 0x2c) > 1 && current | 4 == 5 && previous | 2 == 2 {
            t[0x46] = 1;
        }
    }
}
pub fn suspend(
    store: &mut Store,
    blobs: &[EncodedBlob],
    cfg: &[u8],
    posture: u8,
    pen: [f32; 2],
    present: u8,
    lookup: impl Fn(&Record) -> bool,
) -> Result<(), &'static str> {
    if cfg.len() <= 0xe62 {
        return Err("Incomplete suspension profile");
    }
    for index in 0..48 {
        if store.status(index) != 1 {
            continue;
        }
        let t = store.records[index];
        let k = kind(&t);
        let age = u16at(&t, 0x2c);
        if u16at(&t, 0x252) != 0
            || !matches!(k, 0 | 2 | 4)
            || age < (cfg[0xe5d] as u16)
            || age > cfg[0xe5e] as u16
            || t[0x256] != 1
        {
            continue;
        }
        let mut count = age.min(10) as usize;
        if count > 1 {
            count -= 1;
        }
        let mut sums = [0f32; 3];
        for i in 0..count {
            let off = 0x68 + ((t[0x259] as usize + 10 - i) % 10) * 0x30;
            for (j, sum) in sums.iter_mut().enumerate() {
                *sum += float(&t, off + j * 4);
            }
        }
        let [x, background, z] = sums.map(|v| {
            if count == 0 {
                f32::NAN
            } else {
                (1. / count as f32) * v
            }
        });
        let extra = if posture == 1 { cfg[0xe62] as i16 } else { 0 };
        let tx = (u16at(cfg, 0xe5a) as i16).wrapping_add(extra) as f32;
        let tz = (u16at(cfg, 0xe58) as i16).wrapping_add(extra) as f32;
        let contrast = cfg[0xe61] as i8 as f32;
        if !((x >= tx && x - background >= contrast) || (z >= tz && z - background >= contrast)) {
            continue;
        }
        if present != 0 {
            let dx = pen[0] - float(&t, 0);
            let dy = pen[1] - float(&t, 4);
            if dx * dx + dy * dy <= cfg[0xe5c] as f32 {
                continue;
            }
        }
        if lookup(&t) {
            continue;
        }
        let b = blobs
            .get(u16at(&t, 0x30) as usize)
            .ok_or("Invalid suspension blob")?;
        let mut delay = None;
        if b[0x49] == 0 || (b[0x4a] == 0 && t[0x257] == 1) {
            if k == 4 {
                store.set_kind(index, if x <= z { 2 } else { 0 });
            }
            delay = Some(age.min(10) as u8);
        } else if age < (cfg[0xe60].wrapping_add(if posture == 1 { 5 } else { 0 }) as u16) {
            if u16at(&t, 0x34) == 0 {
                store.set_kind(index, 4);
            }
        } else if k != 4 {
            delay = Some(if age > 11 { 6 } else { (age >> 1) as u8 + 1 });
        }
        if let Some(d) = delay {
            store.records[index][0x41] = d;
            store.set_status(index, 2);
        }
    }
    Ok(())
}
pub struct Padding<'a> {
    pub heat: &'a [u8],
    pub parents: &'a [u8; 256],
    pub signals: &'a [f32; 256],
    pub dimensions: [usize; 2],
    pub ratio: f32,
    pub baseline: f32,
    pub virtual_baseline: f32,
    pub high_noise: u8,
    pub virtual_region: Option<[f32; 5]>,
}
fn padded(
    labels: &mut [u8],
    bounds: [usize; 4],
    border: u8,
    label: u8,
    peak: f32,
    baseline: f32,
    p: &Padding<'_>,
) -> Result<[f32; 2], &'static str> {
    let [left, top, right, bottom] = bounds;
    let (mut left, mut top, mut right, mut bottom) = (
        left as i32 - 1,
        top as i32 - 1,
        right as i32 + 1,
        bottom as i32 + 1,
    );
    if border == 1 {
        left = left.max(0);
        top = top.max(0);
        if right == p.dimensions[0] as i32 {
            right -= 1;
        }
        if bottom == p.dimensions[1] as i32 {
            bottom -= 1;
        }
    }
    // The physical-domain caller supplies interior bounds or the border flag.
    if left < 0
        || top < 0
        || right >= 288
        || bottom >= 288
        || right < left
        || bottom < top
        || labels.len() < (bottom as usize + 1) * 288
        || p.heat.len() < labels.len()
    {
        return Err("Invalid padded center storage");
    }
    let cutoff = peak * p.ratio;
    let (mut sx, mut sy, mut total) = (0f32, 0f32, 0f32);
    let mut add = |x: i32, y: i32, w: f32| {
        sx += w * x as f32;
        sy += w * y as f32;
        total += w;
    };
    let mut visit = |x: i32, y: i32, r: bool, d: bool| {
        let i = y as usize * 288 + x as usize;
        let mut original = labels[i];
        let neighbors = [
            if r { Some(i + 1) } else { None },
            if d { Some(i + 288) } else { None },
        ];
        if p.parents[original as usize] == label {
            let strength = p.signals[p.heat[i] as usize];
            add(x, y, strength - baseline);
            if strength > cutoff {
                for n in neighbors.into_iter().flatten() {
                    if labels[n] == 0 {
                        labels[n] = 255;
                    }
                }
            }
        } else if original == 0
            && neighbors.into_iter().flatten().any(|n| {
                p.parents[labels[n] as usize] == label && p.signals[p.heat[n] as usize] > cutoff
            })
        {
            labels[i] = 255;
            original = 255;
        }
        if original == 255 {
            let strength = p.signals[p.heat[i] as usize];
            if strength > baseline {
                add(x, y, strength - baseline);
            }
            labels[i] = 0;
        }
    };
    for y in top..bottom {
        for x in left..right {
            visit(x, y, true, true);
        }
    }
    for y in top..bottom {
        visit(right, y, false, true);
    }
    for x in left..right {
        visit(x, bottom, true, false);
    }
    let i = bottom as usize * 288 + right as usize;
    let mut original = labels[i];
    if original == 255 {
        let strength = p.signals[p.heat[i] as usize];
        if strength > baseline {
            add(right, bottom, strength - baseline);
        }
        labels[i] = 0;
        original = 0;
    }
    if p.parents[original as usize] == label {
        add(right, bottom, p.signals[p.heat[i] as usize] - baseline);
    }
    let inverse = 1. / total;
    Ok([sx, sy].map(|v| {
        let result = v * inverse;
        if result.is_nan() {
            f32::NAN
        } else {
            result
        }
    }))
}
pub fn pad(
    store: &mut Store,
    blobs: &[EncodedBlob],
    labels: &mut [u8],
    p: &Padding<'_>,
) -> Result<(), &'static str> {
    for index in 0..48 {
        if !matches!(store.status(index), 1 | 2) {
            continue;
        }
        let t = store.records[index];
        if t[0x47] == 0 || !matches!(kind(&t), 0 | 2 | 4) || u16at(&t, 0x2e) >= 30 {
            continue;
        }
        let b = blobs
            .get(u16at(&t, 0x30) as usize)
            .ok_or("Invalid padded blob")?;
        let baseline =
            if p.high_noise == 0 && inside([float(&t, 0), float(&t, 4)], p.virtual_region) {
                p.virtual_baseline
            } else {
                p.baseline
            };
        let bounds = std::array::from_fn(|i| u16at(b, 0x30 + i * 2) as usize);
        let position = padded(
            labels,
            bounds,
            b[0x49],
            b[0x41],
            p.signals[b[0x4c] as usize],
            baseline,
            p,
        )?;
        putf(&mut store.records[index], 0, position[0]);
        putf(&mut store.records[index], 4, position[1]);
    }
    Ok(())
}
pub struct Proximity<'a> {
    pub radii: [f32; 3],
    pub age_limit: u16,
    pub source: u8,
    pub orientation_count: usize,
    pub frame_mode: u8,
    pub labels: &'a [u8],
    pub parents: &'a [u8; 256],
    pub palm_count: u8,
    pub proximity_count: u8,
}
pub fn proximity(
    store: &mut Store,
    blobs: &[EncodedBlob],
    p: &Proximity<'_>,
    lookup: impl Fn(&Record) -> bool,
) -> Result<usize, &'static str> {
    let radius = p.radii[if p.source == 1 {
        0
    } else if p.orientation_count > 1 && p.frame_mode != 2 {
        2
    } else {
        1
    }];
    let mut passes = 0;
    while store.active != 0 {
        let mut changed = false;
        passes += 1;
        if passes > 49 {
            return Err("Nonterminating proximity propagation");
        }
        for index in 0..48 {
            if !matches!(store.status(index), 1 | 2) {
                continue;
            }
            let t = store.records[index];
            let k = kind(&t);
            let previous = u32at(&t, 0x78 + ((t[0x259] as usize + 9) % 10) * 0x30);
            if k == 1
                || (u16at(&t, 0x2c) >= p.age_limit && !matches!(previous, 1 | 5))
                || u16at(&t, 0x34) >= 10
            {
                continue;
            }
            let mut local = false;
            if p.palm_count != 0 || p.proximity_count != 0 {
                let x = float(&t, 0);
                let y = float(&t, 4);
                let was_proximity = k == 5;
                let mut found_palm = false;
                for other_index in 0..48 {
                    if other_index == index || !matches!(store.status(other_index), 1 | 2) {
                        continue;
                    }
                    let other = store.records[other_index];
                    let other_kind = kind(&other);
                    if !matches!(other_kind, 1 | 5) {
                        continue;
                    }
                    if found_palm {
                        break;
                    }
                    let xmin = ((x - radius) as i32).max(u16at(&other, 0x24) as i32);
                    let ymin = ((y - radius) as i32).max(u16at(&other, 0x26) as i32);
                    let xmax = (((x + radius) as i32) as u32).min(u16at(&other, 0x28) as u32);
                    let ymax = (((y + radius) as i32) as u32).min(u16at(&other, 0x2a) as u32);
                    let label = blobs
                        .get(u16at(&other, 0x30) as usize)
                        .ok_or("Invalid proximity blob")?[0x41];
                    let mut matched = false;
                    if xmin >= 0 && ymin >= 0 {
                        for cy in ymin as u32..=ymax {
                            for cx in xmin as u32..=xmax {
                                let cell = *p
                                    .labels
                                    .get(cy as usize * 288 + cx as usize)
                                    .ok_or("Proximity outside labels")?;
                                let dx = cx as f32 - x;
                                let dy = cy as f32 - y;
                                if p.parents[cell as usize] == label
                                    && dy * dy + dx * dx < radius * radius
                                {
                                    matched = true;
                                    break;
                                }
                            }
                            if matched {
                                break;
                            }
                        }
                    }
                    if !matched {
                        continue;
                    }
                    found_palm = other_kind == 1;
                    store.records[index][0x45] = if found_palm {
                        10
                    } else {
                        store.records[index][0x45].max(other[0x45])
                    };
                    if !was_proximity {
                        store.set_kind(index, 5);
                        local = true;
                    }
                }
            }
            changed = local || changed;
            if !changed
                && !matches!(kind(&store.records[index]), 1 | 4)
                && lookup(&store.records[index])
            {
                store.records[index][0x45] = 10;
                store.set_kind(index, 5);
            }
        }
        if !changed {
            break;
        }
    }
    Ok(passes)
}
