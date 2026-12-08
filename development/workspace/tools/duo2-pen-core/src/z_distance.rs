//! Distance history and contact hysteresis with explicit calibrated thresholds.
use crate::snapshot::*;
const MAX: f32 = f32::MAX;
fn putf(d: &mut [u8], o: usize, v: f32) {
    put32(d, o, v.to_bits());
}
fn sigmoid(value: f32) -> f32 {
    let exp = f64::from(-value).exp();
    let exponential = if exp > f64::from(MAX) {
        f32::INFINITY
    } else {
        exp as f32
    };
    (1.0 / f64::from(exponential + 1.0f32)) as f32
}
fn limited(value: f32, radius: f32) -> Result<f32, String> {
    if radius == 0.0 {
        return Err("zero distance radius".into());
    }
    let result = sigmoid((value * 2.0f32) / radius);
    Ok(((result + result) - 1.0f32) * radius)
}
fn threshold(value: f32, low: f32, high: f32, previous: u8) -> u8 {
    if high < value && previous != 0 {
        previous ^ 1
    } else if low <= value || previous != 0 {
        previous
    } else {
        previous ^ 1
    }
}
pub struct Distance {
    pub data: [u8; 0x1f0],
    pub config: [u8; 0x18],
    pub decay: f64,
    pub gain: f64,
    pub average_update: Option<f32>,
}
impl Distance {
    pub fn reset(&mut self) {
        putf(&mut self.data, 0x14, MAX);
        self.data[0x10] = 0;
    }
    pub fn reset_pen(&mut self) {
        self.data[0x1b8..0x1d8].fill(0);
        putf(&mut self.data, 0x1c, 0.0);
        self.data[0x10] = 0;
        self.data[0x20..0x23].fill(1);
    }
    pub fn add(&mut self, value: f32) -> Result<(), String> {
        let count = u64at(&self.data, 0x1b8);
        let index = u64at(&self.data, 0x1c0);
        if count > 100 || index >= 100 {
            return Err("invalid distance history".into());
        }
        let mut total = f32at(&self.data, 0x1c8);
        let mut squares = f32at(&self.data, 0x1cc);
        if count < 100 {
            put64(&mut self.data, 0x1b8, count + 1);
        } else {
            let old = f32at(&self.data, 0x24 + index as usize * 4);
            total -= old;
            squares -= old * old;
        }
        putf(&mut self.data, 0x24 + index as usize * 4, value);
        put64(&mut self.data, 0x1c0, (index + 1) % 100);
        putf(&mut self.data, 0x1c8, total + value);
        putf(&mut self.data, 0x1cc, squares + value * value);
        Ok(())
    }
    pub fn counters(&mut self, value: f32, stats: &mut [u8; 0x46]) -> Result<(), String> {
        self.add(value)?;
        let count = u64at(&self.data, 0x1b8);
        if count < 100 {
            return Ok(());
        }
        let total = f32at(&self.data, 0x1c8);
        let squares = f32at(&self.data, 0x1cc);
        let mean = total / count as f32;
        let variance = (squares - (total * total) / count as f32) / count as f32;
        let deviation = if variance >= 0.0 {
            variance.sqrt()
        } else {
            f32::NAN
        };
        putf(&mut self.data, 0x1d0, mean);
        putf(&mut self.data, 0x1d4, deviation);
        stats[0x37] = 1;
        stats[0x38..0x40].copy_from_slice(&self.data[0x1d0..0x1d8]);
        let radius =
            (f64::from(f32at(&self.config, 0x14) + f32at(&self.config, 0x10)) / 6.0) as f32;
        let average = limited(mean, radius)?;
        putf(&mut self.data, 0x1c, average);
        self.average_update = Some(average);
        stats[0x40..0x46].copy_from_slice(&[
            self.data[0x20],
            0,
            self.data[0x21],
            0,
            self.data[0x22],
            self.data[0x10],
        ]);
        self.data[0x20] = threshold(
            mean.abs(),
            f32at(&self.config, 0),
            f32at(&self.config, 4),
            self.data[0x20],
        );
        self.data[0x21] = threshold(
            deviation,
            f32at(&self.config, 8),
            f32at(&self.config, 12),
            self.data[0x21],
        );
        stats[0x41] = self.data[0x20];
        stats[0x43] = self.data[0x21];
        self.data[0x22] = if self.data[0x20] != 0 {
            self.data[0x21]
        } else {
            0
        };
        Ok(())
    }
    pub fn inking(&mut self, value: f32) -> Result<(), String> {
        if value == MAX || self.data[0x22] == 0 {
            self.data[0x10] = 0;
            return Ok(());
        }
        let middle = (f32at(&self.config, 0x14) + f32at(&self.config, 0x10)) * 0.5f32;
        if middle == 0.0 {
            return Err("zero distance midpoint".into());
        }
        let centered = (value - f32at(&self.data, 0x1c)) - middle;
        let clipped = sigmoid((centered + centered) / middle) * (middle + middle);
        let smoothed = f64at(&self.data, 0x1e0) * self.decay + f64::from(clipped);
        put64(&mut self.data, 0x1e0, smoothed.to_bits());
        let v = (smoothed * self.gain) as f32;
        putf(&mut self.data, 0x18, v);
        self.data[0x10] = threshold(
            v,
            f32at(&self.config, 0x14),
            f32at(&self.config, 0x10),
            self.data[0x10],
        );
        Ok(())
    }
    pub fn uplink(&mut self) {
        let value = f32at(&self.data, 0x14);
        self.data[0x1e8] = if self.data[0x22] != 0 && value != MAX {
            if self.data[0x10] != 0 {
                1
            } else if value < 1000.0 {
                2
            } else {
                3
            }
        } else {
            0
        };
    }
    pub fn handle(
        &mut self,
        valid: bool,
        mut value: f32,
        mode: u32,
        physical: bool,
        stats: &mut [u8; 0x46],
    ) -> Result<(), String> {
        self.average_update = None;
        if valid {
            putf(&mut self.data, 0x14, value);
        } else if mode == 1 {
            putf(&mut self.data, 0x14, MAX);
        }
        value = f32at(&self.data, 0x14);
        if value != MAX && physical {
            self.counters(value, stats)?;
        }
        self.inking(value)?;
        self.uplink();
        Ok(())
    }
}
