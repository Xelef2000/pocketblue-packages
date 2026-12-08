//! Bounded digital pen symbol and button decoding.
use crate::snapshot::*;
#[derive(Default)]
pub struct Button {
    pub state: u32,
    pub pending: bool,
    pub count: u8,
}
impl Button {
    pub fn update(&mut self, signal: u8) -> Result<u32, String> {
        if signal > 3 || self.state > 2 {
            return Err("Unmodeled button state/input".into());
        }
        if signal == 0 {
            self.state = 2;
            self.pending = false;
            self.count = 0;
        } else if self.state == 0 {
            if signal == 3 {
                self.state = 1;
                self.pending = false;
            }
        } else if signal == 1 {
            self.state = 0;
        } else if signal == 2 {
            if self.pending {
                self.state = 0;
            } else {
                self.pending = true;
            }
        } else if self.state == 2 && signal == 3 {
            self.pending = false;
            self.count = self.count.wrapping_add(1);
            if self.count >= 4 {
                self.state = 1;
            }
        }
        Ok(self.state)
    }
}
fn inc(data: &mut [u8], off: usize) {
    let v = u32at(data, off).wrapping_add(1);
    put32(data, off, v);
}
fn reset_aggregation(data: &mut [u8; 0xd0]) {
    data[0xb0] = 0;
    data[0xa7..0xa9].fill(0);
    data[0xac..0xb0].fill(0);
    data[0x28..0x4c].fill(0);
}
pub fn crc4(bits: [u8; 36]) -> Result<bool, String> {
    if bits.iter().any(|b| *b > 1) {
        return Err("CRC requires 36 Boolean bits".into());
    }
    let mut s = [bits[4], bits[5], bits[6], bits[7] ^ bits[4]];
    for bit in &bits[8..] {
        s = [s[1], s[2], s[3], s[1] ^ s[0] ^ bit];
    }
    Ok(bits[..4] == [s[1] ^ s[0], s[2] ^ s[1], s[3] ^ s[2], s[3]])
}
fn parse_bits(data: &mut [u8; 0xd0], thresholds: [u32; 2]) -> u8 {
    data[0x9c..0xa7].fill(0);
    data[0xb3..0xb5].fill(0);
    let (mut low, mut high) = (1, 0);
    for index in 0..16 {
        let bit = data[0x4c + index];
        let power = i32at(data, 0x5c + index * 4);
        let magnitude = power.wrapping_abs();
        let weak = magnitude < (f64::from(thresholds[usize::from(bit == 0)]).sqrt() as i64) as i32;
        if weak {
            data[0xb3] += 1;
            if index > 7 {
                data[0xb4] += 1;
            }
        }
        if index < 11 {
            if index > 3 && index != 8 {
                data[0xa2 - low] = bit;
                low += 1;
            }
        } else {
            data[0xa2 + high] = bit;
            high += 1;
        }
    }
    data[0xa2] | data[0xa3] << 1 | data[0xa4] << 2
}
fn hamming(data: &mut [u8; 0xd0]) -> (bool, u8) {
    let permutation = [15, 0, 1, 3, 7, 2, 4, 5, 6, 8, 9, 10, 11, 12, 13, 14];
    let mut bits = [0u8; 16];
    let mut delta = 1;
    for index in 0..16 {
        let target = if index < 5 - delta {
            permutation[index]
        } else if index == 8 {
            delta = 0;
            7
        } else {
            permutation[index + delta]
        };
        bits[target] = data[0x4c + index];
    }
    let mut parity = [1u8; 5];
    for (index, bit) in bits[..15].iter().enumerate() {
        for (row, mask) in [0x5555, 0x6666, 0x7878].into_iter().enumerate() {
            if mask >> index & 1 != 0 {
                parity[row] ^= bit;
            }
        }
        if index >= 7 {
            parity[3] ^= bit;
        }
        parity[4] ^= bit;
    }
    parity[4] ^= bits[15];
    let check = if parity[..3].iter().all(|v| *v == 0) {
        parity[3] ^ 1
    } else {
        0
    };
    // The reference parity expression simplifies to this check.
    let valid = check != 0;
    data[0x4c..0x5c].fill(0);
    if valid {
        inc(data, 0xc);
    } else {
        reset_aggregation(data);
        inc(data, 4);
    }
    (valid, parity[3])
}
pub struct Hasta {
    pub data: [u8; 0xd0],
    pub thresholds: [u32; 2],
}
impl Hasta {
    fn button(&mut self, signal: u8) -> Result<u32, String> {
        let mut b = Button {
            state: u32at(&self.data, 0xb8),
            pending: self.data[0xbc] != 0,
            count: self.data[0xbd],
        };
        let r = b.update(signal)?;
        put32(&mut self.data, 0xb8, b.state);
        self.data[0xbc] = u8::from(b.pending);
        self.data[0xbd] = b.count;
        Ok(r)
    }
    pub fn no_detection(&mut self, output: &mut [u8; 24]) -> Result<(), String> {
        put32(output, 8, self.button(3)?);
        output[..4].fill(0);
        output[16..20].fill(0);
        output[12] = 0;
        output[13] = 1;
        output[4] = 255;
        output[20..22].fill(0);
        Ok(())
    }
    fn pen_id(&mut self, kind: u8, cycle: u32, output: &mut [u8; 24]) -> Result<bool, String> {
        if kind > 1 {
            return Ok(false);
        }
        let d = &mut self.data;
        if kind == 0 {
            if d[0xa7] != 0 {
                reset_aggregation(d);
                return Ok(false);
            }
            d[0xa7] = 1;
            d[0xb0] = d[0xa8];
        }
        let count = d[0xa8] as usize;
        if count >= 6 {
            return Err("Invalid pen identity aggregation count".into());
        }
        if count != 0 && u32at(d, 0xac).wrapping_add(1) != cycle {
            reset_aggregation(d);
            return Ok(false);
        }
        put32(d, 0xac, cycle);
        d.copy_within(0x9c..0xa2, 0x28 + count * 6);
        d[0xa8] = count as u8 + 1;
        if count == 5 {
            if d[0xa7] == 0 {
                reset_aggregation(d);
                return Ok(false);
            }
            let start = d[0xb0] as usize * 6;
            if start >= 36 {
                return Err("Invalid pen identity start index".into());
            }
            let bits = std::array::from_fn(|i| d[0x28 + (start + i) % 36]);
            if crc4(bits)? {
                let value = bits[4..]
                    .iter()
                    .fold(0u32, |v, b| (v << 1) | u32::from(*b != 0));
                put32(output, 0, value);
                output[20] = 1;
                inc(d, 0x10);
            } else {
                inc(d, 0x1c);
            }
            reset_aggregation(d);
        }
        output[12] = d[0xa5];
        Ok(true)
    }
    fn local_id(&mut self, kind: u8, cycle: u32) -> (u8, u8) {
        let delta = cycle.wrapping_sub(u32at(&self.data, 0xc8));
        put32(&mut self.data, 0xc8, cycle);
        (
            u8::from(delta > 5),
            self.data[0x9d] | self.data[0x9c] << 1 | (kind & 1) << 2,
        )
    }
    fn buttons(&self, output: &mut [u8; 24]) -> u8 {
        output[12] = self.data[0xa5];
        match self.data[0x9d] | self.data[0x9c] << 1 {
            1 => 0,
            0 => 1,
            _ => 3,
        }
    }
    #[allow(clippy::too_many_arguments)]
    pub fn run(
        &mut self,
        output: &mut [u8; 24],
        bits: &[u8],
        powers: &[i32],
        count: usize,
        mode: u8,
        valid: bool,
        cycle: u32,
    ) -> Result<(), String> {
        output[..4].fill(0);
        output[12] = 0;
        put32(output, 8, 1);
        output[16..20].fill(0);
        output[4] = 255;
        output[20..23].fill(0);
        output[13] = u8::from(mode != 6);
        if mode == 6 {
            self.data[0xb1] = 0;
        }
        let mut signal = 3;
        if !valid {
            reset_aggregation(&mut self.data);
            self.data[0x4c..0x5c].fill(0);
            inc(&mut self.data, 0x14);
        } else if ![6, 7].contains(&mode) {
            return Ok(());
        } else {
            if count > 8 || bits.len() < count || powers.len() < count {
                return Err("Unbounded Hasta input span".into());
            }
            // Decoded symbols are Boolean. Reject malformed bytes before bit arithmetic.
            if bits[..count].iter().any(|b| *b > 1) {
                return Err("nonboolean Hasta symbol".into());
            }
            let half = count / 2;
            for (bank, base) in (if mode == 6 { [12, 4] } else { [8, 0] })
                .into_iter()
                .enumerate()
            {
                for index in 0..half {
                    let target = base + half - index - 1;
                    self.data[0x4c + target] = bits[bank * half + index];
                    put32(
                        &mut self.data,
                        0x5c + target * 4,
                        powers[bank * half + index] as u32,
                    );
                }
            }
            self.data[0xb1] |= if mode == 6 { 1 } else { 2 };
            if self.data[0xb1] != 3 {
                return Ok(());
            }
            self.data[0xb1] = 0;
            let kind = parse_bits(&mut self.data, self.thresholds);
            let (valid_word, corrupt) = if self.data[0xb3] <= 3 {
                hamming(&mut self.data)
            } else {
                (false, 0)
            };
            if !valid_word {
                reset_aggregation(&mut self.data);
                inc(&mut self.data, 0x20);
                if corrupt != 0 || self.data[0xb4] != 0 {
                    inc(&mut self.data, 0x24);
                } else if kind == 6 {
                    signal = self.buttons(output);
                } else if kind < 2 {
                    signal = 2;
                } else if [4, 5].contains(&kind) {
                    (output[22], output[4]) = self.local_id(kind, cycle);
                }
            } else {
                match kind {
                    0 | 1 => {
                        if self.pen_id(kind, cycle, output)? {
                            output[21] = 1;
                            signal = 2;
                        }
                    }
                    2 => {
                        let d = &self.data;
                        let k = d[0x9e] | d[0x9c] << 2 | d[0x9d] << 1;
                        let value = if k == 1 {
                            let v = d[0xa1] | d[0x9f] << 2 | d[0xa0] << 1;
                            if v == 0 {
                                4
                            } else {
                                v
                            }
                        } else {
                            0
                        };
                        put32(output, 16, value as u32);
                    }
                    4 | 5 => (output[22], output[4]) = self.local_id(kind, cycle),
                    6 => signal = self.buttons(output),
                    _ => (),
                }
            }
        }
        put32(output, 8, self.button(signal)?);
        Ok(())
    }
}

pub struct DigitalPost {
    pub data: [u8; 0x1708],
    pub mappings: [u8; 2],
    pub thresholds: [u32; 2],
}
impl DigitalPost {
    pub fn update(&mut self, source: &[u8; 0x150]) -> Result<(), String> {
        let detection = i32at(source, 0xd0);
        if source[0xb0] != 4 {
            let d = &mut self.data;
            if detection < 2 {
                let (first, second) = (source[0xdc] == 1, source[0xdd] == 1);
                let mut mapping = if first != second {
                    self.mappings[usize::from(!first)]
                } else {
                    0
                };
                if mapping == 128 {
                    mapping = 0;
                }
                put32(
                    d,
                    0x168c,
                    match mapping {
                        4 => 2,
                        8 => 3,
                        _ => 1,
                    },
                );
                if u32at(source, 0xb8) != 0 {
                    put32(d, 0x1660, u32at(source, 0xb8));
                    d[0x1694] = 0;
                } else if u32at(d, 0x1658) == 2 && ![4, 8].contains(&mapping) {
                    if d[0x1694] < 90 {
                        d[0x1694] += 1;
                    } else {
                        put32(d, 0x1660, 1);
                    }
                }
                if u32at(source, 0x1c) != 0 {
                    put32(d, 0x1688, u32at(source, 0x1c));
                }
            } else if detection == 3
                && u32at(d, 0x1658) == 1
                && source[0xdc] == 0
                && source[0xdd] == 0
            {
                d[0x1700] = d[0x1700].wrapping_add(1);
                if d[0x1700] > 1 {
                    d[0x1700] = 0;
                    put32(d, 0x168c, 1);
                }
                return Ok(());
            }
            d[0x1700] = 0;
            return Ok(());
        }
        let mut state = Hasta {
            data: self.data[0x1588..0x1658].try_into().unwrap(),
            thresholds: self.thresholds,
        };
        let mut output = [0; 24];
        if detection < 2 {
            let count = source[0x120] as usize;
            if count > 8 {
                return Err("Unbounded Hasta input count".into());
            }
            let powers: Vec<_> = (0..count).map(|i| i32at(source, 0xf8 + i * 4)).collect();
            state.run(
                &mut output,
                &source[0x118..0x118 + count],
                &powers,
                count,
                if self.data[0x16d4] == 1 { 6 } else { 7 },
                source[0x128] != 0,
                u32at(source, 0x18),
            )?;
            self.data[0x16d4] = u8::from(self.data[0x16d4] == 0);
        } else {
            state.no_detection(&mut output)?;
        }
        let d = &mut self.data;
        d[0x1588..0x1658].copy_from_slice(&state.data);
        if output[13] == 0 {
            return Ok(());
        }
        let mut identity = u32at(&output, 0);
        if identity != 0 || u32at(d, 0x1664) == 0 && u32at(d, 0x1688) != 0 {
            if identity == 0 {
                identity = u32at(d, 0x1688);
            }
            let cycle = u32at(source, 0x18);
            if u32at(d, 0x1664) == identity {
                if cycle.wrapping_sub(u32at(d, 0x166c)) < 101 {
                    inc(d, 0x1668);
                }
            } else {
                put32(d, 0x1668, 0);
            }
            put32(d, 0x1664, identity);
            put32(d, 0x166c, cycle);
        }
        d[0x16cc..0x16d0].copy_from_slice(&output[16..20]);
        d[0x16d0] = output[4];
        d[0x16d1..0x16d4].copy_from_slice(&[output[22], output[20], output[21]]);
        match u32at(&output, 8) {
            0 => put32(d, 0x165c, 1),
            1 => {
                let v = u32at(d, 0x168c);
                put32(d, 0x165c, v);
            }
            2 => put32(d, 0x165c, 2),
            _ => (),
        }
        if output[12] != 0 && u32at(d, 0x165c) == 1 {
            put32(d, 0x165c, 0);
        }
        Ok(())
    }
}
