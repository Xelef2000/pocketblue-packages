//! Retained speed estimation with caller-supplied profile and bounded histories.
use crate::Result;
const MAX_HISTORY: usize = 256;
// Match the pinned offline oracle's generated invalid-operation NaN word on
// every architecture. Existing NaNs keep their payload and sign.
fn multiply(a: f32, b: f32) -> f32 {
    if (a == 0.0 && b.is_infinite()) || (b == 0.0 && a.is_infinite()) {
        f32::from_bits(0xffc00000)
    } else {
        a * b
    }
}
fn divide(a: f32, b: f32) -> f32 {
    if b != 0.0 {
        if a.is_infinite() && b.is_infinite() {
            f32::from_bits(0xffc00000)
        } else {
            a / b
        }
    } else if a == 0.0 || a.is_nan() {
        f32::from_bits(0x7fc00000)
    } else {
        f32::INFINITY.copysign(a * 1.0_f32.copysign(b))
    }
}
#[derive(Clone, Debug)]
pub struct Profile {
    pub noise_a: f32,
    pub noise_b: f32,
    pub min_time: f32,
    pub max_time: f32,
    pub position_noise: f32,
    pub min_position_noise: f32,
    pub hysteresis: f32,
    pub max_speed: f32,
    pub inverse_max: f32,
    pub data_count: usize,
    pub speed_count: usize,
    pub weights: Vec<f32>,
}
#[derive(Clone, Copy, Debug, Default)]
pub struct Sample {
    pub position: [i32; 2],
    pub noise: [f32; 2],
    pub timestamp: i32,
}
#[derive(Clone, Copy, Debug)]
pub struct Input {
    pub state: u8,
    pub kind: u32,
    pub mode: u32,
    pub category: u32,
    pub suppressed: bool,
    pub position: [i32; 2],
    pub noise: [f32; 2],
    pub timestamp: i32,
    pub frequency: f32,
}
#[derive(Clone, Debug)]
pub struct Estimator {
    pub long_timestamp: bool,
    pub stopped: bool,
    pub frequency: f32,
    pub speed: f32,
    pub selected: [f32; 4],
    pub raw_speed: f32,
    pub smooth: f32,
    pub updated: bool,
    pub threshold: f32,
    pub history: Vec<Sample>,
    pub speeds: Vec<f32>,
    pub times: Vec<f32>,
    pub features: Vec<[f32; 4]>,
    profile: Profile,
}
impl Estimator {
    pub fn set_profile(&mut self, profile: Profile) -> Result<()> {
        let checked = Self::new(profile, false)?;
        self.profile = checked.profile;
        Ok(())
    }
    pub fn new(profile: Profile, long_timestamp: bool) -> Result<Self> {
        if profile.data_count > MAX_HISTORY
            || profile.speed_count > MAX_HISTORY
            || profile.weights.len() > MAX_HISTORY
        {
            return Err("speed history exceeds bounded capacity".into());
        }
        Ok(Self {
            long_timestamp,
            stopped: false,
            frequency: 0.0,
            speed: 0.0,
            selected: [0.0; 4],
            raw_speed: 0.0,
            smooth: 0.0,
            updated: false,
            threshold: 0.0,
            history: Vec::with_capacity(MAX_HISTORY + 1),
            speeds: Vec::with_capacity(MAX_HISTORY + 1),
            times: Vec::with_capacity(MAX_HISTORY),
            features: Vec::with_capacity(MAX_HISTORY),
            profile,
        })
    }
    pub fn reset(&mut self) {
        self.history.clear();
        self.speeds.clear();
        self.stopped = false;
    }
    pub fn update(&mut self, source: Input) -> Result<[u8; 2]> {
        // Public state permits offline snapshots, so enforce bounds on restored state too.
        if self.history.len() > MAX_HISTORY || self.speeds.len() > MAX_HISTORY {
            return Err("restored speed history exceeds capacity".into());
        }
        self.updated = false;
        if !matches!(source.state, 1 | 2) || source.kind.wrapping_sub(5) <= 1 || source.suppressed {
            return Ok([0, 0]);
        }
        if source.category < 2 {
            self.reset();
            return Ok([0, 0]);
        }
        if source.category != 2 && source.mode != 1 {
            return Ok([0, 0]);
        }
        let p = &self.profile;
        let current = Sample {
            position: source.position,
            noise: source.noise.map(|v| (v * p.noise_a + p.noise_b) * 100.0),
            timestamp: source.timestamp,
        };
        self.frequency = source.frequency;
        self.times.clear();
        self.features.clear();
        for old in self.history.iter().rev() {
            let mut delta = current.timestamp.wrapping_sub(old.timestamp);
            if delta < 0 {
                delta = delta.wrapping_add(if self.long_timestamp { 16777216 } else { 65536 });
            }
            let elapsed = divide(delta as f32, self.frequency) * 0.001_f32;
            self.times.push(elapsed);
            if elapsed < p.min_time || elapsed > p.max_time {
                continue;
            }
            let differences = std::array::from_fn::<_, 2, _>(|i| {
                current.position[i].wrapping_sub(old.position[i])
            });
            let reciprocal = divide(1.0, elapsed);
            let velocities = differences.map(|v| multiply(v as f32, reciprocal));
            let ratios = std::array::from_fn::<_, 2, _>(|i| {
                let noise = current.noise[i] * current.noise[i] + old.noise[i] * old.noise[i];
                divide(
                    differences[i].wrapping_abs() as f32,
                    f64::from(noise).sqrt() as f32,
                )
            });
            let ratio = if ratios[0] > ratios[1] {
                ratios[0]
            } else {
                ratios[1]
            };
            self.features
                .push([velocities[0], velocities[1], ratio, elapsed]);
        }
        self.history.push(current);
        if self.history.len() > p.data_count {
            self.history.remove(0);
        }
        self.updated = true;
        let Some(mut selected) = self.features.last().copied() else {
            return Ok([0, 0]);
        };
        for feature in &self.features {
            if feature[2] >= p.position_noise {
                selected = *feature;
                break;
            }
        }
        let square = selected[0] * selected[0] + selected[1] * selected[1];
        let mut speed = f64::from(square).sqrt() as f32;
        self.speed = speed;
        self.selected = selected;
        self.raw_speed = speed;
        let threshold = if self.stopped {
            p.min_position_noise * p.hysteresis
        } else {
            p.min_position_noise
        };
        self.threshold = threshold;
        if selected[2] < threshold {
            speed = 0.0;
            self.speed = speed;
        }
        self.stopped = speed <= 0.0;
        self.speeds.push(speed);
        if self.speeds.len() > p.speed_count {
            self.speeds.remove(0);
        }
        let (mut total, mut weights) = (0.0_f32, 0.0_f32);
        for (value, weight) in self.speeds.iter().rev().zip(&p.weights) {
            total += value * weight;
            weights += weight;
        }
        self.smooth = divide(total, weights);
        let limited = if self.smooth <= p.max_speed {
            self.smooth
        } else {
            p.max_speed
        };
        let quantized = p.inverse_max * (limited * 63.0);
        Ok([1, (f64::from(quantized).round() as i32) as u8])
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn profile() -> Profile {
        Profile {
            noise_a: 0.0,
            noise_b: 1.0,
            min_time: 0.0,
            max_time: 1000.0,
            position_noise: 0.0,
            min_position_noise: 0.0,
            hysteresis: 1.0,
            max_speed: 1000.0,
            inverse_max: 0.001,
            data_count: 16,
            speed_count: 5,
            weights: vec![1.0; 5],
        }
    }
    #[test]
    fn wraps_timestamp_and_retains_only_bounded_history() {
        let mut s = Estimator::new(profile(), false).unwrap();
        let mut input = Input {
            state: 1,
            kind: 0,
            mode: 1,
            category: 2,
            suppressed: false,
            position: [0, 0],
            noise: [0.0; 2],
            timestamp: 65530,
            frequency: 0.001,
        };
        assert_eq!(s.update(input).unwrap(), [0, 0]);
        input.timestamp = 4;
        input.position = [100, 0];
        assert_eq!(s.update(input).unwrap()[0], 1);
        assert_eq!(s.times[0], 10.0);
        for i in 0..50 {
            input.timestamp = 5 + i;
            s.update(input).unwrap();
        }
        assert_eq!(s.history.len(), 16);
        assert_eq!(s.speeds.len(), 5);
    }
    #[test]
    fn rejects_excessive_profile_and_preserves_zero_division_nan_word() {
        let mut p = profile();
        p.data_count = 257;
        assert!(Estimator::new(p, false).is_err());
        assert_eq!(divide(0.0, 0.0).to_bits(), 0x7fc00000);
        assert_eq!(divide(1.0, -0.0), f32::NEG_INFINITY);
    }
}
