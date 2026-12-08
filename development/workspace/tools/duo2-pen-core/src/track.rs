//! Owned pen-track state and report creation; allocation is caller controlled.
fn u16at(d: &[u8], o: usize) -> u16 {
    u16::from_le_bytes(d[o..o + 2].try_into().unwrap())
}
fn u32at(d: &[u8], o: usize) -> u32 {
    u32::from_le_bytes(d[o..o + 4].try_into().unwrap())
}
fn i32at(d: &[u8], o: usize) -> i32 {
    u32at(d, o) as i32
}
fn float(d: &[u8], o: usize) -> f32 {
    f32::from_bits(u32at(d, o))
}
fn put(d: &mut [u8], o: usize, v: u32) {
    d[o..o + 4].copy_from_slice(&v.to_le_bytes());
}
fn squared(v: [i32; 2]) -> u32 {
    v[0].wrapping_mul(v[0])
        .wrapping_add(v[1].wrapping_mul(v[1])) as u32
}
fn divide(a: f32, b: f32) -> f32 {
    if b != 0.0 {
        a / b
    } else if a == 0.0 {
        f32::NAN
    } else {
        f32::INFINITY.copysign(a)
    }
}
pub fn validity(s: &[u8; 0xb8]) -> u8 {
    let mut flags = s[0xa3];
    if s[0xb0] != 0 && u32at(s, 0xb4) != 1 && [0, 5].contains(&s[0x70]) {
        flags = 0;
    }
    if u32at(s, 0x88) != 2 {
        flags |= 16;
    }
    if s[0x70] == 5 && (i32at(s, 0x84) < 2 || s[0xa8] != 0) && (1..=4096).contains(&u16at(s, 2)) {
        flags |= 2;
    }
    if u16at(s, 0x6c) != 65535 {
        flags |= 8;
    }
    if u32at(s, 0x78) != 0 {
        flags |= 4;
    }
    flags
}
pub struct Track {
    pub data: [u8; 0x48],
    pub config: [u8; 0x30],
}
impl Track {
    pub fn reset(&mut self) {
        put(&mut self.data, 0x24, 0);
        self.data[0x10..0x18].fill(0);
        self.data[0x28] = 0;
        self.data[0x21] = 0x44;
        put(&mut self.data, 0x2c, 255);
    }
    pub fn valid_position(&mut self, xy: [i32; 2]) -> bool {
        let d = &mut self.data;
        let dt = d[0x28].wrapping_sub(d[0x30]);
        if u32at(d, 0x24) == 0 {
            d[0x30..0x44].fill(0);
            d[0x31] = 1;
        } else {
            let delta = [
                xy[0].wrapping_sub(i32at(d, 0x34)),
                xy[1].wrapping_sub(i32at(d, 0x38)),
            ];
            if d[0x31] != 0 {
                let threshold = u32::from(u16at(&self.config, 0x28));
                if threshold * threshold <= squared(delta) {
                    return false;
                }
                d[0x31] = 0;
            } else {
                let velocity = [float(d, 0x3c), float(d, 0x40)];
                let errors = std::array::from_fn(|i| {
                    delta[i]
                        .wrapping_neg()
                        .wrapping_add((velocity[i] * f32::from(dt)) as i32)
                });
                // Squaring in the reference is evaluated in binary64 then rounded to binary32.
                let speed = ((f64::from(velocity[0]).powi(2) as f32)
                    + (f64::from(velocity[1]).powi(2) as f32))
                    .sqrt();
                let threshold = ((speed * float(&self.config, 0x2c)) as i32)
                    .wrapping_add(i32::from(u16at(&self.config, 0x2a)));
                if threshold.wrapping_mul(threshold) as u32 <= squared(errors) {
                    return false;
                }
            }
            for (i, v) in delta.iter().enumerate() {
                put(d, 0x3c + 4 * i, divide(*v as f32, f32::from(dt)).to_bits());
            }
        }
        put(d, 0x34, xy[0] as u32);
        put(d, 0x38, xy[1] as u32);
        d[0x30] = d[0x28];
        true
    }
    pub fn transition(&mut self, s: &[u8; 0xb8], signal: u32) {
        let d = &mut self.data;
        let mut state = u32at(d, 0x24);
        let contact = u32at(s, 0x88);
        let tool = u32at(s, 0x78);
        if signal < 2 {
            put(d, 0x10, 0);
        } else if state != 0 && (tool != 3 || u32at(s, 0x74) == 6) {
            let count = u32at(d, 0x10).wrapping_add(1);
            put(d, 0x10, count);
            let offset = if s[0xa4] != 0 {
                0x22
            } else if [1, 3].contains(&state) {
                0x21
            } else {
                0x20
            };
            if count == u32::from(self.config[offset]) {
                put(d, 0x24, 0);
                return;
            }
        }
        match state {
            0 => {
                if signal < 2 {
                    state = if contact == 1 { 5 } else { 1 };
                }
            }
            1 => {
                if contact == 1 && (signal < 2 || s[0x70] == 5) {
                    state = if tool != 0 { 3 } else { 5 };
                }
            }
            2 => {
                if contact == 2 {
                    state = 5;
                    put(d, 0x14, 1);
                } else if contact == 0 {
                    state = 4;
                }
            }
            3 | 4 => {
                if contact == 2 {
                    state = 5;
                    put(d, 0x14, 1);
                } else {
                    state = if contact != 0 { 2 } else { 1 };
                }
            }
            5 => {
                if contact == 1 {
                    if tool != 0 {
                        state = 2;
                    }
                } else if contact == 0 {
                    state = 1;
                } else if contact == 2 {
                    let count = u32at(d, 0x14).wrapping_add(1);
                    put(d, 0x14, count);
                    if count >= u32::from(self.config[if s[0xa4] != 0 { 0x24 } else { 0x23 }]) {
                        state = 1;
                    }
                }
            }
            _ => {}
        }
        put(d, 0x24, state);
    }
    pub fn rate(&mut self, r: &mut [u8; 0xc8]) {
        let mask = match u32at(r, 0xa0) {
            6 => 1,
            7 => 4,
            8 => 64,
            11 => 16,
            _ => return,
        };
        let d = &mut self.data;
        let mut flags = if r[0xb6] != 0 {
            d[0x21] | (mask << 1)
        } else {
            d[0x21] & !(mask << 1)
        };
        if r[0xad] & 1 == 0 {
            d[0x21] = flags & !mask;
            return;
        }
        flags |= mask;
        d[0x21] = flags;
        let selected = d[0x18..0x21]
            .iter()
            .copied()
            .find(|v| v & !flags == 0)
            .unwrap_or(0x55);
        if selected & mask == 0 {
            r[0xad] &= 254;
        }
    }
    pub fn update(
        &mut self,
        s: &[u8; 0xb8],
        current: &mut [u8; 0xc8],
        allocate: impl FnOnce() -> Option<[u8; 0xc8]>,
    ) -> (u32, Option<u32>, Option<[u8; 0xc8]>) {
        let previous = u32at(&self.data, 0x24);
        let mut flags = validity(s);
        current[0xad] &= 254;
        self.data[0x28] = self.data[0x28].wrapping_add(1);
        let kind = s[0x70];
        if kind == 7 {
            flags &= 0xf6;
            put(&mut self.data, 0x24, 0);
        } else {
            if kind == 8 {
                if u32at(&self.data, 0x24) == 0 {
                    return (0, Some(0), None);
                }
                flags &= 254;
            }
            let mut signal = u32at(s, 0x84);
            if flags & 1 == 0
                || !self.valid_position([
                    i32at(s, 0x64).wrapping_add(i32at(s, 0x54)),
                    i32at(s, 0x68).wrapping_add(i32at(s, 0x58)),
                ])
            {
                flags &= 254;
                signal = 3;
            }
            self.transition(s, signal);
            if flags & 1 != 0
                && [2, 5].contains(&u32at(&self.data, 0x24))
                && u32at(&self.data, 0x2c) == 255
            {
                put(&mut self.data, 0x2c, u32::from(s[0xa1]));
            }
        }
        let state = u32at(&self.data, 0x24);
        if previous == 0 && state == 0 {
            return (0, Some(state), None);
        }
        let Some(mut r) = allocate() else {
            return (u32::MAX, None, None);
        };
        for (target, start, size) in [
            (0, 0x54, 8),
            (0xa0, 0x74, 4),
            (0x24, 0x5c, 8),
            (0x84, 0x6c, 4),
            (0x88, 2, 2),
            (0x94, 0x78, 4),
            (0xac, 0x80, 1),
            (0x98, 0x88, 4),
            (0xb4, 0xa1, 1),
            (0x20, 0, 2),
            (0xb6, 0xa0, 1),
            (0xb5, 0xa2, 1),
            (0xb8, 0xa5, 1),
            (0xb0, 0x9c, 4),
            (0xb9, 0xa6, 1),
            (0xba, 0xa7, 1),
            (0xbb, 0xa8, 1),
            (0xa4, 0x70, 1),
            (0xc, 0xac, 4),
            (0xc0, 0xb4, 4),
            (0x34, 4, 0x50),
            (0x8c, 0x94, 8),
        ] {
            r[target..target + size].copy_from_slice(&s[start..start + size]);
        }
        r[0x9c] = s[0x7c];
        r[0xad] = flags;
        put(&mut r, 0xa8, state);
        r[8] = self.data[0x28];
        r[0xb7] = 0;
        r[0x10] = 0;
        r[0xbc] = u8::from(u32at(&self.data, 0x2c) == 1);
        if [3, 4].contains(&state) {
            put(&mut r, 0x98, 2);
            r[0xad] &= 0xef;
        } else if state == 0 {
            put(&mut r, 0x98, 0);
            return (0, Some(state), Some(r));
        } else if state == 1 {
            put(&mut r, 0x98, 0);
            r[0xad] |= 16;
        }
        if flags & 1 != 0 {
            *current = r;
        }
        self.rate(&mut r);
        (0, Some(state), Some(r))
    }
}
