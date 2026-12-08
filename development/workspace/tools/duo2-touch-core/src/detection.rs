//! Owned fixed-size detection records, preserving the reconstructed byte schema.
use crate::features::Blob;
pub const RECORD_SIZE: usize = 0x25c;
pub const BLOB_SIZE: usize = 0xb0;
pub type Record = [u8; RECORD_SIZE];
pub type EncodedBlob = [u8; BLOB_SIZE];
pub(crate) fn u16at(b: &[u8], o: usize) -> u16 {
    u16::from_le_bytes(b[o..o + 2].try_into().unwrap())
}
pub(crate) fn u32at(b: &[u8], o: usize) -> u32 {
    u32::from_le_bytes(b[o..o + 4].try_into().unwrap())
}
pub(crate) fn float(b: &[u8], o: usize) -> f32 {
    f32::from_bits(u32at(b, o))
}
pub(crate) fn put16(b: &mut [u8], o: usize, v: u16) {
    b[o..o + 2].copy_from_slice(&v.to_le_bytes());
}
pub(crate) fn put32(b: &mut [u8], o: usize, v: u32) {
    b[o..o + 4].copy_from_slice(&v.to_le_bytes());
}
pub(crate) fn putf(b: &mut [u8], o: usize, v: f32) {
    put32(b, o, v.to_bits());
}
fn copy(t: &mut [u8], dst: usize, b: &[u8], src: usize, n: usize) {
    t[dst..dst + n].copy_from_slice(&b[src..src + n]);
}
#[derive(Clone, Debug)]
pub struct Otfc {
    pub enabled: bool,
    pub threshold: f32,
    pub delay: u8,
    pub limits: [u16; 2],
    pub quality_limit: u8,
    pub aggregate: [u16; 4],
    pub allowed: [u8; 3],
}
impl Otfc {
    fn update(&mut self, t: &mut Record) {
        if !self.enabled {
            return;
        }
        let dx = float(t, 0x1c);
        let dy = float(t, 0x20);
        let distance = dx * dx + dy * dy;
        let mut state = u32at(t, 0x48);
        let mut streak = t[0x4c];
        if state == 1 {
            if distance >= self.threshold {
                streak = 0;
                self.allowed[0] = 0;
            } else {
                streak = streak.wrapping_add(1);
                if streak > self.delay {
                    streak = 0;
                    state = 0;
                } else {
                    self.allowed[0] = 0;
                }
            }
        } else if distance >= self.threshold {
            state = 1;
            self.allowed[0] = 0;
        }
        if t[0x36] < self.quality_limit {
            self.allowed[1] = 0;
        }
        if state == 1 {
            self.aggregate = [
                self.aggregate[0].min(u16at(t, 0x24)),
                self.aggregate[1].max(u16at(t, 0x28)),
                self.aggregate[2].min(u16at(t, 0x26)),
                self.aggregate[3].max(u16at(t, 0x2a)),
            ];
            if i32::from(self.aggregate[1]) - i32::from(self.aggregate[0])
                > i32::from(self.limits[0])
                || i32::from(self.aggregate[3]) - i32::from(self.aggregate[2])
                    > i32::from(self.limits[1])
            {
                self.allowed[2] = 0;
            }
        }
        put32(t, 0x48, state);
        t[0x4c] = streak;
    }
}
pub struct Store {
    pub records: Box<[Record; 48]>,
    pub active: u8,
    pub allocated: u8,
}
impl Default for Store {
    fn default() -> Self {
        Self {
            records: Box::new([[0; RECORD_SIZE]; 48]),
            active: 0,
            allocated: 0,
        }
    }
}
impl Store {
    pub fn status(&self, i: usize) -> u32 {
        u32at(&self.records[i], 0x3c)
    }
    pub fn set_status(&mut self, i: usize, new: u32) {
        if new > 4 {
            return;
        }
        let old = self.status(i);
        let active = matches!(old, 1 | 2);
        if new == 0 {
            if old != 0 {
                self.allocated = self.allocated.saturating_sub(1);
                if active {
                    self.active = self.active.saturating_sub(1);
                }
            }
        } else if matches!(new, 1 | 2) {
            if old == 0 {
                self.allocated = self.allocated.wrapping_add(1);
            }
            if !active {
                self.active = self.active.wrapping_add(1);
            }
        } else if active {
            self.active = self.active.saturating_sub(1);
        }
        put32(&mut self.records[i], 0x3c, new);
    }
    pub fn set_kind(&mut self, i: usize, kind: u32) {
        let t = &mut self.records[i];
        let offset = 0x78 + t[0x259] as usize * 0x30;
        put32(t, offset, kind);
    }
    pub fn tick(&mut self, i: usize, flag: u8) {
        let t = &mut self.records[i];
        let kind = u32at(t, 0x78 + t[0x259] as usize * 0x30);
        let (mut a, mut b) = (u16at(t, 0x250), u16at(t, 0x252));
        if kind < 6 {
            if kind == 4 {
                a = a.wrapping_add(1);
                b = 0;
            } else {
                a = 0;
                b = b.wrapping_add(1);
            }
        }
        let consecutive = if flag == 1 {
            u16at(t, 0x34).wrapping_add(1)
        } else {
            0
        };
        put16(t, 0x250, a);
        put16(t, 0x252, b);
        put16(t, 0x34, consecutive);
    }
    pub fn open(
        &mut self,
        b: &EncodedBlob,
        strength: f32,
        threshold: f32,
        count: usize,
        frame: u8,
    ) -> Option<usize> {
        let slot = (0..48).find(|i| self.status(*i) == 0)?;
        if strength.is_nan() || threshold.is_nan() || strength <= threshold || b[0x40] == 5 {
            return None;
        }
        self.set_status(slot, 1);
        let t = &mut self.records[slot];
        for o in [0x252, 0x34, 0x40] {
            put16(t, o, 0);
        }
        for o in [0x250, 0x2c] {
            put16(t, o, 1);
        }
        for o in [0x1c, 0x20, 0x48, 0x5c] {
            put32(t, o, 0);
        }
        for o in [0x259, 0x46, 0x4c, 0x58] {
            t[o] = 0;
        }
        t[0x47] = 1;
        t[0x25a] = frame;
        for o in [0, 0x240, 0x248, 0x60] {
            copy(t, o, b, 0x24, 8);
        }
        copy(t, 0x24, b, 0x30, 8);
        for (o, src) in [
            (0x254, 0x38),
            (0x30, 0x3c),
            (0x2e, 0x38),
            (0x32, 0x3e),
            (0x7c, 0x38),
        ] {
            copy(t, o, b, src, 2);
        }
        t[0x37] = b[0x41];
        t[0x43] = b[0x48];
        t[0x44] = u8::from(u16at(b, 0x38) == 1);
        t[0x42] = u8::from(count < 2);
        t[0x256] = b[0x49];
        t[0x257] = b[0x4a];
        t[0x258] = u8::from(b[0x49] != 1);
        for o in [0x50, 0x54] {
            putf(t, o, b[0x4e] as f32);
        }
        for o in [8, 0x68] {
            copy(t, o, b, 0xa0, 16);
        }
        t[0x80..0x90].fill(0);
        put32(t, 0x78, 4);
        t[0x36] = b[0x4c];
        copy(t, 0x18, b, 0x2c, 4);
        Some(slot)
    }
    pub fn update(
        &mut self,
        i: usize,
        b: &EncodedBlob,
        count: usize,
        weight: f32,
        frame: u8,
        otfc: &mut Otfc,
    ) -> &'static str {
        let t = &mut self.records[i];
        let age = u32::from(u16at(t, 0x2c)) + 1;
        put16(t, 0x2c, age as u16);
        t[0x47] = 1;
        copy(t, 0x30, b, 0x3c, 2);
        for axis in 0..2 {
            let pos = float(b, 0x24 + 4 * axis);
            let low = float(t, 0x240 + 4 * axis);
            let high = float(t, 0x248 + 4 * axis);
            putf(t, 0x240 + 4 * axis, if low < pos { low } else { pos });
            putf(t, 0x248 + 4 * axis, if high > pos { high } else { pos });
            let delta = pos - float(t, 4 * axis);
            putf(t, 0x1c + 4 * axis, delta);
            copy(t, 4 * axis, b, 0x24 + 4 * axis, 4);
        }
        copy(t, 0x24, b, 0x30, 8);
        copy(t, 0x2e, b, 0x38, 2);
        let area = u16at(b, 0x38);
        let maximum = u16at(t, 0x254).max(area);
        put16(t, 0x254, maximum);
        t[0x37] = b[0x41];
        t[0x43] &= b[0x48];
        t[0x42] &= u8::from(count < 2);
        t[0x44] &= u8::from(area == 1);
        let peak = b[0x4e] as f32;
        let old = float(t, 0x54);
        putf(t, 0x54, if old > peak { old } else { peak });
        let sum = float(t, 0x50) + peak;
        putf(t, 0x50, sum);
        if age == 2 {
            t[0x256] &= b[0x49];
            t[0x257] &= b[0x4a];
        }
        let mut path = "hold";
        if b[0x49] == 0 || t[0x258] == 0 {
            if u16at(t, 0x252) == 0 {
                copy(t, 0x18, b, 0x2c, 4);
                path = "direct";
            } else {
                let radius = weight * float(b, 0x2c) + (1. - weight) * float(t, 0x18);
                putf(t, 0x18, radius);
                path = "smooth";
            }
        }
        if t[0x258] == 0 {
            t[0x258] = u8::from(b[0x49] != 1);
        }
        let old = t[0x259];
        let new = old.wrapping_add(1) % 10;
        t[0x259] = new;
        let dst = 0x60 + new as usize * 0x30;
        let src = 0x60 + old as usize * 0x30;
        t.copy_within(src + 0x18..src + 0x1c, dst + 0x18);
        copy(t, dst + 8, b, 0xa0, 16);
        copy(t, 8, b, 0xa0, 16);
        copy(t, dst, b, 0x24, 8);
        copy(t, dst + 0x1c, b, 0x38, 2);
        t[0x25a] |= frame;
        t[0x36] = t[0x36].min(b[0x4c]);
        copy(t, 0x32, b, 0x3e, 2);
        otfc.update(t);
        path
    }
}
pub fn encode(feature: &Blob, scores: [f32; 4]) -> Result<EncodedBlob, &'static str> {
    if feature.peaks.len() > 10 {
        return Err("Too many detector peaks");
    }
    let b = &feature.component;
    let mut out = [0; BLOB_SIZE];
    for (i, v) in b.moments.iter().enumerate() {
        putf(&mut out, i * 4, *v);
    }
    for (i, v) in [
        feature.halo_sum,
        feature.position[0],
        feature.position[1],
        feature.radius,
    ]
    .iter()
    .enumerate()
    {
        putf(&mut out, 0x20 + i * 4, *v);
    }
    for (i, v) in b.bounds.iter().enumerate() {
        put16(&mut out, 0x30 + i * 2, *v as u16);
    }
    put16(&mut out, 0x38, b.count);
    put16(&mut out, 0x3a, b.max_count);
    put16(&mut out, 0x3c, b.index as u16);
    put16(&mut out, 0x3e, feature.angle as u16);
    out[0x40..0x44].copy_from_slice(&[b.state, b.label, (b.index + 1) as u8, feature.forced]);
    put32(&mut out, 0x44, feature.border as u32);
    out[0x48..0x4c].copy_from_slice(&feature.flags);
    out[0x4c..0x50].copy_from_slice(&[
        b.minimum,
        feature.peaks.len() as u8,
        feature.active_peaks as u8,
        feature.pen_rejected,
    ]);
    for (i, [x, y, flag]) in feature.peaks.iter().enumerate() {
        put16(&mut out, 0x50 + i * 6, *x as u16);
        put16(&mut out, 0x52 + i * 6, *y as u16);
        out[0x54 + i * 6] = *flag as u8;
    }
    for (i, v) in [feature.shape[0], feature.shape[1], feature.halo]
        .iter()
        .enumerate()
    {
        putf(&mut out, 0x8c + i * 4, *v);
    }
    for (i, pair) in feature.topography.iter().enumerate() {
        out[0x98 + i * 2..0x9a + i * 2].copy_from_slice(pair);
    }
    put16(&mut out, 0x9e, feature.area);
    for (i, v) in scores.iter().enumerate() {
        putf(&mut out, 0xa0 + i * 4, *v);
    }
    Ok(out)
}
