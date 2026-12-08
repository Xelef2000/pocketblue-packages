//! Pressure arithmetic with caller-supplied calibration and explicit state.
use crate::Result;

#[derive(Clone, Copy, Debug)]
pub struct Smoother {
    alpha: f32,
    threshold: u16,
    pub previous: u16,
}
impl Smoother {
    pub fn new(alpha: f32, threshold: u16) -> Result<Self> {
        if !alpha.is_finite() || !(0.0..=1.0).contains(&alpha) {
            return Err("invalid smoothing alpha".into());
        }
        Ok(Self {
            alpha,
            threshold,
            previous: 0,
        })
    }
    pub fn update(&mut self, pressure: u16, track_state: u32) -> u16 {
        if track_state == 1 {
            self.previous = 0
        } else if self.previous == 0 {
            self.previous = pressure
        } else if pressure.abs_diff(self.previous) < self.threshold {
            if pressure == 4096 {
                self.previous = pressure
            }
        } else {
            let new = self.alpha * f32::from(pressure);
            let old = (1.0 - self.alpha) * f32::from(self.previous);
            self.previous = (new + old) as u16;
        }
        self.previous
    }
}
#[derive(Clone, Copy, Debug)]
pub struct Curve {
    pub mode: u32,
    pub coefficients: [i16; 4],
}
fn signed_conversion(value: f64) -> i32 {
    value as i32
}
fn inverse(pressure: u16, coefficients: [[f32; 5]; 2]) -> f32 {
    let value = pressure as i16;
    if value < 0 {
        return 0.0;
    }
    let c = coefficients[usize::from(value >= 512)];
    let v = f32::from(value);
    let square = v * v;
    let cube = square * v;
    let fourth = cube * v;
    // Python/native oracle rounds these multiply-plus-add expressions once.
    let accumulate = |a: f32, b: f32, c: f32| ((f64::from(a) * f64::from(b)) + f64::from(c)) as f32;
    let result = accumulate(v, c[0], c[1]);
    let result = accumulate(c[2], square, result);
    let result = accumulate(c[3], cube, result);
    accumulate(c[4], fourth, result)
}
pub fn adjust(pressure: u16, profile: Curve, coefficients: [[f32; 5]; 2]) -> Result<u16> {
    if profile.mode == 0 {
        return Ok(pressure.wrapping_mul(4));
    }
    let v = inverse(pressure, coefficients);
    let [a, b, c, d] = profile.coefficients.map(f32::from);
    let user = match profile.mode {
        1 => a * v + b,
        2 => {
            let denominator = signed_conversion(f64::from(c * v + d));
            if denominator == 0 {
                1023.0
            } else {
                let numerator = a * v + b;
                let result = numerator / (denominator as f32);
                let result = if result > 0.0 { result } else { 0.0 };
                (signed_conversion(f64::from(result)) as u32) as f32
            }
        }
        _ => return Err("unsupported pressure curve".into()),
    };
    // min(1024, NaN) in the reference retains its first argument.
    let limited = if user < 1024.0 { user } else { 1024.0 };
    let value = limited * 4.0;
    Ok(signed_conversion(f64::from(value) + 0.5) as u16)
}

pub fn second_bin(peak: u8, first: u8, last: u8, mask: u32, powers: &[u32]) -> Result<(u32, u8)> {
    let previous = peak.wrapping_sub(1);
    let following = peak.wrapping_add(1);
    let present = |i: u8| (mask >> (i & 31)) & 1 != 0;
    let result = |i: u8| {
        powers
            .get(usize::from(i))
            .copied()
            .map(|p| (p, i))
            .ok_or_else(|| "pressure bin outside bank".to_string())
    };
    if peak == first {
        return if present(following) {
            result(following)
        } else {
            Ok((0, 0))
        };
    }
    let selected = if peak != last {
        let both_next = (mask >> (peak & 31)) >> 1 & 1 != 0;
        if present(previous) && both_next {
            let a = result(following)?;
            let b = result(previous)?;
            return Ok(if a.0 > b.0 { a } else { b });
        }
        if present(following) {
            result(following)?
        } else {
            (0, 0)
        }
    } else {
        (0, 0)
    };
    if present(previous) {
        result(previous)
    } else {
        Ok(selected)
    }
}
#[derive(Clone, Copy, Debug, Default)]
pub struct BinCalibration {
    pub peak: u8,
    pub second: u8,
    pub start: u8,
    pub mode: u8,
    pub coefficients: [i16; 4],
}
pub fn index(peak: u8, second: u8, powers: &[u32], table: &[BinCalibration; 10]) -> Result<u16> {
    let row = table
        .iter()
        .find(|x| x.peak == peak && x.second == second)
        .ok_or("calibration pair missing")?;
    let (mut magnitude_sum, mut weighted) = (0.0_f32, 0.0_f32);
    if row.mode == 1 || row.mode == 2 {
        for (i, coefficient) in row.coefficients.iter().take(3).copied().enumerate() {
            if coefficient != 0 {
                let power = *powers
                    .get(usize::from(row.start.wrapping_add(i as u8)))
                    .ok_or("calibration bin outside bank")? as f32;
                let magnitude = f64::from(power).sqrt() as f32;
                magnitude_sum += if row.mode == 1 { magnitude } else { power };
                weighted += magnitude * f32::from(coefficient);
            }
        }
        if row.mode == 2 {
            magnitude_sum = f64::from(magnitude_sum).sqrt() as f32
        }
    }
    let denominator = weighted + magnitude_sum * f32::from(row.coefficients[3]);
    let ratio = magnitude_sum / denominator;
    let value = f64::from(ratio * 22_054_884.0 - 945.0) + 0.5;
    Ok(signed_conversion(value).clamp(1, 256) as u16)
}

#[derive(Clone, Copy, Debug)]
pub struct Digital {
    pub values: [i32; 6],
    pub bits: [u8; 6],
    pub special: bool,
    pub enabled: bool,
    pub category: i32,
}
pub fn combine(initial: u16, source: Digital, squared_threshold: f64) -> (u16, u32) {
    let threshold = if squared_threshold >= 0.0 {
        squared_threshold.sqrt() as f32
    } else {
        f32::NAN
    };
    let magnitude = source.values.map(|x| i64::from(x).abs() as f32);
    let bits = source.bits.map(u32::from);
    if source.special {
        if !source.enabled {
            return (0, 0);
        }
        let pressure = if magnitude.iter().all(|v| threshold < *v) {
            bits[0] << 9
                | bits[1] << 8
                | (bits[2] & 1) << 7
                | (bits[3] & 3) << 6
                | (bits[4] & 7) << 5
                | (bits[5] & 15) << 4
        } else {
            65535
        };
        return (pressure as u16, 2);
    }
    let mut adjusted = i64::from(initial);
    let mut skip = false;
    let decoded = if threshold < magnitude[0] {
        let mut partial = bits[0] << 3;
        if magnitude[1] <= threshold {
            (partial & 255) | 4
        } else {
            partial |= bits[1] << 2;
            if magnitude[2] <= threshold {
                (partial & 255) | 2
            } else {
                partial |= bits[2] << 1;
                if magnitude[3] <= threshold {
                    (partial & 255) | 1
                } else {
                    bits[3] | (partial & 255)
                }
            }
        }
    } else if threshold < magnitude[1] {
        8
    } else if threshold.partial_cmp(&magnitude[2]) != Some(std::cmp::Ordering::Less) {
        skip = true;
        0
    } else {
        8
    };
    if !skip {
        if initial == 256 {
            if decoded == 15 && bits[4] != 0 && bits[5] != 0 {
                return (1024, 1);
            }
            adjusted = 255;
        }
        let low = (adjusted & 0xe0) + i64::from(decoded);
        let high = ((adjusted & 0xe0) | 16) + i64::from(decoded);
        let chosen = if ((low - adjusted).abs() & 65535) <= ((high - adjusted).abs() & 65535) {
            low
        } else {
            high
        };
        let delta = (chosen & 65535) - adjusted;
        if delta < 8 {
            adjusted = if delta > -8 { chosen } else { chosen + 16 }
        } else if chosen & 65535 > 15 {
            adjusted = chosen - 16
        }
    }
    let pressure = (bits[4] & 127) << 1 | bits[5] | ((adjusted as u32) << 2);
    let contact = if magnitude[..3].iter().any(|v| threshold < *v)
        && decoded == 0
        && source.category < 2
        && bits[4] == 0
        && bits[5] == 0
    {
        if initial != 0 {
            2
        } else {
            0
        }
    } else {
        1
    };
    (pressure as u16, contact)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn smoothing_reset_and_full_scale() {
        let mut s = Smoother::new(0.5, 10).unwrap();
        assert_eq!(s.update(100, 2), 100);
        assert_eq!(s.update(105, 2), 100);
        assert_eq!(s.update(200, 2), 150);
        assert_eq!(s.update(4090, 1), 0);
        assert_eq!(s.update(4090, 2), 4090);
        assert_eq!(s.update(4096, 2), 4096);
    }
    #[test]
    fn neighbors_keep_tie_order() {
        assert_eq!(second_bin(1, 0, 2, 7, &[10, 20, 10]).unwrap(), (10, 0));
        assert!(second_bin(0, 0, 1, 2, &[1]).is_err());
    }
}
