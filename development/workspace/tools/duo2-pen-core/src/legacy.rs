//! Owned legacy pulse, button hysteresis and fragmented identity decoding.
use crate::snapshot::*;
pub fn maximum(values: [u32; 3]) -> (u8, u32) {
    let magnitudes =
        std::array::from_fn::<_, 3, _>(|i| (f64::from(values[i]) * [1.14, 0.62, 0.57][i]) as u32);
    let mut best = 0;
    for i in 1..3 {
        if magnitudes[i] > magnitudes[best] {
            best = i;
        }
    }
    (best as u8 + 2, magnitudes[best])
}
pub fn analyze(first: u8, second: u8, signals: [i16; 4]) -> Result<(u8, u8), String> {
    if first > 1 || second > 1 {
        return Err("Flags must be binary".into());
    }
    let [a, b, c, d] = signals.map(|v| i32::from(v) >> 4);
    let dot = a * c + b * d;
    Ok((
        if dot > 0 { 1 } else { first },
        if dot < 0 { 1 } else { second },
    ))
}
pub fn combine(
    mut port: u32,
    previous: u32,
    mut first: u8,
    mut second: u8,
    mappings: [u8; 2],
) -> Result<(u32, u8, u8), String> {
    if port > 2 || previous > 2 {
        return Err("Unmodeled port".into());
    }
    if first > 1 || second > 1 {
        return Err("Flags must be binary".into());
    }
    let [e1, e2] = mappings.map(|v| v == 8);
    if port == 2 && previous == 1 {
        if first != 0 && e1 || second != 0 && e2 {
            port = 1;
        }
        if first != 0 && !e1 || second != 0 && !e2 {
            return Ok((1, u8::from(e1), u8::from(e2)));
        }
    } else if port == 2 && previous == 0 {
        if first != 0 && e1 || second != 0 && e2 {
            port = 0;
            first = 0;
            second = 0;
        }
        if first != 0 && !e1 || second != 0 && !e2 {
            port = 0;
        }
    } else if port == 1 && (first != 0 && !e1 || second != 0 && !e2) {
        port = 0;
    }
    Ok((port, first, second))
}
pub fn parse_data(data: &mut [u8; 0x34]) {
    let word = u16at(data, 8);
    let bit = |n| (word >> n) & 1;
    for (i, (a, b, c)) in [
        (6, 7, 9),
        (6, 8, 9),
        (6, 7, 8),
        (10, 11, 13),
        (10, 12, 13),
        (10, 11, 12),
    ]
    .into_iter()
    .enumerate()
    {
        if bit(i) != bit(a) ^ bit(b) ^ bit(c) {
            return;
        }
    }
    let fragment = u32::from(word >> 6 & 7);
    let wide = bit(13) != 0;
    let index = u32::from(word >> 9 & if wide { 15 } else { 3 });
    let offset = if wide {
        0
    } else {
        [0xc, 0x10, 0x18, 0x14][(word >> 11 & 3) as usize]
    };
    let (mut value, mut mask) = if wide {
        (u32at(data, offset), u32at(data, offset + 4))
    } else {
        (u16at(data, offset) as u32, u16at(data, offset + 2) as u32)
    };
    let shift = (index * 3) & 31;
    let shifted = fragment.wrapping_shl(shift);
    let flag = 1u32 << index;
    if mask & flag != 0 {
        if value & 7u32.wrapping_shl(shift) == shifted {
            return;
        }
        value = shifted;
        mask = flag;
    } else {
        value |= shifted;
        mask |= flag;
    }
    if wide {
        put32(data, offset, value);
        put32(data, offset + 4, mask);
    } else {
        put16(data, offset, value as u16);
        put16(data, offset + 2, mask as u16);
    }
}
pub struct Legacy {
    pub data: [u8; 0x34],
}
impl Legacy {
    pub fn reset(&mut self) {
        self.data[..8].fill(0);
        self.data[0x28..0x2d].fill(0);
        self.data[0x30..0x34].fill(0);
    }
    pub fn update(
        &mut self,
        output: &mut [u8; 16],
        mode: u8,
        magnitudes: [u32; 4],
        signals: [i16; 4],
        threshold: u32,
        mappings: [u8; 2],
    ) -> Result<(), String> {
        let [reference, a, b, c] = magnitudes;
        let (selected, magnitude) = maximum([a, b, c]);
        let (mut port, pulse) = if f64::from(magnitude) < f64::from(reference) * 0.8 {
            (1, 1)
        } else if f64::from(magnitude) <= f64::from(reference) * 1.2 {
            (2, 1)
        } else {
            (0, selected)
        };
        let (mut count, mut enabled) = (self.data[0x28], self.data[0x29] != 0);
        let found = if pulse == 1 {
            if count == 0 {
                count = 1;
                enabled = true;
                true
            } else {
                enabled
            }
        } else {
            if count != 0 {
                count -= 1;
                if count == 0 {
                    enabled = false;
                }
            }
            u64::from(threshold) * u64::from(reference) <= u64::from(magnitude) * 100
        };
        self.data[0x28] = count;
        self.data[0x29] = u8::from(enabled);
        if !found {
            return Ok(());
        }
        let mut previous = u32at(&self.data, 0x30);
        let (mut first, mut second) = (0, 0);
        if pulse == 1 {
            (first, second) = analyze(0, 0, signals)?;
            (port, first, second) = combine(port, previous, first, second, mappings)?;
        }
        if port > 2 || previous > 2 {
            return Err("Unmodeled port".into());
        }
        let (mut zero, mut one, mut valid) =
            (self.data[0x2a], self.data[0x2b], self.data[0x2c] != 0);
        if mode != 3 {
            zero = 0;
            one = 0;
            valid = false;
            previous = port;
        } else {
            if port == 0 {
                one = 0;
                zero = zero.wrapping_add(1);
                if zero >= 3 {
                    zero = 3;
                    valid = true;
                    previous = 0;
                }
            } else if port == 1 {
                zero = 0;
                one = one.wrapping_add(1);
                if one >= 3 {
                    one = 3;
                    valid = true;
                    previous = 1;
                }
            } else {
                previous = port;
            }
            if !valid {
                previous = port;
            } else if previous != port {
                if previous == 1 {
                    (first, second) = (u8::from(mappings[0] == 8), u8::from(mappings[1] == 8));
                } else if previous == 0 {
                    if mappings[0] == 8 {
                        first = 0;
                    }
                    if mappings[1] == 8 {
                        second = 0;
                    }
                }
            }
        }
        self.data[0x2a] = zero;
        self.data[0x2b] = one;
        self.data[0x2c] = u8::from(valid);
        put32(&mut self.data, 0x30, previous);
        let (mut identity, mut battery) = (0, 0);
        if pulse != 1 && previous == 0 {
            let (word, count) = if pulse == 2 {
                (0, 0)
            } else {
                (
                    u16at(&self.data, 8).wrapping_shl(1) | u16::from(pulse == 4),
                    u16at(&self.data, 10).wrapping_add(1),
                )
            };
            put16(&mut self.data, 8, word);
            put16(&mut self.data, 10, count);
            if count == 14 {
                parse_data(&mut self.data);
            }
            if self.data[0xe] & 1 != 0 {
                battery = if u16at(&self.data, 0xc) != 0 { 1 } else { 2 };
                self.data[0xe..0x10].fill(0);
            }
            if u32at(&self.data, 4) == 0x7ff {
                identity = u32at(&self.data, 0);
                self.data[..8].fill(0);
            }
        }
        put32(output, 0, identity);
        put32(output, 4, battery);
        output[8] = first;
        output[9] = second;
        put32(output, 12, previous);
        Ok(())
    }
}
