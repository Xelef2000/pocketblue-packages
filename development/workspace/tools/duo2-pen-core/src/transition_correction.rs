//! Retained method-transition corrections. Geometry wraps at signed 32 bits.
fn norm(pair: [i32; 2]) -> f32 {
    let square = pair[0]
        .wrapping_mul(pair[0])
        .wrapping_add(pair[1].wrapping_mul(pair[1]));
    if square < 0 {
        f32::NAN
    } else {
        (square as f32).sqrt()
    }
}
fn valid_weight(weight: f64) -> bool {
    weight.is_finite() && (0.0..=100.0).contains(&weight)
}
fn difference(a: [i32; 2], b: [i32; 2]) -> [i32; 2] {
    std::array::from_fn(|i| a[i].wrapping_sub(b[i]))
}
pub fn triangle(
    delta: [i32; 2],
    previous: [i32; 2],
    xy: [i32; 2],
    weight: f64,
    complementary: bool,
) -> Result<Option<[i32; 2]>, String> {
    if !valid_weight(weight) {
        return Err("invalid triangle weight".into());
    }
    let distance = norm(delta);
    if !(distance > 5.0 && distance < 300.0) {
        return Ok(None);
    }
    let movement = norm(difference(xy, previous));
    let allowance = weight as f32 * movement;
    if allowance.partial_cmp(&distance) != Some(std::cmp::Ordering::Less) {
        return Ok(None);
    }
    let ratio = allowance / distance;
    let ratio = if complementary { 1.0f32 - ratio } else { ratio };
    Ok(Some(delta.map(|v| ((v as f32) * ratio).round() as i32)))
}
#[derive(Clone, Debug)]
pub struct Triangle {
    pub methods: [u8; 2],
    pub candidates: [[i32; 2]; 10],
    pub delta: [i32; 2],
    pub active: u8,
}
impl Triangle {
    fn remember(&mut self, methods: [u8; 2], candidates: [[i32; 2]; 10]) {
        self.methods = methods;
        self.candidates = candidates;
    }
    pub fn select(
        &mut self,
        enabled: bool,
        methods: [u8; 2],
        candidates: [[i32; 2]; 10],
        mut statistics: [u32; 4],
    ) -> Result<(bool, [u32; 4]), String> {
        if self.methods.into_iter().chain(methods).any(|v| v > 10) {
            return Err("unsupported triangle method".into());
        }
        let old = self.methods;
        if !enabled
            || old.contains(&10)
            || methods.contains(&10)
            || (old == methods && self.active == 0)
        {
            self.remember(methods, candidates);
            self.delta = [0, 0];
            return Ok((false, statistics));
        }
        if old == methods {
            return Ok((true, statistics));
        }
        let retain = std::array::from_fn::<_, 2, _>(|i| {
            (old[i] == 6 && ([3, 7].contains(&methods[i]) || methods[i ^ 1] == 7))
                || (old[i] == 3 && ![3, 6].contains(&methods[i]))
        });
        self.delta = std::array::from_fn(|i| {
            let table = if retain[i] {
                &self.candidates
            } else {
                &candidates
            };
            table[usize::from(old[i])][i]
                .wrapping_sub(table[usize::from(methods[i])][i])
                .wrapping_add(self.delta[i])
        });
        for (i, (a, b)) in [(3, 6), (6, 3), (6, 7), (7, 6)].into_iter().enumerate() {
            if old.contains(&a) && methods.contains(&b) {
                statistics[i] = statistics[i].wrapping_add(1);
                break;
            }
        }
        Ok((true, statistics))
    }
    pub fn update(&mut self, v: TriangleInput) -> Result<([i32; 2], [u32; 4]), String> {
        if ![7, 8].contains(&v.report_state) {
            return Ok((v.xy, v.statistics));
        }
        let (selected, statistics) =
            self.select(v.enabled, v.methods, v.candidates, v.statistics)?;
        if !selected {
            return Ok((v.xy, statistics));
        }
        let correction = triangle(self.delta, v.previous_xy, v.current_xy, v.weight, true)?;
        self.active = u8::from(correction.is_some());
        self.remember(v.methods, v.candidates);
        self.delta = correction.unwrap_or([0, 0]);
        Ok((
            std::array::from_fn(|i| v.xy[i].wrapping_add(self.delta[i])),
            statistics,
        ))
    }
}
#[derive(Clone, Copy, Debug)]
pub struct TriangleInput {
    pub xy: [i32; 2],
    pub report_state: u32,
    pub enabled: bool,
    pub methods: [u8; 2],
    pub candidates: [[i32; 2]; 10],
    pub previous_xy: [i32; 2],
    pub current_xy: [i32; 2],
    pub weight: f64,
    pub statistics: [u32; 4],
}
#[derive(Clone, Copy, Debug)]
pub struct Retained {
    pub retained: [i32; 2],
    pub previous: [i32; 2],
    pub previous_xy: [i32; 2],
    pub methods: [u32; 2],
}
#[derive(Clone, Copy, Debug)]
pub struct RetainedInput {
    pub category: u32,
    pub report_state: u32,
    pub valid: u8,
    pub hold: u8,
    pub xy: [i32; 2],
    pub correction: [i32; 2],
    pub methods: [u32; 2],
    pub mode: u8,
    pub previous_mode: u8,
    pub prior_category: u32,
    pub weight: f64,
}
impl Retained {
    pub fn update(&mut self, v: RetainedInput) -> Result<([i32; 2], u8, u8), String> {
        if v.mode > 2 || v.previous_mode > 2 || !valid_weight(v.weight) {
            return Err("unsupported retained-correction input".into());
        }
        if v.category == 0 {
            return Ok((v.correction, v.valid, v.hold));
        }
        let mut output_valid = 1;
        let mut hold = v.hold;
        if v.mode == 1 {
            self.retained = self.previous;
            hold = 1;
        } else if v.mode == 2 {
            self.retained = [0, 0];
            output_valid = 0;
        } else if ![7, 8].contains(&v.report_state) {
            output_valid = u8::from(v.previous_mode != 2);
        } else if v.valid != 0 {
            let changed = v.methods != self.methods;
            if v.previous_mode != 0 || changed {
                self.methods = v.methods;
            }
            let limit = (v.previous_mode == 0 && changed && [2, 3].contains(&v.category))
                || (v.previous_mode != 0 && v.category == 2 && v.prior_category != 2);
            let mut result = v.correction;
            if limit {
                let delta = difference(v.correction, self.retained);
                let distance = norm(delta);
                if distance < 300.0 && distance > 5.0 {
                    let allowance = v.weight as f32 * norm(difference(v.xy, self.previous_xy));
                    if allowance < distance {
                        let ratio = allowance / distance;
                        result = std::array::from_fn(|i| {
                            self.retained[i]
                                .wrapping_add((ratio * (delta[i] as f32)).round() as i32)
                        });
                    }
                }
            }
            self.retained = result;
            self.previous_xy = v.xy;
        }
        self.previous = self.retained;
        Ok((self.retained, output_valid, hold))
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn unordered_wrapped_norm_suppresses_triangle() {
        assert!(norm([46341, 0]).is_nan());
        assert_eq!(
            triangle([46341, 0], [0, 0], [1, 1], 1.0, true).unwrap(),
            None
        );
    }
    #[test]
    fn triangle_rounds_half_away_from_zero() {
        assert_eq!(
            triangle([10, -10], [0, 0], [5, 5], 1.0, false).unwrap(),
            Some([5, -5])
        );
    }
    #[test]
    fn first_transition_counter_wins_and_wraps() {
        let mut s = Triangle {
            methods: [3, 6],
            candidates: [[0, 0]; 10],
            delta: [0, 0],
            active: 0,
        };
        let (_, stats) = s.select(true, [6, 3], [[0, 0]; 10], [u32::MAX; 4]).unwrap();
        assert_eq!(stats, [0, u32::MAX, u32::MAX, u32::MAX]);
        assert_eq!(s.methods, [3, 6]);
    }
}
