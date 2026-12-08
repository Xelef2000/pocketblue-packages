//! Bounded section decoder using the documented offline snapshot layout.
//! Snapshot pointer fields are never dereferenced. Live transport is separate.
use crate::Result;
pub const PARSER_SIZE: usize = 0x7000;
pub const INFO_SIZE: usize = 0xecec;
const SIZE_ERROR: u32 = 0x80000030;
fn read(b: &[u8], at: usize, n: usize) -> Result<u32> {
    let v = b.get(at..at + n).ok_or("truncated section")?;
    Ok(v.iter()
        .enumerate()
        .fold(0, |a, (i, x)| a | (u32::from(*x) << (8 * i))))
}
fn put(b: &mut [u8], at: usize, n: usize, v: u32) {
    b[at..at + n].copy_from_slice(&v.to_le_bytes()[..n]);
}
fn copy(dst: &mut [u8], at: usize, src: &[u8], off: usize, n: usize) -> Result<()> {
    let source = src.get(off..off + n).ok_or("truncated section fields")?;
    dst.get_mut(at..at + n)
        .ok_or("section destination exceeds storage")?
        .copy_from_slice(source);
    Ok(())
}
fn mark(p: &mut [u8], bits: u32, w: Option<usize>) {
    let off = w.map_or(0x85b, |i| 0x85f + i * 0xe30);
    let v = read(p, off, 4).expect("fixed parser offset");
    put(p, off, 4, v | bits);
}
fn window(p: &mut [u8], kind: u32, counter: u32) -> Option<usize> {
    match kind {
        6 => {
            p[0x49] = 1;
            Some(0)
        }
        10 => {
            if p[0x49] != 0 {
                p[0x4a] = counter as u8;
                p[0x49] = 0;
            }
            Some(if u32::from(p[0x4a]) == counter { 3 } else { 4 })
        }
        7 => Some(1),
        8 => Some(6),
        9 => Some(2),
        11 => Some(5),
        _ => None,
    }
}
#[derive(Clone)]
pub struct Sections {
    pub parser: Box<[u8; PARSER_SIZE]>,
    pub info: Box<[u8; INFO_SIZE]>,
    pub antennas: [u16; 2],
    pub protocol_update: Option<bool>,
}
impl Sections {
    pub fn new(parser: &[u8], info: &[u8], antennas: [u16; 2]) -> Result<Self> {
        if antennas.iter().any(|n| *n > 156) {
            return Err("antenna bank exceeds snapshot capacity".into());
        }
        Ok(Self {
            parser: parser
                .to_vec()
                .into_boxed_slice()
                .try_into()
                .map_err(|_| "invalid parser snapshot size")?,
            info: info
                .to_vec()
                .into_boxed_slice()
                .try_into()
                .map_err(|_| "invalid info snapshot size")?,
            antennas,
            protocol_update: None,
        })
    }
    pub fn apply(&mut self, s: &[u8]) -> Result<u32> {
        let kind = read(s, 0, 1)?;
        let length = read(s, 2, 2)?;
        let p = &mut self.parser[..];
        let i = &mut self.info[..];
        match kind {
            0 => {
                if length != 8 {
                    return Ok(0x80000029);
                }
                put(p, 0x39, 4, read(s, 5, 1)?);
                copy(p, 0x3d, s, 8, 4)?;
                put(p, 0x34, 4, read(s, 6, 2)?);
                copy(i, 0xd808, s, 8, 4)?;
                copy(i, 0xd80c, s, 6, 2)?;
                copy(i, 0xd80e, s, 5, 1)?;
                i[0xd80f] = 1;
            }
            87 => {
                if length != 64 {
                    return Ok(SIZE_ERROR);
                }
                copy(i, 0xd96a, s, 0x12, 1)?;
                copy(i, 0xeca4, s, 4, 4)?;
                for o in [0xeca0, 0xd960] {
                    put(i, o, 4, read(s, 0xc, 2)?);
                }
                put(i, 0xd974, 4, read(s, 0x10, 1)?);
                copy(i, 0xd967, s, 0xe, 2)?;
                copy(i, 0xec98, s, 8, 4)?;
                i[0xd96b] = u8::from(read(s, 0x11, 1)? == 1);
                mark(p, 1, None);
            }
            88 | 128 => {
                let modern = kind == 128;
                if length != if modern { 100 } else { 96 } {
                    return Ok(SIZE_ERROR);
                }
                if self.antennas.iter().any(|n| *n > 112) {
                    return Err("unsupported bitmap antenna count".into());
                }
                copy(i, 0xd9c8, s, 4, 48)?;
                copy(i, 0xd9f8, s, 52, 1)?;
                copy(i, 0xda04, s, if modern { 102 } else { 96 }, 1)?;
                if modern {
                    copy(i, 0xd9fc, s, 56, 8)?;
                    copy(i, 0xec24, s, 56, 8)?;
                    copy(i, 0xda05, s, 64, 12)?;
                } else {
                    for (dst, src) in [(0xd9fc, 54), (0xec24, 54), (0xda00, 56), (0xec28, 56)] {
                        put(i, dst, 4, read(s, src, 2)?);
                    }
                    copy(i, 0xda05, s, 58, 12)?;
                }
                i[0xda11..0xdc51].fill(0);
                for (axis, count) in self.antennas.iter().enumerate() {
                    let src = if modern { 76 } else { 70 } + axis * 14;
                    let dst = 0xda11 + axis * 0x120;
                    for n in 0..usize::from(*count) {
                        i[dst + n] = ((read(s, src + n / 8, 1)? >> (n % 8)) & 1) as u8;
                    }
                }
                mark(p, 2, None);
            }
            89 => {
                if length != 64 {
                    return Ok(SIZE_ERROR);
                }
                copy(i, 0xd988, s, 4, 64)?;
                mark(p, 4, None);
            }
            90 => {
                let w = window(p, read(s, 149, 1)?, read(s, 150, 1)?);
                let Some(w) = w.filter(|_| length == 148) else {
                    return Ok(SIZE_ERROR);
                };
                let b = w * 0xe30;
                copy(p, b + 0x881, s, 150, 1)?;
                put(p, b + 0x893, 4, read(s, 149, 1)?);
                copy(p, b + 0x1630, s, 148, 1)?;
                copy(p, b + 0xe9f, s, 4, 136)?;
                copy(p, b + 0x1627, s, 144, 4)?;
                copy(p, b + 0x162b, s, 140, 4)?;
                mark(p, 8, Some(w));
            }
            91 => {
                let [x, y] = self.antennas.map(usize::from);
                if length as usize != 8 + 4 * (x + y) && length as usize != 8 + 4 * (x / 2 + y / 2)
                {
                    return Ok(SIZE_ERROR);
                }
                copy(i, 0xd96a, s, 8, 1)?;
                copy(i, 0xe7a4, s, 12, 4 * x)?;
                copy(i, 0xe534, s, 12 + 4 * x, 4 * y)?;
                mark(p, 16, None);
            }
            92 => {
                let w = window(p, read(s, 13, 1)?, read(s, 9, 1)?);
                let count = read(s, 8, 1)? as usize;
                let Some(w) = w.filter(|_| length as usize == 12 + 96 * count) else {
                    return Ok(SIZE_ERROR);
                };
                if count > 16 {
                    return Err("unsupported DFT count".into());
                }
                let b = w * 0xe30;
                put(p, b + 0x893, 4, read(s, 13, 1)?);
                for (dst, src, n) in [(0x881, 9, 1), (0x880, 8, 1), (0x86f, 4, 4), (0x88f, 10, 2)] {
                    copy(p, b + dst, s, src, n)?;
                }
                put(p, b + 0x887, 4, read(s, 12, 1)?);
                copy(p, b + 0xb9f, s, 16, 48 * count)?;
                copy(p, b + 0x89f, s, 16 + 48 * count, 48 * count)?;
                mark(p, 32, Some(w));
            }
            93 => {
                if length != 12 {
                    return Ok(SIZE_ERROR);
                }
                copy(i, 0xd952, s, 14, 1)?;
                copy(i, 0xd94c, s, 4, 4)?;
                copy(i, 0xd953, s, 8, 4)?;
                mark(p, 64, None);
            }
            94 => {
                if length != 28 {
                    return Ok(SIZE_ERROR);
                }
                if self.antennas.iter().any(|n| *n > 112) {
                    return Err("unsupported bitmap antenna count".into());
                }
                for (axis, count) in self.antennas.iter().enumerate() {
                    let count = usize::from(*count);
                    let b = 0xdc54 + axis * 0x128;
                    let split = read(p, 0x20 + axis * 2, 2)? as usize;
                    let (mut group, mut seen) = (0, 0);
                    for n in 0..count {
                        let bit = ((read(s, 4 + axis * 14 + n / 8, 1)? >> (n % 8)) & 1) as u8;
                        i[b + 6 + n] = bit;
                        seen |= bit;
                        if n == split || n == count - 1 {
                            i[b + 4 + group] = seen;
                            group = 1;
                            seen = 0;
                        }
                    }
                    let v = read(i, 0xeca0, 4)?;
                    put(i, b, 4, v);
                }
                mark(p, 128, None);
            }
            95 => {
                let kind = read(s, 9, 1)?;
                let w = window(p, kind, read(s, 8, 1)?);
                let Some(w) = w.filter(|_| length == 16) else {
                    return Ok(SIZE_ERROR);
                };
                let b = w * 0xe30;
                put(p, b + 0x893, 4, kind);
                copy(p, b + 0x881, s, 8, 1)?;
                copy(p, b + 0x877, s, 4, 4)?;
                copy(p, b + 0x899, s, 10, 1)?;
                p[b + 0x87b] = (kind - 6) as u8;
                if kind == 6 {
                    self.protocol_update = Some(read(s, 11, 1)? == 1);
                }
                mark(p, 256, Some(w));
            }
            98 => {
                let kind = read(s, 18, 1)?;
                if kind > 16 {
                    return Ok(0x80000029);
                }
                let w = window(p, kind, read(s, 17, 1)?);
                let Some(w) = w.filter(|_| length == 16) else {
                    return Ok(SIZE_ERROR);
                };
                let b = w * 0xe30;
                copy(p, b + 0x881, s, 17, 1)?;
                put(p, b + 0x893, 4, kind);
                copy(p, b + 0x1633, s, 4, 8)?;
                put(p, b + 0x163b, 4, read(s, 12, 1)?);
                let index = read(s, 16, 1)? as usize;
                if index >= 9 {
                    return Ok(0x80000029);
                }
                copy(p, b + 0x163f, s, 16, 1)?;
                put(p, b + 0x1643 + index * 4, 4, read(s, 13, 1)?);
                put(p, b + 0x1667 + index * 4, 4, read(s, 14, 1)?);
                copy(p, b + 0x168b, s, 15, 1)?;
                mark(p, 2048, Some(w));
            }
            99 => {
                i[0xec9c] = u8::from(read(s, 4, 1)? == 1);
                if length != 4 {
                    return Ok(SIZE_ERROR);
                }
            }
            _ => return Err("unsupported pen section".into()),
        }
        Ok(0)
    }
    pub fn copy_window(&mut self, index: usize) -> Result<()> {
        if index >= 7 {
            return Err("invalid window index".into());
        }
        let w = &self.parser[0x863 + index * 0xe30..0x863 + (index + 1) * 0xe30];
        let i = &mut self.info[..];
        let kind = read(w, 0x30, 4)?;
        for (dst, src, n) in [
            (0xd97c, 0x30, 4),
            (0xd96a, 0x1e, 1),
            (0xd960, 0x14, 4),
            (0xd982, 0x36, 1),
            (0xd964, 0x18, 1),
            (0xec35, 0xdcd, 1),
            (0xec34, 0x1d, 1),
            (0xe4a4, 0x63c, 136),
            (0xec2c, 0xdc4, 8),
            (0xd969, 0x1d, 1),
            (0xd958, 0xc, 4),
            (0xd970, 0x24, 4),
            (0xd978, 0x2c, 2),
            (0xec38, 0xdd0, 12),
            (0xec44, 0xddc, 1),
            (0xec90, 0xe28, 1),
        ] {
            copy(i, dst, w, src, n)?;
        }
        if matches!(kind, 7 | 8 | 10) {
            i[0xd966] = i[0xd967];
        } else if matches!(kind, 6 | 9 | 11) {
            i[0xd966] = i[0xd968];
        }
        let count = usize::from(w[0x1d]);
        if count > 16 {
            return Err("unsupported delivered DFT count".into());
        }
        copy(i, 0xe1a4, w, 0x33c, count * 48)?;
        copy(i, 0xdea4, w, 0x3c, count * 48)?;
        let index = usize::from(w[0xddc]);
        if index > 8 {
            return Err("unsupported detection index".into());
        }
        copy(i, 0xec48 + index * 4, w, 0xde0 + index * 4, 4)?;
        copy(i, 0xec6c + index * 4, w, 0xe04 + index * 4, 4)?;
        Ok(())
    }
    pub fn ready(&mut self, required: [u32; 6]) -> Result<bool> {
        for index in 0..7 {
            let off = 0x85f + index * 0xe30;
            if read(&self.parser[..], off, 4)? != 0x928 {
                continue;
            }
            put(&mut self.parser[..], off, 4, 0);
            let kind = read(&self.parser[..], off + 0x34, 4)?;
            if (6..=11).contains(&kind) {
                let present = read(&self.parser[..], 0x85b, 4)?;
                if required[(kind - 6) as usize] & !present != 0 {
                    return Ok(false);
                }
                self.copy_window(index)?;
                let v = read(&self.info[..], 0xeca4, 4)?;
                put(&mut self.info[..], 0xec94, 4, v);
                return Ok(true);
            }
            break;
        }
        Ok(self.info[0xec9c] != 0)
    }
    pub fn process(&mut self, payload: &[u8], region: u32) -> Result<()> {
        if region > 1 {
            return Err("unsupported region".into());
        }
        for off in [
            0xd8c1, 0x81, 0x82, 0x83, 0xd0e4, 0xec, 0xd80f, 0xd815, 0xd8c0,
        ] {
            self.info[off] = 0;
        }
        let previous = read(&self.parser[..], 0x1c, 4)?;
        if previous > 2 {
            return Err("unsupported previous region".into());
        }
        self.info[0xd84b + previous as usize] = 0;
        put(&mut self.info[..], 0xd818, 4, 10000);
        self.info[0xd8d0..0xd930].fill(0);
        if self.parser[0x48] == 0 {
            self.info[..0x81].fill(0);
        } else {
            for off in [2, 0x70, 0, 0x50, 0x51, 0x56, 0x64, 7] {
                self.info[off] = 0;
            }
        }
        for off in [0xc, 0x85b] {
            put(&mut self.parser[..], off, 4, 0);
        }
        for n in 0..7 {
            put(&mut self.parser[..], 0x85f + n * 0xe30, 4, 0);
        }
        self.info[0xec9c] = 0;
        put(&mut self.parser[..], 0x1c, 4, region);
        self.protocol_update = None;
        let (mut position, mut count) = (0, 0);
        while position < payload.len() {
            let kind = read(payload, position, 1)?;
            let length = read(payload, position + 2, 2)? as usize;
            let end = position + length + 4;
            if end > payload.len() {
                return Err("section exceeds payload".into());
            }
            if kind <= 128 {
                let code = self.apply(&payload[position..])?;
                if code != 0 {
                    return Err(format!("section error {code:#x}"));
                }
                self.info[kind as usize] = 1;
            }
            position = end;
            count += 1;
            if count > 100 {
                return Err("section count exceeds bound".into());
            }
        }
        if self.info[0xd0e4] == 1 {
            self.info[0xd8c1] = 1;
        }
        if self.info[0x60] == 1 || self.info[0x64] == 1 {
            self.info[0x81] = 1;
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn state() -> Sections {
        Sections::new(&vec![0; PARSER_SIZE], &vec![0; INFO_SIZE], [72, 72]).unwrap()
    }
    #[test]
    fn invalid_size_still_retains_window_counter_update() {
        let mut s = state();
        let mut section = [0_u8; 152];
        section[0] = 90;
        section[149] = 6;
        assert_eq!(s.apply(&section).unwrap(), SIZE_ERROR);
        assert_eq!(s.parser[0x49], 1);
        section[149] = 10;
        section[150] = 42;
        assert_eq!(s.apply(&section).unwrap(), SIZE_ERROR);
        assert_eq!(s.parser[0x49], 0);
        assert_eq!(s.parser[0x4a], 42);
    }
    #[test]
    fn rejects_truncation_and_window_overflow() {
        let mut s = state();
        assert!(s.apply(&[0, 0, 8]).is_err());
        assert!(s.copy_window(7).is_err());
        assert!(s.process(&[0, 0, 8, 0], 0).is_err());
    }
}
