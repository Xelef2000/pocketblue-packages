//! Five-sample pressure-entry history, preserving the observed linear expiry scan.
use crate::Result;
#[derive(Clone, Debug)]
pub struct History {
    data: [u8; 80],
}
impl History {
    pub fn from_snapshot(data: [u8; 80]) -> Result<Self> {
        let state = Self { data };
        state.validate()?;
        Ok(state)
    }
    pub fn snapshot(&self) -> [u8; 80] {
        self.data
    }
    fn u16(&self, at: usize) -> u16 {
        u16::from_le_bytes(
            self.data[at..at + 2]
                .try_into()
                .expect("fixed history offset"),
        )
    }
    fn u32(&self, at: usize) -> u32 {
        u32::from_le_bytes(
            self.data[at..at + 4]
                .try_into()
                .expect("fixed history offset"),
        )
    }
    fn u64(&self, at: usize) -> u64 {
        u64::from_le_bytes(
            self.data[at..at + 8]
                .try_into()
                .expect("fixed history offset"),
        )
    }
    fn put16(&mut self, at: usize, v: u16) {
        self.data[at..at + 2].copy_from_slice(&v.to_le_bytes());
    }
    fn put32(&mut self, at: usize, v: u32) {
        self.data[at..at + 4].copy_from_slice(&v.to_le_bytes());
    }
    fn put64(&mut self, at: usize, v: u64) {
        self.data[at..at + 8].copy_from_slice(&v.to_le_bytes());
    }
    fn validate(&self) -> Result<()> {
        if self.u64(0x28) >= 5 || self.u64(0x30) >= 5 || self.u64(0x38) > 5 {
            Err("invalid pressure-entry history".into())
        } else {
            Ok(())
        }
    }
    pub fn reset(&mut self) {
        self.data[0x28..0x46].fill(0);
        self.put32(0x48, u32::MAX);
    }
    fn average(&mut self) {
        let count = self.u64(0x38);
        if count > 0 {
            let value = (f64::from(self.u32(0x40)) * 0.85 / count as f64) as u32;
            self.put16(0x44, value.min(i32::MAX as u32) as u16);
            self.put32(
                0x48,
                self.u32(self.u64(0x30) as usize * 8).wrapping_add(330),
            );
        } else {
            self.put32(0x40, 0);
            self.put32(0x48, u32::MAX);
        }
    }
    pub fn add(&mut self, pressure: u16, cycle: u32) {
        let head = self.u64(0x28);
        let count = self.u64(0x38);
        if count < 5 {
            self.put64(0x38, count + 1);
        } else {
            self.put32(
                0x40,
                self.u32(0x40)
                    .wrapping_sub(u32::from(self.u16(head as usize * 8 + 4))),
            );
            self.put64(0x30, (self.u64(0x30) + 1) % 5);
        }
        self.put32(head as usize * 8, cycle);
        self.put16(head as usize * 8 + 4, pressure);
        self.put64(0x28, (head + 1) % 5);
        self.put32(0x40, self.u32(0x40).wrapping_add(u32::from(pressure)));
        self.average();
    }
    pub fn remove_old(&mut self, cycle: u32) {
        let count = self.u64(0x38);
        let tail = self.u64(0x30);
        if self.u32(0x48) > cycle || count == 0 {
            return;
        }
        let mut removed = 0;
        // Deliberately linear: indices 5..8 read retained header bytes. This is
        // observed reference behavior, not a conventional circular-buffer walk.
        for index in tail..tail + count {
            if self.u32(index as usize * 8).wrapping_add(330) <= cycle {
                removed += 1;
                self.put32(
                    0x40,
                    self.u32(0x40)
                        .wrapping_sub(u32::from(self.u16(index as usize * 8 + 4))),
                );
            }
        }
        if removed > 0 {
            self.put64(0x30, (tail + removed) % 5);
            self.put64(0x38, count - removed);
            self.average();
        }
    }
    pub fn output(&mut self, cycle: u32) -> (bool, u16) {
        self.remove_old(cycle);
        let valid = self.u64(0x38) > 1;
        (valid, if valid { self.u16(0x44) } else { 0 })
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn reset_keeps_samples_but_clears_retained_counts() {
        let mut s = History::from_snapshot([0; 80]).unwrap();
        s.add(100, 0);
        s.add(200, 1);
        assert_eq!(s.output(1), (true, 127));
        s.reset();
        assert_eq!(s.output(2), (false, 0));
        assert_eq!(s.u16(4), 100);
    }
}
