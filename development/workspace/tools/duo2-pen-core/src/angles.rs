//! Bounded tilt/azimuth smoothing and four-sample missing-angle interpolation.
#[derive(Clone, Debug)]
pub struct Smoother {
    pub remaining: u16,
    pub previous_unwrapped: f64,
    pub previous_output: u16,
    pub history: Vec<f64>,
}
impl Default for Smoother {
    fn default() -> Self {
        Self {
            remaining: 0,
            previous_unwrapped: 65535.0,
            previous_output: 65535,
            history: Vec::new(),
        }
    }
}
impl Smoother {
    pub fn update(&mut self, value: u16, state: u8, threshold: u16) -> Result<u16, String> {
        if (value >= 36000 && value != 65535)
            || state > 5
            || self.history.len() > 79
            || !self.previous_unwrapped.is_finite()
            || !self.history.iter().all(|v| v.is_finite() && v.abs() <= 1e6)
        {
            return Err("invalid angle input/state".into());
        }
        if value == 65535 {
            if state == 1 || self.remaining == 0 {
                self.previous_output = 65535;
                self.previous_unwrapped = 65535.0;
                self.history.clear();
                return Ok(value);
            }
            self.remaining -= 1;
            return Ok(self.previous_output);
        }
        self.remaining = 80;
        let mut unwrapped = f64::from(value);
        if self.previous_unwrapped != 65535.0
            && (unwrapped - self.previous_unwrapped).abs().trunc() > 20000.0
        {
            unwrapped += if unwrapped > self.previous_unwrapped {
                -36000.0
            } else {
                36000.0
            };
        }
        self.previous_unwrapped = unwrapped;
        if self.history.len() == 79 {
            self.history.remove(0);
        }
        self.history.push(unwrapped);
        let mut ordered = self.history.clone();
        ordered.sort_by(|a, b| a.total_cmp(b));
        let mid = ordered.len() / 2;
        let mut median = if !ordered.len().is_multiple_of(2) {
            ordered[mid]
        } else {
            (ordered[mid - 1] + ordered[mid]) * 0.5
        };
        let output = if self.previous_output == 65535 {
            median as i64
        } else {
            let old = f64::from(self.previous_output);
            if (median - old).abs().trunc() > 20000.0 {
                median += if median > old { -36000.0 } else { 36000.0 };
            }
            if (median - old).abs().trunc() >= f64::from(threshold) {
                ((old as f32) * 0.9f32 + (median as f32) * 0.1f32) as i64
            } else {
                i64::from(self.previous_output)
            }
        };
        self.previous_output = output.rem_euclid(36000) as u16;
        Ok(self.previous_output)
    }
}
pub fn fill_gaps(mut h: [u16; 4], value: u16) -> [u16; 4] {
    if h[3] != 65535 {
        return h;
    }
    let first = if h[1] == 65535 {
        1
    } else if h[2] == 65535 {
        2
    } else {
        3
    };
    let mut previous = i32::from(h[first - 1]);
    let mut delta = i32::from(value) - previous;
    if delta < -20000 {
        delta += 36000;
    } else if delta > 20000 {
        delta -= 36000;
    }
    let step = delta / (5 - first) as i32;
    for sample in h.iter_mut().skip(first) {
        previous += step;
        if previous < 0 {
            previous += 36000;
        } else if previous > 36000 {
            previous -= 36000;
        }
        *sample = previous as u16;
    }
    h
}
pub fn interpolate(mut h: [u16; 4], value: u16, mode: u32) -> (u16, [u16; 4]) {
    if mode == 2 {
        return (0, h);
    }
    if mode != 0 {
        return (h[0], h);
    }
    let mut result = h[0];
    if value == 65535 {
        if h[1] == 65535 {
            return (result, h);
        }
    } else if h[0] == 65535 {
        h = [value; 4];
        result = value;
    } else if h[3] == 65535 {
        h = fill_gaps(h, value);
    }
    (result, [h[1], h[2], h[3], value])
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn invalid_angle_holds_eighty_samples_then_resets() {
        let mut s = Smoother::default();
        s.update(35999, 2, 0).unwrap();
        for _ in 0..80 {
            assert_eq!(s.update(65535, 2, 0).unwrap(), 35999);
        }
        assert_eq!(s.update(65535, 2, 0).unwrap(), 65535);
        assert!(s.history.is_empty());
    }
    #[test]
    fn gap_wrap_preserves_exact_36000() {
        assert_eq!(
            fill_gaps([35999, 65535, 65535, 65535], 3),
            [35999, 36000, 1, 2]
        );
    }
}
