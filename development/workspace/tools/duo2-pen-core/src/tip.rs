//! Caller-calibrated tip offset with the reference's angle approximations.
use std::f64::consts::PI;
pub fn cosine(angle: f64) -> Result<f32, String> {
    if !angle.is_finite() || angle.abs() > 100.0 {
        return Err("unbounded cosine angle".into());
    }
    let mut a = angle as f32;
    let turn = (2.0 * PI) as f32;
    while a > turn {
        a -= turn;
    }
    while a < 0.0 {
        a += turn;
    }
    let phase = a * ((1.0 / (2.0 * PI)) as f32);
    let shift = (((f64::from(phase) + 0.25) as f32 as i32) as f64 + 0.25) as f32;
    let delta = phase - shift;
    let wave = delta * (((f64::from(delta.abs()) - 0.5) as f32) * 16.0f32);
    Ok(wave + (wave * 0.225f32) * ((f64::from(wave.abs()) - 1.0) as f32))
}
pub fn bearing(x: f64, y: f64) -> Result<f32, String> {
    if [x, y].iter().any(|v| !v.is_finite() || v.abs() > 1e10) {
        return Err("unbounded bearing vector".into());
    }
    let x = x as f32;
    let y = y as f32;
    let ax = x.abs();
    let ay = y.abs();
    let angle = if ax == ay {
        45.0f32
    } else {
        let ratio = ax.min(ay) / ax.max(ay);
        let core = f64::from(ratio * ((PI / 4.0) as f32))
            - (f64::from(ratio) * 0.0663 + 0.2447)
                * f64::from(ratio * ((f64::from(ratio) - 1.0) as f32));
        if ax > ay {
            (core * 180.0 / f64::from(PI as f32)) as f32
        } else {
            (core * (-180.0) / f64::from(PI as f32) + 90.0) as f32
        }
    };
    Ok(if x <= 0.0 && y >= 0.0 {
        (180.0 - f64::from(angle)) as f32
    } else if x <= 0.0 && y <= 0.0 {
        (f64::from(angle) + 180.0) as f32
    } else if y <= 0.0 && x >= 0.0 {
        (360.0 - f64::from(angle)) as f32
    } else {
        angle
    })
}
#[derive(Clone, Copy)]
pub struct Tip {
    pub history: [f64; 5],
    pub previous_counter: u32,
    pub entry_field: u32,
}
#[derive(Clone, Copy)]
pub struct Input {
    pub previous: [f64; 2],
    pub current: [f64; 2],
    pub tilt: u16,
    pub azimuth: u16,
    pub counter: u32,
    pub valid: bool,
    pub coefficients: [f64; 5],
    pub tilt_threshold: f64,
    pub angle_alpha: f64,
    pub tilt_alpha: f64,
    pub scale: [f64; 2],
}
impl Tip {
    pub fn update(&mut self, v: Input) -> Result<([i32; 2], bool), String> {
        if v.previous
            .into_iter()
            .chain(v.current)
            .chain(v.coefficients)
            .chain([v.tilt_threshold, v.angle_alpha, v.tilt_alpha])
            .chain(v.scale)
            .chain(self.history)
            .any(|v| !v.is_finite() || v.abs() > 1e10)
            || !(0.0..=1.0).contains(&v.angle_alpha)
            || !(0.0..=1.0).contains(&v.tilt_alpha)
        {
            return Err("invalid tip state/configuration".into());
        }
        let coeff = v.coefficients.map(|v| f64::from(v as f32));
        let threshold = f64::from(v.tilt_threshold as f32);
        let aa = f64::from(v.angle_alpha as f32);
        let ta = f64::from(v.tilt_alpha as f32);
        let scale = v.scale.map(|v| f64::from(v as f32));
        let dx = f64::from((v.current[0] - v.previous[0]) as f32);
        let dy = f64::from((v.current[1] - v.previous[1]) as f32);
        let distance2 = dx * dx + dy * dy;
        let distance = distance2.sqrt();
        let gap = v.counter.wrapping_sub(self.previous_counter);
        let h = &mut self.history;
        if h[0] == 65535.0 || gap > 2 {
            h[0] = f64::from(v.tilt);
        }
        h[0] += (f64::from(v.tilt) - h[0]) * ta;
        let mut magnitude = (distance2 * coeff[0] + distance * coeff[1]) + coeff[2];
        if h[0] <= threshold {
            h[2] = 65535.0;
        } else {
            if h[2] == 65535.0
                || gap > 2
                || (v.azimuth > 27000 && h[1] < 9000.0)
                || ((v.azimuth >> 3) <= 1124 && h[1] > 27000.0)
            {
                h[2] = f64::from(v.azimuth);
            }
            h[2] += (f64::from(v.azimuth) - h[2]) * aa;
            let az = h[2];
            let folded = if (9000.0..18000.0).contains(&az) {
                18000.0 - az
            } else if (18000.0..27000.0).contains(&az) {
                az - 18000.0
            } else if (27000.0..36000.0).contains(&az) {
                36000.0 - az
            } else {
                az
            };
            magnitude += distance * (folded * coeff[3]) + distance2 * (folded * coeff[4]);
        }
        let direction = (f64::from(bearing(dx, dy)?) * (1.0 / 180.0)) * PI;
        if h[4] == 65535.0 || gap > 2 {
            h[4] = direction;
        } else if direction - h[3] > 1.5 * PI {
            h[4] += 2.0 * PI;
        } else if direction - h[3] < -1.5 * PI {
            h[4] -= 2.0 * PI;
        }
        h[4] += (direction - h[4]) * aa;
        if h[4] >= 2.0 * PI {
            h[4] -= 2.0 * PI;
        } else if h[4] < 0.0 {
            h[4] += 2.0 * PI;
        }
        self.previous_counter = v.counter;
        let ox = magnitude * f64::from(cosine(f64::from(h[4] as f32))?);
        let oy = magnitude * f64::from(cosine(f64::from((PI / 2.0 - h[4]) as f32))?);
        if ox.abs() > 0.5 || oy.abs() > 0.5 {
            self.history = [65535.0; 5];
            return Ok(([0, 0], false));
        }
        if !v.valid {
            self.entry_field = 0;
        }
        h[1] = f64::from(v.azimuth);
        h[3] = h[4];
        Ok((
            [(ox * scale[0] + 0.5) as i32, (oy * scale[1] + 0.5) as i32],
            true,
        ))
    }
}
