//! Manager window setup with explicit configuration and feedback state.
use crate::snapshot::*;
pub struct WindowState {
    pub manager: [u8; 0x3510],
    pub feedback: [u8; 0x350],
    pub feedback_initialized: bool,
    pub feedback_address: u64,
}
impl WindowState {
    pub fn prepare(
        &mut self,
        source: &mut [u8; 0x1352],
        unsigned: u8,
        relative: u16,
        vendor: u8,
        calculation: u8,
    ) -> Result<(), String> {
        let mode = u32at(source, 0x30);
        if mode >= 17 {
            return Err("window type outside captured pen layout".into());
        }
        if self.feedback_address > u64::MAX - 0x350 {
            return Err("feedback token overflow".into());
        }
        let m = &mut self.manager;
        put32(m, 0x294, mode);
        m[0x1f8..0x1fc].copy_from_slice(&source[0x14..0x18]);
        m[0x1e3..0x1e7].copy_from_slice(&source[3..7]);
        m[0x1e0..0x1e4].copy_from_slice(&source[..4]);
        let mut duration = f32at(source, 0x134c);
        if duration == 0.0 {
            duration = 8.0;
        }
        put32(m, 0x250, duration.to_bits());
        source[0x19] = m[0x47e];
        source[0x20] = u8::from(u32at(m, 0x354) == 1);
        source[0x37] = unsigned;
        put16(m, 0x4ea, 0);
        let timestamp = duration * relative as f32 + u32at(source, 0x1348) as f32;
        let value = if unsigned == 1 {
            timestamp as u32
        } else {
            timestamp as i32 as u32
        };
        put32(m, 0x284, value);
        if !self.feedback_initialized {
            for off in (0x270..=0x318).step_by(24) {
                put64(
                    &mut self.feedback,
                    off,
                    self.feedback_address + off as u64 + 8,
                );
                put64(&mut self.feedback, off + 8, 0);
                put64(&mut self.feedback, off + 16, 0);
            }
            put64(&mut self.feedback, 0x330, 0);
            put64(&mut self.feedback, 0x340, 0);
            self.feedback_initialized = true;
        }
        self.feedback[0x25b] = u8::from(u32at(m, 0x34a8) != 0);
        source[0x34] = vendor;
        source[0x35] = calculation;
        Ok(())
    }
}
pub fn vendor_calculation(vendor: u8, table: &[[u8; 8]; 49]) -> u8 {
    table
        .iter()
        .find(|row| row[4] == vendor)
        .map(|row| row[5])
        .unwrap_or(62)
}

pub fn retain_tracking(manager: &mut [u8; 0x3510], source: &[u8; 32], enabled: bool) {
    let bits = source[1];
    let mut reset = false;
    if !enabled {
        let count = i32at(manager, 0x128);
        if count >= 1 {
            put32(manager, 0x128, (count - 1) as u32);
            reset = count == 1;
        }
    } else if bits & 1 != 0 {
        manager[0x134] = 1;
        put32(manager, 0x128, 10);
        manager[0x12c..0x134].copy_from_slice(&source[4..12]);
        manager.copy_within(0x17e0..0x17e2, 0x138);
        manager.copy_within(0x17e2..0x17e4, 0x136);
        let state = u32at(manager, 0x13c);
        let flag = if [1, 3].contains(&bits) {
            Some(bits)
        } else if state == 3 {
            Some(0x19)
        } else if state == 1 {
            Some(9)
        } else {
            None
        };
        if let Some(v) = flag {
            manager[0x135] = v;
        }
    } else {
        reset = bits == 0;
    }
    if reset {
        put16(manager, 0x134, 0);
        put64(manager, 0x128, u64::MAX);
        put32(manager, 0x130, u32::MAX);
        put32(manager, 0x136, 0);
    }
}
