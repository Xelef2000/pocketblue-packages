//! Bounded interference-pattern detector over explicit antenna and DFT arrays.
use crate::snapshot::*;
pub struct BlackPrint {
    pub data: [u8; 0x20],
    pub config: [u8; 0x200],
    pub roi: [u8; 4],
    pub thresholds: [u32; 2],
    pub signals: [Vec<u32>; 2],
    pub peaks: [u8; 2],
    pub second: [u8; 2],
    pub powers: [u32; 2],
    pub dfts: [u8; 0x600],
}
impl BlackPrint {
    fn ratio(&self, peak: u32, count: u8, skirt: u32, edge: bool, mode: usize) -> bool {
        let numerator = peak.wrapping_mul(count as u32) as f32;
        let denominator = skirt.wrapping_add(1) as f32;
        let value = if numerator == 0.0 && denominator == 0.0 {
            f32::NAN
        } else {
            numerator / denominator
        };
        value < f32at(&self.config, mode * 0x38 + if edge { 12 } else { 8 })
    }
    fn extreme(&self, window: &[u8], axis: usize, side: usize, mode: usize) -> bool {
        let real = u16at(window, if side == 1 { 0x12 } else { 0xe }) as i16 as i64;
        let imag = u16at(window, if side == 1 { 0x24 } else { 0x20 }) as i16 as i64;
        let adjacent = (real * real + imag * imag) as u32;
        let peak = u32at(window, 4);
        let denominator = peak.wrapping_add(1);
        let value = if denominator != 0 {
            (u64::from(adjacent.wrapping_add(peak)) * u64::from(adjacent) / u64::from(denominator))
                as u32
        } else {
            0
        };
        value < u32at(&self.config, mode * 0x38 + axis * 0x14 + side * 4 + 0x20)
    }
    fn one_side(&self, window: &[u8], axis: usize, side: usize, edge: bool, mode: usize) -> bool {
        let count = self.config[0xcc];
        let peak = u32at(window, 4);
        if peak < u32at(&self.config, mode * 0x38 + axis * 0x14 + 0x14) {
            return false;
        }
        if (window[0x2c] as i8 as i32) < i32::from(self.roi[0])
            || (window[0x2d] as i8 as i32) > i32::from(self.roi[1])
        {
            return false;
        }
        let indices = if side == 1 {
            0..count as usize
        } else {
            9 - count as usize..9
        };
        let mut total = 0u32;
        for i in indices {
            let real = u16at(window, 8 + i * 2) as i16 as i64;
            let imag = u16at(window, 0x1a + i * 2) as i16 as i64;
            total = total.wrapping_add((real * real + imag * imag) as u32);
        }
        self.ratio(peak, count, total, edge, mode)
    }
    fn pattern(
        &self,
        window: &[u8],
        center: i8,
        axis: usize,
        side: usize,
        edge: bool,
        mode: usize,
    ) -> bool {
        self.one_side(window, axis, side, edge, mode)
            || (i32::from(self.roi[axis * 2 + usize::from(side != 1)]) == i32::from(center)
                && self.extreme(window, axis, side, mode))
    }
    fn per_axis(&self, source: &[u8; 0x2d0], axis: usize) -> Result<bool, String> {
        let selector = source[0x2c8] as usize;
        if selector >= 16 {
            return Err("blackprint selector outside DFT array".into());
        }
        let mode = source[0x30] as usize;
        if mode > 7 {
            return Err("blackprint mode outside configuration".into());
        }
        let base = selector * 0x30;
        let other = self.dfts[base + if axis == 0 { 0 } else { 0x300 } + 0x2e] as i8 as i32;
        let start = base + if axis == 0 { 0x300 } else { 0 };
        let window = &self.dfts[start..start + 0x30];
        let center = window[0x2e] as i8;
        let edge = self.roi[(1 - axis) * 2..(1 - axis) * 2 + 2]
            .iter()
            .any(|v| i32::from(*v) == other);
        let second = self.second[axis];
        let adjacent = (i32::from(second as i8) - i32::from(center)).abs() == 1;
        if self.roi[axis * 2] <= second && second <= self.roi[axis * 2 + 1] && edge && !adjacent {
            return Ok(true);
        }
        Ok([1, 0]
            .into_iter()
            .any(|side| self.pattern(window, center, axis, side, edge, mode)))
    }
    fn noise_axis(&self, axis: usize) -> bool {
        let (start, end, peak) = (self.roi[axis * 2], self.roi[axis * 2 + 1], self.peaks[axis]);
        [start, end].contains(&peak)
            && (start..end).any(|i| {
                self.signals[axis][i as usize] > self.thresholds[axis]
                    && (i32::from(i) - i32::from(peak)).abs() > 2
            })
    }
    fn noise(&self, source: &[u8; 0x2d0]) -> Result<bool, String> {
        let [p0, p1] = self.peaks;
        if p0 >= 128 || p1 >= 128 {
            return Err("negative signed antenna read is outside bounded input".into());
        }
        if self.roi[..2].contains(&p0)
            && self.signals[0][p0 as usize] > self.thresholds[0]
            && self.roi[2..].contains(&p1)
            && self.signals[1][p1 as usize] > self.thresholds[1]
        {
            let ratio =
                (self.signals[0][p0 as usize] as f32) / (self.signals[1][p1 as usize] as f32);
            if ratio < f32at(&self.data, 0x10) || f32at(&self.data, 0x14) < ratio {
                return Ok(true);
            }
        }
        if source[0x64] != 0 && source[0x32] != 0 {
            for axis in 0..2 {
                if self.powers[axis] < u32at(&self.data, 0x18 + axis * 4) && self.noise_axis(axis) {
                    return Ok(true);
                }
            }
        }
        Ok(false)
    }
    pub fn update(&mut self, source: &[u8; 0x2d0], output: &mut [u8; 2]) -> Result<(), String> {
        if self.config[0xcc] > 9 {
            return Err("blackprint skirt exceeds nine-bin window".into());
        }
        for axis in 0..2 {
            let needed = self.roi[axis * 2]
                .max(self.roi[axis * 2 + 1])
                .max(self.peaks[axis]) as usize
                + 1;
            if self.signals[axis].len() < needed || self.signals[axis].len() > 256 {
                return Err("invalid blackprint signal span".into());
            }
        }
        output[1] = 0;
        self.data[..8].copy_from_slice(&source[0x20..0x28]);
        let enabled = self.config[0xcd];
        if enabled == 0 {
            return Ok(());
        }
        if source[0x64] != 0 {
            if enabled == 1 && source[0x64] == 1 && self.noise(source)? {
                *output = [1, 1];
                return Ok(());
            }
            if source[0x31] != 0 {
                return Ok(());
            }
        }
        if self.per_axis(source, 0)? || self.per_axis(source, 1)? {
            *output = [1, 1];
        }
        Ok(())
    }
}
