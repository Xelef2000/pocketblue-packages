//! Bounded adaptive position filtering. Configuration comes from the caller.
//! Arithmetic deliberately uses separate binary32 operations, never mul_add.
#[derive(Clone, Copy, Debug)]
pub struct AlphaConfig {
    pub guard_enabled: bool,
    pub state1_override: f64,
    pub final_override: f64,
}
fn weight(v: f64) -> bool {
    v.is_finite() && (0.0..=1.0).contains(&v)
}
fn denominator(v: f64) -> bool {
    v.is_finite() && (0.001..=1e6).contains(&v)
}
fn positions(a: [i32; 2], b: [i32; 2]) -> bool {
    a.into_iter()
        .chain(b)
        .all(|x| (-(1 << 20)..=(1 << 20)).contains(&x))
}
impl AlphaConfig {
    pub fn validate(&self) -> Result<(), String> {
        if !weight(self.state1_override) || !weight(self.final_override) {
            return Err("invalid alpha configuration".into());
        }
        Ok(())
    }
}
#[derive(Clone, Copy, Debug, Default)]
pub struct Alpha {
    pub counter: i32,
    pub guard_active: bool,
    pub delta: [f32; 2],
}
impl Alpha {
    #[allow(clippy::too_many_arguments)]
    pub fn update(
        &mut self,
        config: &AlphaConfig,
        previous: [i32; 2],
        current: [i32; 2],
        state: u8,
        denom: f64,
        bias: f64,
        b4: bool,
        b5: bool,
    ) -> Result<[f32; 2], String> {
        config.validate()?;
        if !positions(previous, current)
            || !denominator(denom)
            || !weight(bias)
            || !(0..=20).contains(&self.counter)
        {
            return Err("invalid alpha input/state".into());
        }
        let delta = std::array::from_fn(|i| (previous[i] - current[i]) as f32 * 0.01f32);
        self.delta = delta;
        let mut bias = bias as f32;
        let mut w;
        if state == 1 && b4 {
            w = config.state1_override as f32;
            bias = 0.0;
        } else {
            let mut cap = 1.0f32;
            if config.guard_enabled {
                if state == 2 {
                    let large = delta.iter().all(|x| x.abs() > 6.0);
                    if self.guard_active {
                        if large {
                            self.counter = 20;
                        } else {
                            self.counter -= 1;
                            if self.counter < 0 {
                                self.counter = 0;
                                self.guard_active = false;
                            }
                        }
                    } else if large {
                        self.counter += 1;
                        if self.counter >= 5 {
                            self.counter = 20;
                            self.guard_active = true;
                        }
                    } else {
                        self.counter = 0;
                    }
                }
                if self.guard_active {
                    cap = 0.1f32;
                }
            }
            let distance = (delta[0] * delta[0] + delta[1] * delta[1]).sqrt();
            let scaled = (distance * 100.0f32) / (denom as f32);
            w = cap.min(scaled + bias);
        }
        if b5 {
            w = config.final_override as f32;
            bias = 0.0;
        }
        Ok([w, bias])
    }
}
#[derive(Clone, Debug)]
pub struct IirConfig {
    pub alpha: AlphaConfig,
    pub categories: Vec<[f64; 2]>,
    pub normal_bias: f64,
    pub special_bias: f64,
    pub transition_cap: f64,
    pub transition_samples: u8,
    pub edge_cap: f64,
}
impl IirConfig {
    pub fn validate(&self) -> Result<(), String> {
        self.alpha.validate()?;
        if !(4..=256).contains(&self.categories.len())
            || ![
                self.normal_bias,
                self.special_bias,
                self.transition_cap,
                self.edge_cap,
            ]
            .into_iter()
            .all(weight)
            || !self
                .categories
                .iter()
                .all(|v| weight(v[0]) && denominator(v[1]))
        {
            return Err("invalid IIR configuration".into());
        }
        Ok(())
    }
}
#[derive(Clone, Copy, Debug)]
pub struct Input {
    pub previous: [i32; 2],
    pub current: [i32; 2],
    pub previous_state: u8,
    pub current_state: u8,
    pub category: usize,
    pub previous_mode: u32,
    pub regions: [i32; 2],
    pub speeds: [f64; 2],
    pub report_mode: u32,
    pub flags: [bool; 4],
    pub normal_override: Option<f64>,
    pub edge_override: Option<f64>,
}
fn edge(regions: [i32; 2], speeds: [f64; 2], mode: u32) -> bool {
    mode != 1 && (0..2).any(|i| regions[i] >= 4 && speeds[i] as f32 > 100.0)
}
#[derive(Clone, Copy, Debug, Default)]
pub struct Iir {
    pub alpha: Alpha,
    pub previous_regions: [i32; 2],
    pub transition_remaining: u8,
}
impl Iir {
    pub fn update(&mut self, c: &IirConfig, v: &Input) -> Result<[f32; 2], String> {
        c.validate()?;
        if !positions(v.previous, v.current)
            || v.previous_state > 5
            || v.current_state > 5
            || v.category >= c.categories.len()
            || !v
                .speeds
                .iter()
                .all(|s| s.is_finite() && (*s as f32).is_finite())
            || ![v.normal_override, v.edge_override]
                .into_iter()
                .flatten()
                .all(weight)
        {
            return Err("invalid IIR input".into());
        }
        if v.previous_state == 0 {
            return Ok(v.current.map(|x| x as f32));
        }
        let norm = |s| if s == 5 { 2 } else { s };
        let mut w;
        if norm(v.previous_state) != norm(v.current_state) {
            w = if v.previous_state == 1 { 1.0 } else { 0.5 };
            self.transition_remaining = 0;
        } else {
            let [mut bias, mut denom] = c.categories[v.category];
            if v.previous_state >= 2 {
                bias = if v.previous_mode == 2 {
                    c.special_bias
                } else {
                    c.normal_bias
                };
                denom = c.categories[3][1];
            }
            w = self.alpha.update(
                &c.alpha,
                v.previous,
                v.current,
                v.previous_state,
                denom,
                bias,
                v.flags[0],
                v.flags[1],
            )?[0];
            if v.regions != self.previous_regions || v.flags[2] || v.flags[3] {
                self.transition_remaining = c.transition_samples;
            }
            if self.transition_remaining != 0 {
                w = w.min(c.transition_cap as f32);
                self.transition_remaining -= 1;
            }
            if edge(v.regions, v.speeds, v.report_mode) {
                w = v
                    .edge_override
                    .map_or_else(|| w.min(c.edge_cap as f32), |x| x as f32);
            } else if let Some(x) = v.normal_override {
                w = x as f32;
            }
        }
        self.previous_regions = v.regions;
        Ok(std::array::from_fn(|i| {
            ((v.current[i] - v.previous[i]) as f32 * w) + v.previous[i] as f32
        }))
    }
}
/// A plan preserves callback ordering: initialize, IIR, Kalman, then blending.
#[derive(Clone, Copy, Debug)]
pub struct Plan {
    pub initialize: bool,
    pub iir: bool,
    pub kalman: bool,
    pub mode: u8,
    pub samples: u8,
}
impl Plan {
    pub fn combine(&self, iir: [f64; 2], kalman: [f64; 2]) -> [f64; 2] {
        if self.samples == 0 {
            return if self.mode == 2 { kalman } else { iir };
        }
        let (s, t) = if self.mode == 2 {
            (iir, kalman)
        } else {
            (kalman, iir)
        };
        std::array::from_fn(|i| (t[i] * 10.0 + (s[i] - t[i]) * f64::from(self.samples)) / 10.0)
    }
}
#[derive(Clone, Copy, Debug, Default)]
pub struct Selector {
    pub mode: u8,
    pub remaining: u8,
}
impl Selector {
    pub fn prepare(
        &mut self,
        previous: u8,
        current: u8,
        regions: [i32; 2],
        speeds: [f64; 2],
        report_mode: u32,
    ) -> Result<Plan, String> {
        if previous > 5
            || current > 5
            || self.mode > 2
            || self.remaining > 9
            || !speeds
                .iter()
                .all(|s| s.is_finite() && (*s as f32).is_finite())
        {
            return Err("invalid selector input/state".into());
        }
        if previous == 0 {
            self.mode = 0;
            self.remaining = 0;
        }
        let old = self.mode;
        if edge(regions, speeds, report_mode) {
            self.mode = 1;
        } else if old == 0 {
            self.mode = if current == 2 { 2 } else { 1 };
        } else if old == 1 && current == 2 {
            self.mode = 2;
        } else if old == 2 && current == 1 {
            self.mode = 1;
        }
        let initialize = self.mode != old && self.mode == 2;
        if self.mode != old && old != 0 {
            self.remaining = if self.remaining != 0 {
                9 - self.remaining
            } else {
                10
            };
        }
        let samples = self.remaining;
        if samples != 0 {
            self.remaining -= 1;
        }
        Ok(Plan {
            initialize,
            iir: samples != 0 || self.mode != 2,
            kalman: samples != 0 || self.mode == 2,
            mode: self.mode,
            samples,
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn guard_requires_five_large_steps_and_expires_after_twenty_one_quiet_steps() {
        let c = AlphaConfig {
            guard_enabled: true,
            state1_override: 0.7,
            final_override: 0.3,
        };
        let mut s = Alpha::default();
        for _ in 0..4 {
            s.update(&c, [0, 0], [601, 601], 2, 1.0, 0.0, false, false)
                .unwrap();
        }
        assert!(!s.guard_active);
        assert_eq!(
            s.update(&c, [0, 0], [601, 601], 2, 1.0, 0.0, false, false)
                .unwrap()[0],
            0.1f32
        );
        assert_eq!(s.counter, 20);
        for _ in 0..20 {
            s.update(&c, [0, 0], [0, 0], 2, 1.0, 0.0, false, false)
                .unwrap();
        }
        assert!(s.guard_active);
        s.update(&c, [0, 0], [0, 0], 2, 1.0, 0.0, false, false)
            .unwrap();
        assert!(!s.guard_active);
        assert_eq!(
            s.update(&c, [0, 0], [1, 1], 1, 1.0, 0.9, true, true)
                .unwrap(),
            [0.3f32, 0.0]
        );
    }
    #[test]
    fn selector_reversal_keeps_transition_continuity() {
        let mut s = Selector {
            mode: 1,
            remaining: 0,
        };
        let first = s.prepare(1, 2, [0, 0], [0.0, 0.0], 1).unwrap();
        assert!(first.initialize && first.iir && first.kalman);
        assert_eq!(first.combine([10.0, 20.0], [30.0, 40.0]), [10.0, 20.0]);
        let reverse = s.prepare(2, 1, [0, 0], [0.0, 0.0], 1).unwrap();
        assert_eq!(reverse.samples, 0);
        assert_eq!(reverse.combine([10.0, 20.0], [30.0, 40.0]), [10.0, 20.0]);
    }
}
