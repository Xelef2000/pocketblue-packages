//! Finite position/pressure interpolation and clock-injected mode transitions.
#[derive(Clone, Copy, Debug)]
pub struct Point {
    pub xy: [i32; 2],
    pub pressure: f64,
}
pub fn interpolate(
    previous: Point,
    origin: Point,
    current: Point,
    counters: [u8; 4],
) -> Result<Point, String> {
    if ![previous, origin, current].iter().all(|p| {
        p.xy.iter().all(|v| (-(1 << 20)..=(1 << 20)).contains(v))
            && p.pressure.is_finite()
            && (0.0..=1.0).contains(&p.pressure)
    }) {
        return Err("invalid interpolation input".into());
    }
    let [base, old, new, target] = counters;
    let a = i64::from(old.wrapping_sub(base));
    let b = i64::from(new.wrapping_sub(base));
    let t = i64::from(target.wrapping_sub(base));
    let product = b * a * (a - b);
    let denominator = (-2 * (a - b) * product) as i32;
    if product == 0 || denominator == 0 {
        return Err("degenerate interpolation history".into());
    }
    let axis = |p: f32, o: f32, n: f32| {
        if p == n {
            return n;
        }
        let u = (n - o) * (a as f32);
        let v = (o - p) * (b as f32);
        let shape = ((o + o) + p) + n * (-3.0f32);
        let linear = ((shape * ((b * a) as f32) + u * (a as f32)) - v * (b as f32))
            / ((product * 2) as i32 as f32);
        let cubic = (v + u) / (denominator as f32);
        let delta = (t - b) as f32;
        let cubic = (cubic * delta) * delta;
        (linear + cubic) * delta + n
    };
    let pressure = axis(
        previous.pressure as f32,
        origin.pressure as f32,
        current.pressure as f32,
    )
    .clamp(0.0, 1.0);
    // Python max(0.0, ...) selects positive zero even for a negative-zero result.
    let pressure = if pressure == 0.0 { 0.0 } else { pressure };
    Ok(Point {
        xy: std::array::from_fn(|i| {
            axis(
                previous.xy[i] as f32,
                origin.xy[i] as f32,
                current.xy[i] as f32,
            ) as i32
        }),
        pressure: f64::from(pressure),
    })
}
#[derive(Clone, Copy, Debug, Default)]
pub struct Mode {
    pub mode: u32,
    pub previous_mode: u32,
    pub timestamp_ns: i64,
}
#[derive(Clone, Copy, Debug)]
pub struct Input {
    pub valid: bool,
    pub pair: [i16; 2],
    pub category: u32,
    pub report_state: u32,
    pub prior_category: u32,
    pub noisy_mode: u32,
    pub report_mode: u32,
    pub hold: bool,
}
impl Mode {
    pub fn update(
        &mut self,
        v: Input,
        mut clock: impl FnMut() -> Result<i64, String>,
    ) -> Result<bool, String> {
        if self.mode > 2 {
            return Err("unsupported interpolation mode".into());
        }
        self.previous_mode = self.mode;
        if !v.valid || v.pair.contains(&-1) {
            if self.mode == 0 {
                if [1, 3, 4].contains(&v.category) && v.report_state != 7 {
                    return Ok(false);
                }
                self.mode = 1;
                self.timestamp_ns = clock()?;
                return Ok(true);
            }
            if self.mode == 1 {
                let now = clock()?;
                if v.category == 2 {
                    return Ok(false);
                }
                if v.prior_category == 2 {
                    self.timestamp_ns = clock()?;
                } else if ((i128::from(now) - i128::from(self.timestamp_ns)) as f64) / 1e9 > 2.0 {
                    self.mode = 2;
                }
            }
            return Ok(false);
        }
        if v.noisy_mode == 1 || v.report_mode == 3 {
            self.mode = 2;
        } else if [1, 3].contains(&v.category) {
            self.mode = 0;
        } else if self.mode != 0 {
            if self.mode == 1 && [2, 5].contains(&v.prior_category) && ![2, 5].contains(&v.category)
            {
                self.timestamp_ns = clock()?;
            } else if [2, 5].contains(&v.category)
                && !([2, 5].contains(&v.prior_category) && v.hold)
            {
                self.mode = 0;
            }
        }
        Ok(false)
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn negative_zero_pressure_clamps_to_positive_zero() {
        let p = Point {
            xy: [0, 0],
            pressure: -0.0,
        };
        assert_eq!(
            interpolate(p, p, p, [0, 1, 2, 3])
                .unwrap()
                .pressure
                .to_bits(),
            0
        );
    }
    #[test]
    fn two_second_boundary_is_strict() {
        let mut s = Mode {
            mode: 1,
            ..Default::default()
        };
        let v = Input {
            valid: false,
            pair: [0, 0],
            category: 0,
            report_state: 0,
            prior_category: 0,
            noisy_mode: 0,
            report_mode: 0,
            hold: false,
        };
        s.update(v, || Ok(2_000_000_000)).unwrap();
        assert_eq!(s.mode, 1);
        s.update(v, || Ok(2_000_000_001)).unwrap();
        assert_eq!(s.mode, 2);
    }
}
