//! Palm lifetime/maps and detector frame preparation over owned state.
use crate::detection::{put16, put32, u16at, u32at, Otfc, Store};
pub fn sequence_gap(previous: u16, current: u16) -> u16 {
    if current >= previous {
        current - previous
    } else {
        current + (previous ^ 65535)
    }
}
#[derive(Clone, Debug)]
pub struct Profile {
    pub enabled: bool,
    pub decay_limit: u16,
    pub rows: usize,
    pub columns: usize,
    pub shift: u32,
    pub dimensions: [u32; 2],
    pub spacing: u32,
    pub duration: u16,
    pub configured: u8,
}
pub struct Palm {
    pub profile: Profile,
    pub first: [u8; 2808],
    pub second: [u8; 2808],
    pub map_remaining: u8,
    pub map_previous: u16,
    pub remaining: u16,
    pub previous: u16,
    pub current: u16,
    pub active: u8,
}
impl Palm {
    pub fn new(profile: Profile) -> Result<Self, &'static str> {
        if profile.rows > 39 || profile.columns > 72 {
            return Err("Invalid palm dimensions");
        }
        Ok(Self {
            profile,
            first: [0; 2808],
            second: [0; 2808],
            map_remaining: 0,
            map_previous: 0,
            remaining: 0,
            previous: 0,
            current: 0,
            active: 0,
        })
    }
    pub fn decay(&mut self, sequence: u16) -> &'static str {
        if !self.profile.enabled || self.map_remaining == 0 {
            return "idle";
        }
        let gap = sequence_gap(self.map_previous, sequence);
        let decay = (gap / 10) as u8;
        if gap > self.profile.decay_limit || self.map_remaining <= decay {
            self.first.fill(0);
            self.second.fill(0);
            self.map_remaining = 0;
            self.map_previous = sequence;
            return "clear";
        }
        if gap < 10 {
            return "waiting";
        }
        let remainder = gap % 10;
        let stamp = if remainder <= sequence {
            sequence - remainder
        } else {
            remainder.wrapping_add(sequence ^ 65535)
        };
        for y in 0..self.profile.rows {
            for x in 0..self.profile.columns {
                let i = y * 72 + x;
                if self.first[i] != 0 {
                    if self.first[i] > decay {
                        self.first[i] -= decay;
                    } else {
                        self.first[i] = 0;
                        self.second[i] = 0;
                    }
                }
            }
        }
        self.map_remaining = self.map_remaining.wrapping_sub(decay);
        self.map_previous = stamp;
        "decay"
    }
    pub fn advance(&mut self, sequence: u16, pen: u8, source: u8) -> u8 {
        self.current = sequence;
        if self.remaining != 0 {
            self.remaining = self
                .profile
                .duration
                .saturating_sub(sequence_gap(self.previous, sequence));
        }
        self.active = u8::from(
            pen == 1 || self.remaining != 0 || (source == 1 && self.profile.configured == 1),
        );
        self.active
    }
    pub fn observe(&mut self) {
        self.previous = self.current;
        self.remaining = self.profile.duration;
    }
    pub fn lookup(&self, position: [f32; 2]) -> Result<[u8; 2], &'static str> {
        let [x, y] = position.map(|v| (v as i32) as u32);
        let [w, h] = self.profile.dimensions;
        if x >= w || y >= h {
            return Ok([0; 2]);
        }
        let half = self.profile.spacing >> 1;
        let shift = self.profile.shift & 63;
        let row = ((u64::from(y) + u64::from(half)) >> shift) & 65535;
        let col = ((u64::from(x) + u64::from(half)) >> shift) & 65535;
        let i = (row * 72 + col) as usize;
        if i >= self.first.len() {
            return Err("Palm lookup outside storage");
        }
        Ok([self.first[i], self.second[i]])
    }
    pub fn write(
        &mut self,
        bounds: [usize; 4],
        labels: &[u8],
        roots: &[u8; 256],
        wanted: u8,
        flag: u8,
        inline: bool,
    ) -> Result<usize, &'static str> {
        if !self.profile.enabled && !inline {
            return Ok(0);
        }
        let [left, top, right, bottom] = bounds;
        if left > right
            || top > bottom
            || right >= 288
            || bottom >= 288
            || labels.len() < (bottom + 1) * 288
        {
            return Err("Invalid palm write bounds");
        }
        let shift = self.profile.shift & 31;
        let mut selected = Vec::new();
        for y in top..=bottom {
            for x in left..=right {
                if roots[labels[y * 288 + x] as usize] == wanted {
                    let i = (y >> shift) * 72 + (x >> shift);
                    if i >= self.first.len() {
                        return Err("Palm write outside storage");
                    }
                    selected.push(i);
                }
            }
        }
        let decay = (self.profile.decay_limit / 10) as u8;
        for &i in &selected {
            self.first[i] = decay;
            self.second[i] = if inline { flag } else { flag & 1 };
        }
        self.map_remaining = decay;
        Ok(selected.len())
    }
}
#[derive(Default)]
pub struct Pending {
    pub counter: u16,
}
pub struct Preparation {
    pub pending_limit: u16,
    pub pending_gate: u16,
    pub high_noise_threshold: u16,
}
#[allow(clippy::too_many_arguments)]
pub fn prepare(
    store: &mut Store,
    palm: &mut Palm,
    otfc: &mut Otfc,
    pending: &mut Pending,
    sequence: u16,
    noise: &[u16],
    pen: u8,
    source: u8,
    p: &Preparation,
) -> (u16, u8) {
    if otfc.enabled {
        pending.counter = pending.counter.wrapping_add(1);
        let reset = pending.counter >= p.pending_limit;
        if reset {
            pending.counter = 0;
        }
        otfc.allowed = [1, 1, u8::from(pending.counter >= p.pending_gate)];
        if reset {
            otfc.aggregate = [255, 0, 255, 0];
        }
    }
    for index in 0..48 {
        if store.status(index) == 0 {
            continue;
        }
        let t = &mut store.records[index];
        t[0x46..0x48].fill(0);
        let ring = t[0x259] as usize;
        let slot = 0x78 + ring * 0x30;
        let kind = u32at(t, slot);
        let previous = u32at(t, 0x78 + ((ring + 9) % 10) * 0x30);
        let (kind, count) = if kind == 5 || (kind != 1 && previous == 5 && u16at(t, 0x2c) > 1) {
            let count = t[0x45].wrapping_sub(1);
            (if count == 0 { 4 } else { kind }, count)
        } else {
            (kind, 0)
        };
        put32(t, slot, kind);
        t[0x45] = count;
    }
    let maximum = noise.iter().copied().max().unwrap_or(0);
    let high = u8::from(!noise.is_empty() && maximum > p.high_noise_threshold);
    palm.advance(sequence, pen, source);
    palm.decay(sequence);
    (maximum, high)
}
pub struct Postprocess {
    pub state: [u8; 59],
}
impl Default for Postprocess {
    fn default() -> Self {
        Self { state: [0; 59] }
    }
}
impl Postprocess {
    pub fn run(&mut self, store: &mut Store, palm: &mut Palm) -> [u8; 2] {
        let s = &mut self.state;
        put16(s, 48, palm.remaining);
        put16(s, 50, palm.current);
        put16(s, 52, palm.previous);
        s[54] = palm.active;
        s[55] = 0;
        s[56] = 0;
        let (mut index, mut free) = (0, 0);
        if store.allocated != 0 {
            loop {
                let mut status = store.status(index);
                if status == 3 {
                    store.set_status(index, 0);
                    status = store.status(index);
                }
                if status == 0 {
                    if index >= 47 {
                        break;
                    }
                    free += 1;
                } else {
                    let t = &mut store.records[index];
                    t[0x40] = 0;
                    if status != 4 {
                        let kind = u32at(t, 0x78 + t[0x259] as usize * 0x30);
                        let count = s[56];
                        if kind == 5 {
                            let count = count.wrapping_add(1);
                            s[56] = count;
                            s[count as usize] = index as u8;
                        } else if kind == 1 {
                            s[count as usize] = index as u8;
                            s[56] = s[56].wrapping_add(1);
                            s[55] = s[55].wrapping_add(1);
                            let current = u16at(s, 50);
                            put16(s, 52, current);
                            put16(s, 48, palm.profile.duration);
                        }
                    }
                }
                index += 1;
                if index >= usize::from(store.allocated) + free {
                    break;
                }
            }
        }
        palm.remaining = u16at(s, 48);
        palm.current = u16at(s, 50);
        palm.previous = u16at(s, 52);
        palm.active = s[54];
        [s[55], s[56]]
    }
}
