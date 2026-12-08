//! Eight-entry recent pen cache. Clocks and randomness are explicit providers.
use crate::snapshot::*;
pub trait Providers {
    fn time(&mut self) -> Result<i64, String>;
    fn random_available(&self) -> bool;
    fn seed(&mut self, value: u32) -> Result<(), String>;
    fn random(&mut self) -> Result<i32, String>;
}
pub struct Recent {
    pub data: [u8; 0x11c],
    pub table: [[u8; 8]; 49],
    pub random_initialized: bool,
}
impl Recent {
    fn count(&self) -> Result<usize, String> {
        let n = self.data[0x1a] as usize;
        if n > 8 {
            Err("recent pen cache exceeds eight entries".into())
        } else {
            Ok(n)
        }
    }
    pub fn vendor(&self, identity: u32) -> (u16, u8) {
        for row in &self.table {
            if u32::from(row[0]) <= identity >> 25 && identity >> 25 <= u32::from(row[1]) {
                return (u16at(row, 2), row[4]);
            }
        }
        (0, 62)
    }
    pub fn kind(&mut self, vendor: u8, kind: u16) {
        if self.data[0x118] != vendor || u16at(&self.data, 0x114) != kind {
            self.data[0x118] = vendor;
            put16(&mut self.data, 0x114, kind);
            let n = u32at(&self.data, 12).wrapping_add(1);
            put32(&mut self.data, 12, n);
        }
    }
    pub fn assign(&mut self, enable: bool, p: &mut impl Providers) -> Result<(), String> {
        let index = self.data[0x1b] as usize;
        if index >= 8 {
            return Err("selected recent pen outside eight-entry layout".into());
        }
        let entry = 0x1d + index * 29;
        if enable {
            self.data[entry + 28] = 1;
        }
        if self.data[entry + 28] != 1 {
            self.data[entry + 19] = 255;
            return Ok(());
        }
        let now = p.time()?;
        let mut used = Vec::new();
        for i in 0..self.count()? {
            let local = self.data[0x30 + i * 29];
            let time = u64at(&self.data, 0x31 + i * 29) as i64;
            if local != 255 && ((i128::from(time) - i128::from(now)) as f64) < 1_209_600.0 {
                used.push(local);
            }
        }
        let pending = self.data[0x108];
        let mut local = self.data[entry + 19];
        let mut allocate = pending == 255 && local == 255;
        let mut counter = 0x110;
        if pending != 255 && pending != local {
            if used.contains(&pending) {
                allocate = true;
                counter = 0x10c;
            } else {
                local = pending;
            }
        }
        if allocate {
            let free: Vec<u8> = (0..8).filter(|i| !used.contains(i)).collect();
            if free.is_empty() {
                return Err("native local-ID allocation has no free slot".into());
            }
            if !p.random_available() {
                return Err("local-ID allocation requires explicit random providers".into());
            }
            if !self.random_initialized {
                let seed = p.time()? as u32;
                p.seed(seed)?;
                self.random_initialized = true;
            }
            let random = p.random()?;
            local = free[((random as i64 as u64) % (free.len() as u64)) as usize];
            let v = u32at(&self.data, counter).wrapping_add(1);
            put32(&mut self.data, counter, v);
        }
        self.data[0x108] = 255;
        for i in 0..self.count()? {
            if self.data[0x30 + i * 29] == local {
                self.data[0x30 + i * 29] = 255;
                break;
            }
        }
        self.data[entry + 19] = local;
        Ok(())
    }
    pub fn update(
        &mut self,
        identity: u32,
        protocol: u32,
        p: &mut impl Providers,
    ) -> Result<(), String> {
        let mut size = self.count()?;
        let mut index = (0..size)
            .find(|i| u32at(&self.data, 0x1d + i * 29) == identity)
            .unwrap_or(255);
        let new_protocol = self.data[0x116];
        self.data[0x116] = 0;
        if u32at(&self.data, 0) == identity {
            if new_protocol != 0 {
                if index >= 8 {
                    return Err("current pen identity missing from private cache".into());
                }
                if self.data[0x39 + index * 29] == 0 {
                    self.assign(true, p)?;
                }
            }
            return Ok(());
        }
        if index == 255 {
            if protocol == 0 && new_protocol == 0 {
                return Ok(());
            }
            if size < 8 {
                index = size;
                size += 1;
                self.data[0x1a] = size as u8;
            } else {
                index = self.data[0x1c] as usize;
                if index >= 8 {
                    return Err("eviction index outside eight-entry layout".into());
                }
                self.data[0x1d + index * 29..0x1d + (index + 1) * 29].fill(0);
            }
            self.data[0x2f + index * 29] = 0;
            for i in 0..size {
                let age = self.data[0x2f + i * 29];
                if (age as usize) < size {
                    self.data[0x2f + i * 29] = age + 1;
                    if age as usize + 1 == size {
                        self.data[0x1c] = i as u8;
                    }
                }
            }
            self.data[0x1b] = index as u8;
            put32(&mut self.data, 0x1d + index * 29, identity);
            self.data[0x39 + index * 29] = 0;
        } else {
            let age = self.data[0x2f + index * 29];
            self.data[0x2f + index * 29] = 0;
            for i in 0..size {
                let other = self.data[0x2f + i * 29];
                if other < age {
                    self.data[0x2f + i * 29] = other + 1;
                    if other as usize + 1 == size {
                        self.data[0x1c] = i as u8;
                    }
                }
            }
            self.data[0x1b] = index as u8;
        }
        let entry = 0x1d + index * 29;
        let (kind, vendor) = self.vendor(identity);
        put16(&mut self.data, entry + 4, u16::from(vendor));
        put16(&mut self.data, entry + 6, kind);
        self.assign(new_protocol != 0, p)?;
        put64(&mut self.data, entry + 20, p.time()? as u64);
        put32(&mut self.data, 0, identity);
        self.kind(vendor, kind);
        let n = u32at(&self.data, 16).wrapping_add(1);
        put32(&mut self.data, 16, n);
        Ok(())
    }
}
