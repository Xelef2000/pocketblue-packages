//! Recent identity selection and final-report identity transitions.
use crate::snapshot::*;
pub struct Identity {
    pub manager: [u8; 0x3510],
    pub history: [u8; 0x170],
}
impl Identity {
    pub fn cycle(&mut self, current: u32) {
        let previous = u32at(&self.history, 0x164);
        put32(&mut self.history, 0x164, current);
        self.history[0x168] = u8::from(current.wrapping_sub(previous) > 45);
    }
    pub fn local(&mut self, value: u8) {
        self.history[0x134] = value;
    }
    pub fn reset_protocol(&mut self) {
        self.history[0x142] = 0;
        self.history[0x134] = 255;
    }
    fn count(&self) -> Result<usize, String> {
        let n = self.history[0x46] as usize;
        if n > 8 {
            Err("recent pen count exceeds eight-entry private layout".into())
        } else {
            Ok(n)
        }
    }
    pub fn lookup(&self, local: u8) -> Result<u32, String> {
        for i in 0..self.count()? {
            if self.history[0x5c + i * 29] == local {
                return Ok(u32at(&self.history, 0x49 + i * 29));
            }
        }
        Ok(0)
    }
    pub fn filter(&mut self, identity: u32, pending: bool) -> Result<(), String> {
        let mut value = 0;
        for i in 0..self.count()? {
            let entry = 0x49 + i * 29;
            if u32at(&self.history, entry) == identity {
                if self.history[entry + 28] == 1 {
                    value = identity;
                }
                break;
            }
        }
        put32(&mut self.history, 0x34, value);
        if !pending {
            put32(&mut self.history, 0x30, value);
        }
        Ok(())
    }
    pub fn update(&mut self, identity: u32) -> Result<(), String> {
        let old = u32at(&self.history, 0x30);
        let last = u32at(&self.history, 0x34);
        if old == identity {
            return Ok(());
        }
        let count = self.manager[0] as usize;
        if count > 9 {
            return Err("pen report count outside nine-report layout".into());
        }
        let contacts = (0..count)
            .filter(|i| self.manager[5 + i * 32] & 2 != 0)
            .count();
        if count != 0 && contacts == 0 {
            if last == old {
                return Ok(());
            }
            if old != 0 {
                self.manager[count * 32 - 27] = 0;
            }
            self.filter(last, false)?;
            return Ok(());
        }
        if identity == u32::MAX {
            return Ok(());
        }
        if last != identity {
            self.filter(identity, true)?;
        }
        if contacts == 0 || contacts == count || self.manager[5] != 1 {
            return Ok(());
        }
        self.filter(identity, false)?;
        for i in 0..count {
            put32(&mut self.manager, 0x1c + i * 32, identity);
        }
        self.filter(identity, false)
    }
    pub fn finalize(&mut self) -> Result<(), String> {
        let local = self.manager[0x47c];
        let mut identity = u32::MAX;
        if local != 255 {
            let value = self.lookup(local)?;
            if value != 0 {
                identity = value;
            }
        } else {
            if self.manager[0x1b60] != 0 && self.history[0x168] != 0 && self.manager[0x2c2] == 0 {
                identity = if self.history[0x134] == 255 {
                    0
                } else {
                    u32::MAX
                };
            }
            let pen = u32at(&self.manager, 0x474);
            if pen != 0 {
                if self.manager[0x4eb] != 0
                    && (self.manager[0x4ea] != 0 || self.manager[0x1b60] != 0)
                {
                    put32(&mut self.manager, 0x3508, 2);
                }
                let index = self.history[0x47] as usize;
                if index >= 8 {
                    return Err("current pen index outside eight-entry layout".into());
                }
                self.manager[0x47c] = self.history[0x5c + index * 29];
                self.manager[0x4e9] = self.history[0x65 + index * 29];
                identity = pen;
            }
        }
        self.update(identity)
    }
}
