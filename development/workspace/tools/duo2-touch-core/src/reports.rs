//! Detector-to-tracker report records and retained history consumption.
use crate::detection::{float, put16, put32, putf, u16at, u32at, EncodedBlob, Store};
use crate::transition::inside;
pub struct Profile {
    pub dimensions: [usize; 2],
    pub signals: [f32; 256],
    pub row_map: Vec<usize>,
    pub terminal_age: u16,
    pub history_delay: u8,
    pub noise_delay: u16,
    pub threshold: f32,
    pub alternate_threshold: f32,
    pub match_threshold: f32,
}
pub struct Frame<'a> {
    pub heat: &'a [u8],
    pub labels: &'a [u8],
    pub parents: &'a [u8; 256],
    pub rows: &'a [u8; 256],
    pub noise: u16,
    pub source: usize,
    pub posture: u8,
    pub virtual_region: Option<[f32; 5]>,
}
pub struct Reports {
    pub data: Vec<u8>,
}
impl Default for Reports {
    fn default() -> Self {
        Self {
            data: vec![0; 4 + 48 * 52],
        }
    }
}
pub struct Contact {
    pub area: u16,
    pub position: [f32; 2],
    pub strength: u8,
    pub split: u8,
    pub valid: u8,
    pub history: u8,
    pub peaks: u8,
}
impl Reports {
    pub fn count(&self) -> usize {
        self.data[0] as usize
    }
    pub fn emit(
        &mut self,
        store: &Store,
        index: usize,
        mut contact: Contact,
        p: &Profile,
        f: &Frame<'_>,
    ) -> Result<(), &'static str> {
        let t = &store.records[index];
        if contact.history != 255 {
            let ring =
                (i32::from(t[0x259]) - i32::from(contact.history) + 10).rem_euclid(10) as usize;
            let offset = 0x60 + ring * 0x30;
            contact.position = [float(t, offset), float(t, offset + 4)];
            contact.area = u16at(t, offset + 0x1c);
        }
        let row = ((contact.position[1] + 0.5) as i32) as u32 as usize;
        let row_value = if row < p.dimensions[1] {
            let mapped = *p.row_map.get(row).ok_or("Missing report row map")?;
            *f.rows.get(mapped).ok_or("Report row outside windows")?
        } else {
            0
        };
        let count = self.count();
        if count >= 48 {
            return Err("Report storage exhausted");
        }
        let out = &mut self.data[4 + count * 52..4 + (count + 1) * 52];
        let kind = if contact.split == 0 {
            out[0x18..0x20].copy_from_slice(&t[0x24..0x2c]);
            out[0x10..0x14].copy_from_slice(&t[0x18..0x1c]);
            1
        } else {
            let coords = contact.position.map(|v| v as i32);
            let low = coords.map(|v| if v != 0 { v.wrapping_sub(1) as u16 } else { 0 });
            let high: [u16; 2] = std::array::from_fn(|i| {
                if coords[i].wrapping_add(1) as u32 == p.dimensions[i] as u32 {
                    coords[i] as u16
                } else {
                    coords[i].wrapping_add(1) as u16
                }
            });
            for (i, v) in [low[0], low[1], high[0], high[1]].into_iter().enumerate() {
                put16(out, 0x18 + i * 2, v);
            }
            putf(out, 0x10, 4.5);
            3
        };
        putf(out, 0, contact.position[0]);
        putf(out, 4, contact.position[1]);
        put32(out, 0x14, contact.strength as u32);
        put16(out, 0x20, u16at(t, 0x2e));
        put16(out, 0x22, contact.area);
        put16(out, 0x24, u16at(t, 0x32));
        out[0x26] = kind;
        out[0x27] = t[0x37];
        out[0x28] = t[0x37];
        let mut threshold = p.threshold;
        if f.noise <= p.noise_delay {
            if inside(contact.position, f.virtual_region) {
                threshold = 0.075;
            } else if f.source == 1 {
                threshold = p.alternate_threshold;
            }
        }
        let strength = p.signals[contact.strength as usize];
        out[0x29] = u8::from(strength > threshold);
        out[0x2a] = row_value;
        out[0x2c] = 0;
        out[0x2d] = u8::from(u16at(t, 0x34) < 4 || strength > p.match_threshold);
        out[0x2e] = contact.split;
        out[0x2f] = index as u8;
        out[0x30] = contact.valid;
        out[0x31] = contact.peaks;
        out[0x32] = t[0x43];
        self.data[0] = (count + 1) as u8;
        Ok(())
    }
    pub fn group(
        &mut self,
        store: &mut Store,
        limit: f32,
    ) -> Result<Vec<(usize, usize)>, &'static str> {
        let count = self.count();
        let mut pairs = Vec::new();
        let mut tracks = Vec::new();
        for i in 0..count {
            let a = 4 + i * 52;
            if !matches!(self.data[a + 0x26], 1 | 3) {
                continue;
            }
            for j in i + 1..count {
                let b = 4 + j * 52;
                if self.data[a + 0x27] == self.data[b + 0x27]
                    || !matches!(self.data[b + 0x26], 1 | 3)
                {
                    continue;
                }
                let dx = float(&self.data, a) - float(&self.data, b);
                let dy = float(&self.data, a + 4) - float(&self.data, b + 4);
                if dx * dx + dy * dy < limit {
                    pairs.push((i, j));
                    tracks.push(self.data[a + 0x2f] as usize);
                    tracks.push(self.data[b + 0x2f] as usize);
                }
            }
        }
        if pairs.len() >= 256 {
            return Err("Too many close report pairs");
        }
        if tracks.iter().any(|i| *i >= 48) {
            return Err("Invalid close report track");
        }
        for &(i, j) in &pairs {
            let source = self.data[4 + i * 52 + 0x27];
            let target = self.data[4 + j * 52 + 0x27];
            for k in 0..count {
                if self.data[4 + k * 52 + 0x27] == target {
                    self.data[4 + k * 52 + 0x27] = source;
                }
            }
            for k in [i, j] {
                if self.data[4 + k * 52 + 0x26] == 1 {
                    self.data[4 + k * 52 + 0x26] = 7;
                }
            }
        }
        for i in tracks {
            store.records[i][0x40] = 1;
        }
        Ok(pairs)
    }
}
fn active_peaks(peaks: &[[usize; 3]; 9], count: usize) -> Vec<usize> {
    let mut active = Vec::new();
    let mut skipped = 0;
    for (i, p) in peaks.iter().enumerate() {
        if i >= count + skipped {
            break;
        }
        if p[2] != 0 {
            active.push(i);
        } else {
            skipped += 1;
        }
    }
    active
}
fn centers(
    b: &EncodedBlob,
    bounds: [usize; 4],
    p: &Profile,
    f: &Frame<'_>,
) -> Result<Vec<[f32; 2]>, &'static str> {
    let peaks = std::array::from_fn(|i| {
        [
            u16at(b, 0x50 + i * 6) as usize,
            u16at(b, 0x52 + i * 6) as usize,
            b[0x54 + i * 6] as usize,
        ]
    });
    let active = active_peaks(&peaks, b[0x4e] as usize);
    let mut totals = [[0f32; 3]; 9];
    let [left, top, right, bottom] = bounds;
    if right >= 288 || bottom >= 288 || right < left || bottom < top {
        return Err("Invalid peak bounds");
    }
    for y in top..=bottom {
        for x in left..=right {
            let offset = y * 288 + x;
            let label = *f.labels.get(offset).ok_or("Peak outside labels")?;
            if active.is_empty() || f.parents[label as usize] != b[0x41] {
                continue;
            }
            let mut best = i32::MAX;
            let mut nearest = Vec::new();
            for &i in &active {
                let dx = x as i64 - peaks[i][0] as i64;
                let dy = y as i64 - peaks[i][1] as i64;
                let distance = (dx * dx + dy * dy) as i32;
                if distance < best {
                    best = distance;
                    nearest.clear();
                    nearest.push(i);
                } else if distance == best {
                    nearest.push(i);
                }
            }
            let weight = p.signals[*f.heat.get(offset).ok_or("Peak outside heat")? as usize];
            let wx = weight * x as f32;
            let wy = weight * y as f32;
            for i in nearest {
                totals[i][0] += wx;
                totals[i][1] += wy;
                totals[i][2] += weight;
            }
        }
    }
    Ok(active
        .into_iter()
        .map(|i| {
            let [sx, sy, sw] = totals[i];
            if sw == 0. {
                [f32::NAN; 2]
            } else {
                let inverse = 1. / sw;
                [sx * inverse, inverse * sy]
            }
        })
        .collect())
}
fn weak(position: [f32; 2], p: &Profile, heat: &[u8]) -> bool {
    let x = (position[0] + 0.5) as i32 as i64;
    let y = ((position[1] + 0.5) as i32) as u32 as i64;
    let cutoff = (((((1. - p.match_threshold) + f32::from_bits(0xbf19999a))
        / f32::from_bits(0x3b11835d))
        + 0.5) as i32) as u32;
    for row in y - 1..=y + 1 {
        if row < 0 || row >= p.dimensions[1] as i64 {
            continue;
        }
        for col in x - 1..=x + 1 {
            if col >= 0
                && col < p.dimensions[0] as i64
                && (heat[row as usize * 288 + col as usize] as u32) < cutoff
            {
                return true;
            }
        }
    }
    false
}
pub fn assemble(
    store: &mut Store,
    blobs: &[EncodedBlob],
    reports: &mut Reports,
    p: &Profile,
    f: &Frame<'_>,
    lookup: impl Fn(&crate::detection::Record) -> bool,
) -> Result<(), &'static str> {
    if p.dimensions[0] > 288 || p.dimensions[1] > 288 || f.heat.len() < p.dimensions[1] * 288 {
        return Err("Invalid report heat storage");
    }
    for t in store.records.iter() {
        if u32at(t, 0x3c) != 0
            && (t[0x259] >= 10 || (u32at(t, 0x3c) == 1 && u16at(t, 0x30) as usize >= blobs.len()))
        {
            return Err("Invalid report selector");
        }
    }
    reports.data[2] = 0;
    let allocated = store.allocated as usize;
    let mut free = 0;
    for index in 0..47 {
        if index >= allocated + free || reports.count() > 33 {
            break;
        }
        let t = store.records[index];
        let status = store.status(index);
        if status == 0 {
            free += 1;
            continue;
        }
        let ring = t[0x259] as usize;
        let kind = u32at(&t, 0x78 + ring * 0x30);
        let age = u16at(&t, 0x2c);
        let mut reported = false;
        let terminal = t[0x46] == 1 && age < p.terminal_age;
        if status == 1 {
            let b = &blobs[u16at(&t, 0x30) as usize];
            let peaks = b[0x4e];
            let area = u16at(b, 0x38);
            let position = [float(&t, 0), float(&t, 4)];
            let mut emit = |position, split, valid| {
                reports.emit(
                    store,
                    index,
                    Contact {
                        area,
                        position,
                        strength: b[0x4c],
                        split,
                        valid,
                        history: 255,
                        peaks,
                    },
                    p,
                    f,
                )
            };
            if matches!(kind, 0 | 2) || (kind == 3 && peaks < 2) {
                emit(position, 0, 1)?;
                reported = true;
            } else if kind == 3 {
                let bounds = std::array::from_fn(|i| u16at(&t, 0x24 + i * 2) as usize);
                for center in centers(b, bounds, p, f)? {
                    emit(center, 1, 1)?;
                }
                reported = true;
            } else if terminal {
                emit(position, 0, 0)?;
                reported = true;
            }
        } else if status == 2 {
            if terminal {
                store.set_status(index, 0);
                reports.emit(
                    store,
                    index,
                    Contact {
                        area: 0,
                        position: [0.; 2],
                        strength: t[0x36],
                        split: 0,
                        valid: 0,
                        history: t[0x41].wrapping_sub(1),
                        peaks: 1,
                    },
                    p,
                    f,
                )?;
                store.records[index][0x41] = 0;
                reported = true;
            } else {
                let values: [f32; 3] = [0, 2, 3].map(|i| float(&t, 0x68 + ring * 0x30 + i * 4));
                if values.iter().all(|v| *v < -200.) || kind >= 4 || kind == 1 {
                    store.records[index][0x41] = 0;
                    store.set_status(index, u32::from(!values.iter().all(|v| *v < -200.)));
                } else {
                    let consecutive = u16at(&t, 0x34);
                    let delay = if consecutive >= 3 {
                        p.history_delay.wrapping_sub(1)
                    } else {
                        0
                    };
                    if consecutive >= 3 {
                        reports.data[2] = reports.data[2].wrapping_add(1);
                    }
                    let mut position = [0.; 2];
                    let consumed = if i32::from(t[0x41]) - 1 > i32::from(delay) {
                        t[0x41].wrapping_sub(delay)
                    } else {
                        store.set_status(index, 1);
                        position = [float(&t, 0x60 + ring * 0x30), float(&t, 0x64 + ring * 0x30)];
                        0
                    };
                    store.records[index][0x41] = consumed;
                    reports.emit(
                        store,
                        index,
                        Contact {
                            area: 0,
                            position,
                            strength: t[0x36],
                            split: 0,
                            valid: 1,
                            history: consumed.wrapping_sub(1),
                            peaks: 1,
                        },
                        p,
                        f,
                    )?;
                    reported = true;
                }
            }
        } else if status == 4 {
            let delay = t[0x41].saturating_sub(1);
            store.records[index][0x41] = delay;
            let offset =
                0x60 + (ring as i32 - i32::from(delay) + 10).rem_euclid(10) as usize * 0x30;
            let position = [float(&t, offset), float(&t, offset + 4)];
            if weak(position, p, f.heat) || lookup(&store.records[index]) {
                store.records[index][0x41] = 0;
                store.set_status(index, 0);
            } else {
                reports.emit(
                    store,
                    index,
                    Contact {
                        area: 0,
                        position,
                        strength: t[0x36],
                        split: 0,
                        valid: 1,
                        history: delay,
                        peaks: 1,
                    },
                    p,
                    f,
                )?;
                reported = true;
            }
        }
        store.tick(index, u8::from(reported));
    }
    reports.data[1] = f.posture;
    Ok(())
}
