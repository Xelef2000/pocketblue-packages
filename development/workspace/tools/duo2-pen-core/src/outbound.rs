//! Bounded outbound reports, split-gap policy and coordinate conversion.
use crate::snapshot::*;
pub type Report = [u8; 0xc8];
pub type Output = [u8; 0x1d0];
pub struct Manager {
    pub data: [u8; 0x60],
    pub config: [u8; 0x90],
}
impl Manager {
    pub fn release(&self, hover: bool, timestamp: Option<u16>) -> [u8; 20] {
        let mut r: [u8; 20] = self.data[8..0x1c].try_into().unwrap();
        r[12..18].fill(0);
        r[2] = if hover { r[2] & 0xed } else { 0 };
        if let Some(t) = timestamp {
            put16(&mut r, 0, t);
        }
        r
    }
    pub fn generate(
        &self,
        r: &Report,
        accelerated: u32,
        mut result: [u8; 20],
    ) -> Result<[u8; 20], String> {
        let category = u32at(r, 0xa8);
        if category == 0 {
            return Ok(self.release(false, None));
        }
        for axis in 0..2 {
            put32(&mut result, 4 + axis * 4, i32at(r, axis * 4).max(0) as u32);
        }
        let pressure = u16at(r, 0x88);
        let contact = u32at(r, 0x98);
        let tool = u32at(r, 0x94);
        put16(&mut result, 0, u16at(r, 0x20));
        if contact == 0 || u16at(r, 0x84) == 65535 {
            result[14..18].fill(0);
        } else {
            result[14..18].copy_from_slice(&r[0x84..0x88]);
        }
        result[3] = if accelerated != 0 {
            accelerated
        } else {
            u32at(r, 0x9c)
        } as u8;
        if category >= 6 || tool >= 4 || contact >= 3 || accelerated >= 3 {
            return Err("unsupported outbound state".into());
        }
        let touching = contact == 1 || (accelerated == 2 && category != 4);
        let mut flags = if touching {
            if tool == 3 {
                17
            } else {
                3
            }
        } else {
            1
        };
        if tool == 3 {
            flags |= 8;
        } else if tool == 2 {
            flags |= 4;
        }
        result[2] = flags;
        put16(&mut result, 12, if touching { pressure } else { 0 });
        Ok(result)
    }
    pub fn split(
        &mut self,
        out: &mut Output,
        msg: &mut [u8; 20],
        enabled: bool,
    ) -> Result<bool, String> {
        let width = u16at(&self.data, 0x20);
        let axis = u32at(&self.data, 0x24) as usize;
        if axis > 1 {
            return Err("unsupported split axis".into());
        }
        let boundary = i32at(&self.config, 0x28 + axis * 4);
        let position = i32at(msg, 4 + axis * 4);
        let upper = boundary.wrapping_add(i32::from(width));
        let gap = width != 0 && boundary <= position && position < upper;
        if self.config[0x88] != 0 {
            if width != 0 && msg[2] != 0 && gap && enabled {
                out[0x125] = 1;
            }
            return Ok(true);
        }
        if width == 0 || msg[2] == 0 {
            return Ok(true);
        }
        if gap {
            if !enabled || self.data[10] & 2 == 0 {
                return Ok(false);
            }
            let count = u16at(&self.data, 0x30).wrapping_add(1);
            put16(&mut self.data, 0x30, count);
            let timestamp = u16at(msg, 0);
            msg.copy_from_slice(&self.data[8..0x1c]);
            put16(msg, 0, timestamp);
            if count < 100 {
                out[0x125] = 1;
            } else {
                *msg = self.release(false, None);
                put16(&mut self.data, 0x30, 0);
            }
        } else {
            put16(&mut self.data, 0x30, 0);
            if position >= upper {
                put32(
                    msg,
                    4 + axis * 4,
                    position.wrapping_sub(i32::from(width)) as u32,
                );
            }
        }
        Ok(true)
    }
    pub fn next_slot(&mut self, out: &mut Output) -> Option<usize> {
        let count = out[0x123];
        if count >= 9 {
            let n = u32at(&self.data, 0x1c).wrapping_add(1);
            put32(&mut self.data, 0x1c, n);
            None
        } else {
            out[0x123] = count + 1;
            Some(usize::from(count) * 20)
        }
    }
    fn emit_release(&mut self, out: &mut Output, r: &Report, hover: bool) {
        if let Some(slot) = self.next_slot(out) {
            out[slot..slot + 20].copy_from_slice(
                &self.release(hover, if hover { Some(u16at(r, 0x20)) } else { None }),
            );
        }
    }
    fn approach(&mut self, out: &mut Output, r: &Report, enabled: bool) -> Result<(), String> {
        if let Some(slot) = self.next_slot(out) {
            let mut copy = *r;
            put32(&mut copy, 0x98, 0);
            let mut msg = self.generate(&copy, 0, out[slot..slot + 20].try_into().unwrap())?;
            self.split(out, &mut msg, enabled)?;
            out[slot..slot + 20].copy_from_slice(&msg);
        }
        Ok(())
    }
    pub fn transitions(
        &mut self,
        out: &mut Output,
        r: &Report,
        enabled: bool,
    ) -> Result<(), String> {
        let flags = self.data[10];
        let contact = u32at(r, 0x98) == 1 && u32at(r, 0xa8) != 0;
        let changed = (u32at(r, 0x94) == 3) != (flags & 8 != 0);
        if !contact && flags & 0x12 != 0 {
            self.emit_release(out, r, true);
        }
        if flags & 0x12 == 0 && contact && !changed {
            self.approach(out, r, enabled)?;
        }
        if changed {
            if flags & 0x12 != 0 {
                self.emit_release(out, r, true);
            }
            if flags != 0 {
                self.emit_release(out, r, false);
            }
            if contact {
                self.approach(out, r, enabled)?;
            }
        }
        Ok(())
    }
    pub fn convert(&self, out: &mut Output, base: usize, count: usize) -> Result<(), String> {
        if count > 9
            || base
                .checked_add(count * 20)
                .is_none_or(|end| end > out.len())
        {
            return Err("outbound conversion bounds".into());
        }
        for index in 0..count {
            for axis in 0..2 {
                let offset = base + index * 20 + 4 + axis * 4;
                let value = (f64at(&self.data, 0x50 + axis * 8) * f64::from(i32at(out, offset))
                    + 0.5) as i32;
                let limit = i32at(&self.data, 0x34 + axis * 4);
                put32(
                    out,
                    offset,
                    if value > limit { limit } else { value.max(0) } as u32,
                );
            }
        }
        Ok(())
    }
    pub fn update(
        &mut self,
        mut out: Output,
        objects: &[Report],
        reports: &[usize],
        pending: &[usize],
        current: &Report,
        enabled: bool,
    ) -> Result<(Output, Vec<usize>), String> {
        if objects.len() > 4096
            || reports.len() > 4096
            || pending.len() > 4096
            || reports.iter().chain(pending).any(|i| *i >= objects.len())
        {
            return Err("unbounded outbound graph".into());
        }
        out[0x123..0x126].fill(0);
        let mut freed = Vec::new();
        for &id in reports {
            let r = &objects[id];
            let window = u32at(r, 0x98);
            let category = u32at(r, 0xa8);
            if window == 2 {
                break;
            }
            if (self.data[10] != 0 || category != 0) && (window == 1 || category < 2) {
                self.transitions(&mut out, r, enabled)?;
                if let Some(slot) = self.next_slot(&mut out) {
                    let mut msg = self.generate(r, 0, out[slot..slot + 20].try_into().unwrap())?;
                    out[0x1c0 + usize::from(out[0x123])] = r[0xbd];
                    let keep = self.split(&mut out, &mut msg, enabled)?;
                    out[slot..slot + 20].copy_from_slice(&msg);
                    if keep {
                        self.data[8..0x1c].copy_from_slice(&msg);
                    } else {
                        out[0x123] -= 1;
                    }
                }
            }
            freed.push(id);
        }
        if freed.iter().any(|i| pending.contains(i)) {
            return Err("pending reports overlap freed reports".into());
        }
        if current[0xad] & 1 != 0 {
            let msg = self.generate(current, 1, out[200..220].try_into().unwrap())?;
            out[200..220].copy_from_slice(&msg);
            out[0x124] += 1;
        }
        for &id in pending {
            let count = out[0x124];
            if count < 4 {
                let offset = 200 + usize::from(count) * 20;
                let msg = self.generate(
                    &objects[id],
                    2,
                    out[offset..offset + 20].try_into().unwrap(),
                )?;
                out[offset..offset + 20].copy_from_slice(&msg);
                out[0x124] += 1;
            }
        }
        let count = usize::from(out[0x123]);
        self.convert(&mut out, 0, count)?;
        let count = usize::from(out[0x124]);
        self.convert(&mut out, 200, count)?;
        out[0xb4..0xc8].copy_from_slice(&self.data[8..0x1c]);
        Ok((out, freed))
    }
}
