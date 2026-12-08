//! Explicit signal windows and caller-calibrated predictor features.
fn divide(a: f64, b: f64) -> f64 {
    if b == 0.0 {
        if a == 0.0 || a.is_nan() {
            f64::NAN
        } else {
            f64::INFINITY.copysign(a * b.signum())
        }
    } else {
        a / b
    }
}
fn divide32(a: f32, b: f32) -> f32 {
    divide(f64::from(a), f64::from(b)) as f32
}
// Keep the reference operand order explicit for floating-point review.
#[allow(clippy::assign_op_pattern)]
pub fn normalize_ring(samples: [u32; 19]) -> [f64; 19] {
    let amplitudes = samples.map(|v| f64::from(v).sqrt());
    let mut out = [0.0; 19];
    for axis in 0..2 {
        let values = &amplitudes[axis * 9..axis * 9 + 9];
        let mut total = 0.0;
        for v in values {
            total = *v + total;
        }
        if total == 0.0 {
            out[axis * 9..axis * 9 + 9].fill(f64::NAN);
        } else {
            let factor = 9.0 / total;
            for (i, v) in values.iter().enumerate() {
                out[axis * 9 + i] = *v * factor;
            }
        }
    }
    out[18] = amplitudes[18];
    out
}
pub fn voltage(
    voltage: f64,
    reference: f64,
    signals: [[[u32; 9]; 2]; 2],
) -> Result<[[[f64; 9]; 2]; 2], String> {
    if !voltage.is_finite()
        || !reference.is_finite()
        || !(0.0..=100.0).contains(&voltage)
        || reference <= 0.0
        || reference > 100.0
    {
        return Err("unsupported voltage range".into());
    }
    let reference = reference as f32;
    if reference == 0.0 {
        return Err("zero rounded voltage reference".into());
    }
    let ratio = (voltage as f32) / reference;
    let scale = f64::from(ratio * ratio);
    Ok(signals.map(|s| s.map(|a| a.map(|v| f64::from(v) * scale))))
}
fn directional(v: [f64; 5]) -> f64 {
    let [a, b, c, d, e] = v;
    let total = ((((a + 0.0) + b) + c) + d) + e;
    let negative = a * (-2.0);
    let zero = c * 0.0;
    let doubled = e + e;
    let first = (d + (((negative + 0.0) - b) + zero)) + doubled;
    let second = (d + ((b + (0.0 - (negative + negative))) + zero * 0.0)) + (doubled + doubled);
    let variance = divide(second, total);
    if variance.is_nan() || variance < 0.0 {
        return f64::NAN;
    }
    let root = variance.sqrt();
    divide(divide(first, total), root)
}
#[allow(clippy::too_many_arguments)]
pub fn model(
    tip: [f64; 5],
    slope: [f64; 3],
    moment: [f64; 5],
    coarse: f64,
    ring_position: f64,
    reference: i8,
    antenna: i8,
    offset: u8,
    auxiliary: f64,
) -> Result<[(u8, f64); 11], String> {
    if tip
        .into_iter()
        .chain(slope)
        .chain(moment)
        .any(|v| !v.is_nan() && (!v.is_finite() || v.abs() > 1e6))
        || [coarse, ring_position, auxiliary]
            .iter()
            .any(|v| !v.is_finite() || v.abs() > 1e6)
    {
        return Err("unbounded model feature input".into());
    }
    let left = slope[1] - slope[0];
    let right = slope[2] - slope[1];
    let angle = (ring_position - f64::from(reference)) * std::f64::consts::TAU;
    Ok([
        (0, coarse),
        (2, directional(tip)),
        (3, 0.0),
        (6, f64::from(i32::from(antenna) + i32::from(offset) - 4)),
        (7, ring_position),
        (8, (left * left + right * right) * 0.5),
        (9, directional(moment)),
        (10, 0.0),
        (11, angle.sin()),
        (12, angle.cos()),
        (13, auxiliary),
    ])
}
pub fn edge_ratios(
    tip: [f64; 2],
    cross: [f64; 3],
    ring: [f64; 3],
    far: f64,
    gain: f64,
) -> Result<[f64; 17], String> {
    if tip
        .into_iter()
        .chain(cross)
        .chain(ring)
        .chain([far])
        .any(|v| !v.is_finite() || !(0.0..=1e16).contains(&v))
        || !gain.is_finite()
        || !(0.0..=1e6).contains(&gain)
    {
        return Err("unsupported edge powers".into());
    }
    let [a, b] = tip.map(f64::sqrt);
    let [c0, c1, c2] = cross.map(f64::sqrt);
    let [r0, r1, r2] = ring.map(f64::sqrt);
    let rf = far.sqrt();
    let cross = (c0 + c1) + c2;
    let total = a + b;
    let ring_total = (r0 + r1) + r2;
    let ring_pair = r1 + rf;
    let ratio = divide(a, b);
    let plus = cross + a;
    let denominator = plus - b;
    Ok([
        ratio.sqrt(),
        divide(a, cross),
        divide(total, cross),
        divide(total, ring_total),
        divide(total, ring_pair),
        divide(a, r1),
        divide(b, rf),
        divide(cross, ring_pair),
        ratio,
        divide(b, a),
        divide(b, cross),
        divide(b, plus),
        divide(b, denominator),
        divide(cross, denominator),
        divide(a - b, plus),
        (cross + total) * gain,
        total * gain,
    ])
}
pub fn cross(t: [f64; 5], r: [f64; 9]) -> Result<[f64; 18], String> {
    if t.into_iter()
        .chain(r)
        .any(|v| !v.is_nan() && (!v.is_finite() || v.abs() > 1e6))
    {
        return Err("unbounded cross amplitudes".into());
    }
    let mut out = [0.0; 18];
    for i in 0..4 {
        out[i] = r[i] - r[8 - i];
        out[i + 4] = r[i] * r[i] - r[8 - i] * r[8 - i];
    }
    let terms: [(&[f64], &[f64]); 10] = [
        (&[r[3], r[2]], &[r[5], r[6]]),
        (&[r[3], r[2], r[1]], &[r[5], r[6], r[7]]),
        (&[r[3], r[3], r[2]], &[r[5], r[5], r[6]]),
        (&[r[3], t[1]], &[r[5], t[3]]),
        (&[r[3], t[1], t[1]], &[r[5], t[3], t[3]]),
        (&[r[3], t[1], t[0]], &[r[5], t[3], t[4]]),
        (&[r[3], r[3], t[1]], &[r[5], r[5], t[3]]),
        (&[r[3], r[2], t[1]], &[r[5], r[6], t[3]]),
        (&[r[2], t[0]], &[r[6], t[4]]),
        (&[r[3], r[2], t[0], t[1]], &[r[5], r[6], t[4], t[3]]),
    ];
    let product = |v: &[f64]| {
        let mut p = v[0];
        for f in &v[1..] {
            p *= f;
        }
        p
    };
    for (i, (left, right)) in terms.into_iter().enumerate() {
        out[8 + i] = product(left) - product(right);
    }
    Ok(out)
}
pub struct NormalizedTip {
    pub value: f64,
    pub history: [f64; 2],
    pub active: u8,
    pub methods: [u32; 2],
}
pub fn normalize_tip(
    a: [f64; 10],
    mut methods: [u32; 2],
    mut history: [f64; 2],
    mut active: u8,
    phase: u8,
) -> Result<NormalizedTip, String> {
    if a.iter().any(|v| !v.is_finite() || *v < 0.0) {
        return Err("invalid tip amplitudes".into());
    }
    let value = if methods == [4, 4] {
        history[1]
    } else {
        let mut total = 0.0;
        for i in 0..5 {
            total += a[i];
            total += a[5 + i];
        }
        let value = if total != 0.0 {
            1.0 / total
        } else {
            f64::INFINITY
        };
        if phase == 2 {
            history = [value, if active != 0 { history[0] } else { history[1] }];
            if active == 0 {
                active = 1;
            }
        } else {
            active = 0;
        }
        value
    };
    if value == -1.0 {
        methods = [4, 4];
    }
    Ok(NormalizedTip {
        value,
        history,
        active,
        methods,
    })
}
pub fn moments(values: [f32; 36], mut out: [f32; 20]) -> [f32; 20] {
    fn total(v: impl IntoIterator<Item = f32>) -> f32 {
        let mut out = 0.0;
        for x in v {
            out += x;
        }
        out
    }
    for ring in 0..2 {
        for axis in 0..2 {
            let v = &values[ring * 18 + axis * 9..ring * 18 + axis * 9 + 9];
            let mass = total(v.iter().copied());
            let mut first = (v[1] + v[0] * 0.0) + 0.0;
            first += v[2] + v[2];
            for (i, x) in v.iter().enumerate().skip(3) {
                first += *x * (i as f32);
            }
            let center = divide32(first, mass);
            let delta: [f32; 9] = std::array::from_fn(|i| ((i as f64) - f64::from(center)) as f32);
            let variance = total(delta.iter().zip(v).map(|(d, x)| (*d * *d) * *x));
            let start = ring * 10 + axis * 5;
            out[start] = mass;
            out[start + 1] = (f64::from(center) - 4.0) as f32;
            out[start + 2] = divide32(variance, mass);
            if ring == 0 {
                let cubes = delta.map(|d| (d * d) * d);
                out[start + 3] = divide32(total(cubes.iter().zip(v).map(|(c, v)| *c * *v)), mass);
                out[start + 4] = divide32(
                    total(
                        delta
                            .iter()
                            .zip(cubes)
                            .zip(v)
                            .map(|((d, c), x)| (*d * c) * *x),
                    ),
                    mass,
                );
            }
        }
    }
    out
}
pub fn analog_features(m: [f32; 20], offsets: [f64; 2]) -> [f32; 14] {
    [
        m[0],
        m[5],
        m[1],
        m[2],
        m[3],
        m[4],
        m[6],
        m[7],
        m[8],
        m[9],
        (m[11] - m[1]) + offsets[0] as f32,
        (m[16] - m[6]) + offsets[1] as f32,
        m[12],
        m[17],
    ]
}
pub fn quadratic(v: [f32; 14]) -> [f32; 182] {
    let mut out = [0.0; 182];
    out[..2].copy_from_slice(&v[..2]);
    for i in 0..12 {
        out[2 + i] = v[0] * v[i + 2];
        out[14 + i] = v[1] * v[i + 2];
    }
    let mut index = 26;
    for i in 0..12 {
        for j in i..12 {
            for a in 0..2 {
                out[index + a * 78] = (v[a] * v[i + 2]) * v[j + 2];
            }
            index += 1;
        }
    }
    out
}
