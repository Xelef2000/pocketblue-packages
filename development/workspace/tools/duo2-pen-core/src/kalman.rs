//! Finite four-state reference filter. Matches the pinned Python oracle's
//! compensated summation, not an assertion of native Eigen evaluation order.
fn sum(values: impl IntoIterator<Item = f64>) -> f64 {
    let (mut hi, mut lo) = (0.0f64, 0.0f64);
    for x in values {
        let t = hi + x;
        lo += if hi.abs() >= x.abs() {
            (hi - t) + x
        } else {
            (x - t) + hi
        };
        hi = t;
    }
    if lo != 0.0 && lo.is_finite() {
        hi + lo
    } else {
        hi
    }
}
fn mul<const M: usize, const K: usize, const N: usize>(
    a: [[f64; K]; M],
    b: [[f64; N]; K],
) -> [[f64; N]; M] {
    std::array::from_fn(|i| std::array::from_fn(|j| sum((0..K).map(|k| a[i][k] * b[k][j]))))
}
fn diagonal(value: f64) -> [[f64; 4]; 4] {
    std::array::from_fn(|i| std::array::from_fn(|j| if i == j { value } else { 0.0 }))
}
pub fn measurement_noise(previous: f64, current: f64) -> Result<[f64; 2], String> {
    if ![previous, current]
        .iter()
        .all(|x| x.is_finite() && (0.0..=1e6).contains(x))
    {
        return Err("invalid measurement".into());
    }
    let (previous, current) = (previous as f32, current as f32);
    let (old, new) = if previous > current {
        (0.2f32, 0.8f32)
    } else {
        (0.8f32, 0.2f32)
    };
    let filtered = previous * old + current * new;
    let deficit = 1.0f32 - filtered.max(0.5);
    let response = if filtered > 1.0 {
        0.0
    } else {
        deficit + deficit
    };
    let noise = (response * response) * 32.0f32 + 0.2f32;
    Ok([f64::from(filtered), f64::from(noise)])
}
pub fn process_noise(
    previous_speed: f64,
    previous: [f64; 2],
    current: [f64; 2],
    previous_counter: u8,
    counter: u8,
) -> Result<[f64; 3], String> {
    if !previous_speed.is_finite()
        || !(0.0..=1e6).contains(&previous_speed)
        || !previous
            .into_iter()
            .chain(current)
            .all(|x| x.is_finite() && x.abs() <= f64::from(1 << 20))
    {
        return Err("invalid process noise input".into());
    }
    let elapsed = counter.wrapping_sub(previous_counter);
    if elapsed == 0 {
        return Err("zero counter delta".into());
    }
    let dx = current[0] - previous[0];
    let dy = current[1] - previous[1];
    let speed = (dx * dx + dy * dy).sqrt() / f64::from(elapsed);
    let filtered = previous_speed * 0.8 + speed * 0.2;
    let noise = if filtered > 200.0 {
        0.22
    } else {
        filtered.max(0.0) / 200.0 * 0.2 + 0.02
    };
    Ok([filtered, speed, noise])
}
#[derive(Clone, Debug)]
pub struct Kalman {
    pub state: Option<[f64; 4]>,
    pub covariance: [[f64; 4]; 4],
    pub measurement: f64,
    pub speed: f64,
    pub previous_xy: [f64; 2],
    pub previous_counter: u8,
}
impl Default for Kalman {
    fn default() -> Self {
        Self {
            state: None,
            covariance: diagonal(0.1),
            measurement: 0.0,
            speed: 0.0,
            previous_xy: [0.0; 2],
            previous_counter: 0,
        }
    }
}
impl Kalman {
    pub fn update(
        &mut self,
        xy: [f64; 2],
        counter: u8,
        measurement: f64,
    ) -> Result<([f64; 2], Option<f64>), String> {
        if !xy
            .iter()
            .all(|x| x.is_finite() && x.abs() <= f64::from(1 << 20))
            || !measurement.is_finite()
            || !(0.0..=1e6).contains(&measurement)
        {
            return Err("invalid Kalman input".into());
        }
        let mut instantaneous = None;
        if let Some(state) = self.state {
            let [new_speed, speed, q] = process_noise(
                self.speed,
                self.previous_xy,
                xy,
                self.previous_counter,
                counter,
            )?;
            let [m, r] = measurement_noise(self.measurement, measurement)?;
            self.measurement = m;
            self.speed = new_speed;
            instantaneous = Some(speed);
            let a = [
                [1.0, 0.0, 0.8, 0.0],
                [0.0, 1.0, 0.0, 0.8],
                [0.0, 0.0, 0.8, 0.0],
                [0.0, 0.0, 0.0, 0.8],
            ];
            let prediction = mul(a, state.map(|x| [x])).map(|x| x[0]);
            let transpose = std::array::from_fn(|i| std::array::from_fn(|j| a[j][i]));
            let mut p = mul(mul(a, self.covariance), transpose);
            for (i, row) in p.iter_mut().enumerate() {
                row[i] += q;
            }
            let (s00, s01, s10, s11) = (p[0][0] + r, p[0][1], p[1][0], p[1][1] + r);
            let det = s00 * s11 - s01 * s10;
            if !det.is_finite() || det <= 0.0 {
                return Err("invalid innovation covariance".into());
            }
            let inverse = [[s11 / det, -s01 / det], [-s10 / det, s00 / det]];
            let gain = mul(p.map(|row| [row[0], row[1]]), inverse);
            let residual = [xy[0] - prediction[0], xy[1] - prediction[1]];
            self.state = Some(std::array::from_fn(|i| {
                prediction[i] + sum((0..2).map(|j| gain[i][j] * residual[j]))
            }));
            let mut correction = diagonal(1.0);
            for i in 0..4 {
                for j in 0..2 {
                    correction[i][j] -= gain[i][j];
                }
            }
            self.covariance = mul(correction, p);
        } else {
            self.state = Some([xy[0], xy[1], 0.0, 0.0]);
        }
        self.previous_xy = xy;
        self.previous_counter = counter;
        let state = self.state.ok_or("missing Kalman state")?;
        Ok(([state[0], state[1]], instantaneous))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn duplicate_counter_does_not_mutate_noise_or_matrix_state() {
        let mut s = Kalman::default();
        s.update([1.0, 2.0], 255, 0.5).unwrap();
        let before = s.clone();
        assert!(s.update([5.0, 6.0], 255, 0.1).is_err());
        assert_eq!(s.state, before.state);
        assert_eq!(s.covariance, before.covariance);
        assert_eq!(s.measurement, before.measurement);
        assert_eq!(s.speed, before.speed);
        assert_eq!(s.previous_xy, before.previous_xy);
        assert!(s.update([5.0, 6.0], 0, 0.1).is_ok());
    }
}
