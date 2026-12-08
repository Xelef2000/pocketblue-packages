//! Caller-owned offset smoothing and stationary-position restriction.
fn bounded(xy: [i32; 2]) -> bool {
    xy.into_iter()
        .all(|v| (-(1 << 20)..=(1 << 20)).contains(&v))
}
#[derive(Clone, Copy, Debug, Default)]
pub struct Offset {
    pub offset: [f32; 2],
    pub valid: bool,
    pub pending_reset: bool,
}
impl Offset {
    #[allow(clippy::too_many_arguments)]
    pub fn update(
        &mut self,
        alpha: f32,
        xy: [i32; 2],
        offset: [i32; 2],
        state: u8,
        enabled: bool,
        hold: bool,
        flag_b8: bool,
        field_b0: u32,
    ) -> Result<[i32; 2], String> {
        if !alpha.is_finite()
            || !(0.0..=1.0).contains(&alpha)
            || !bounded(xy)
            || !bounded(offset)
            || state > 5
            || !self
                .offset
                .iter()
                .all(|v| v.is_finite() && v.abs() <= (1 << 20) as f32)
        {
            return Err("invalid offset input/state".into());
        }
        if !enabled {
            self.valid = false;
            return Ok(xy);
        }
        let mut reset = !self.valid;
        if self.valid {
            if state == 2 || state == 3 || flag_b8 {
                reset = self.pending_reset;
                self.pending_reset = false;
            } else if state == 1 && field_b0 == 0 {
                self.pending_reset = true;
            }
        }
        if reset {
            self.offset = offset.map(|v| v as f32);
            self.valid = true;
        } else if !hold {
            let complement = 1.0f32 - alpha;
            self.offset =
                std::array::from_fn(|i| self.offset[i] * complement + alpha * offset[i] as f32);
        }
        Ok(std::array::from_fn(|i| xy[i] + self.offset[i] as i32))
    }
}
#[derive(Clone, Copy, Debug, Default)]
pub struct Jitter {
    pub anchor: [i32; 2],
    pub candidate: [i32; 2],
    pub count: u32,
    pub active: bool,
}
impl Jitter {
    #[allow(clippy::too_many_arguments)]
    pub fn update(
        &mut self,
        thresholds: &[u32],
        limit: u32,
        xy: [i32; 2],
        previous: u8,
        current: u8,
        category: usize,
        mut remaining: u8,
    ) -> Result<([i32; 2], u8), String> {
        if !(4..=256).contains(&thresholds.len())
            || limit == u32::MAX
            || !bounded(xy)
            || !bounded(self.anchor)
            || !bounded(self.candidate)
            || previous > 5
            || current > 5
            || category >= thresholds.len()
        {
            return Err("invalid jitter input/state".into());
        }
        let dx = i64::from(self.anchor[0]) - i64::from(xy[0]);
        let dy = i64::from(self.anchor[1]) - i64::from(xy[1]);
        // The observed stage uses the low uint32 word, including overflow.
        let squared = (dx * dx + dy * dy) as u32;
        let threshold = thresholds[if current == 1 { category } else { 3 }];
        let reset = previous == 0 || (previous == 1) != (current == 1);
        let mut result = xy;
        if reset || squared >= threshold {
            self.anchor = xy;
            self.candidate = xy;
            self.count = 0;
            self.active = false;
        } else {
            if self.count > limit {
                self.active = true;
                self.anchor = self.candidate;
            } else {
                self.count += 1;
            }
            if self.active {
                result = self.anchor;
                remaining = remaining.saturating_sub(1);
            } else {
                self.candidate = xy;
            }
        }
        Ok((result, remaining))
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn deferred_reset_survives_hold_and_disabled_input() {
        let mut s = Offset::default();
        assert_eq!(
            s.update(0.5, [0, 0], [10, -10], 1, true, false, false, 0)
                .unwrap(),
            [10, -10]
        );
        s.update(0.5, [0, 0], [20, -20], 1, true, true, false, 0)
            .unwrap();
        assert!(s.pending_reset);
        assert_eq!(
            s.update(0.5, [0, 0], [30, -30], 2, true, true, false, 0)
                .unwrap(),
            [30, -30]
        );
        assert!(!s.pending_reset);
        s.update(0.5, [1, 2], [0, 0], 1, false, false, false, 0)
            .unwrap();
        assert!(!s.valid);
    }
    #[test]
    fn activation_uses_strict_limit_and_uint32_squared_distance() {
        let mut s = Jitter::default();
        let t = [100; 4];
        assert_eq!(s.update(&t, 0, [1, 0], 2, 2, 0, 2).unwrap(), ([1, 0], 2));
        assert!(!s.active);
        assert_eq!(s.update(&t, 0, [2, 0], 2, 2, 0, 2).unwrap(), ([1, 0], 1));
        assert!(s.active);
        let mut s = Jitter::default();
        s.update(&t, 0, [65536, 0], 2, 2, 0, 0).unwrap();
        assert_eq!(s.anchor, [0, 0]); // 65536 squared wraps to zero.
    }
}
